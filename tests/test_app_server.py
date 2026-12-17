import http.client
import json
import struct
import sys
import threading
import types

import numpy as np
import pytest

from app import server
from cfd.case import SI_RHO, SI_U


@pytest.fixture
def running(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ASSETS", tmp_path)
    httpd = server.AppServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def get(port, path, host=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", path, headers={"Host": host or f"127.0.0.1:{port}"})
    res = conn.getresponse()
    return res.status, res.read()


def request(port, path, headers=None, method="GET"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request(method, path, headers={"Host": f"127.0.0.1:{port}", **(headers or {})})
    res = conn.getresponse()
    return res.status, dict(res.getheaders()), res.read()


def fake_flow_build(monkeypatch):
    fake = types.SimpleNamespace(
        solve=lambda car, wing: ([], None, None),
        packed=lambda lines: (np.zeros((2, 3)), np.ones(2), np.array([2])),
    )
    monkeypatch.setitem(sys.modules, "flow_build", fake)


def test_should_queue_enough_connections_for_the_page_to_load_its_modules():
    assert server.AppServer.request_queue_size >= 64


def test_should_refuse_requests_from_another_host_name(running):
    status, _ = get(running, "/api/meta", host="evil.example:80")
    assert status == 403


def test_should_answer_local_requests(running):
    assert get(running, "/api/meta")[0] == 200
    assert get(running, "/api/meta", host=f"localhost:{running}")[0] == 200


def test_should_refuse_another_port_on_a_local_name(running):
    assert get(running, "/api/meta", host="localhost:1")[0] == 403


def test_should_check_the_host_on_head_requests(running):
    assert request(running, "/index.html", {"Host": "evil.example"}, method="HEAD")[0] == 403


def test_should_refuse_api_calls_from_another_site(running):
    assert request(running, "/api/meta", {"Sec-Fetch-Site": "cross-site"})[0] == 403
    assert request(running, "/api/meta", {"Origin": "http://evil.example"})[0] == 403


def test_should_answer_api_calls_from_its_own_page(running):
    status, headers, _ = request(running, "/api/meta", {"Sec-Fetch-Site": "same-origin", "Origin": f"http://127.0.0.1:{running}"})
    assert status == 200
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_should_answer_an_unchanged_model_with_304(running):
    status, headers, _ = request(running, "/api/model?car=amg-gt3-2020")
    assert status == 200 and headers["ETag"]
    assert request(running, "/api/model?car=amg-gt3-2020", {"If-None-Match": headers["ETag"]})[0] == 304


def test_should_answer_an_unknown_car_with_400(running):
    status, body = get(running, "/api/car?car=delorean")
    assert status == 400
    assert b"unknown car" in body


def test_should_describe_a_car_for_the_page(running):
    status, body = get(running, "/api/car?car=porsche-992-gt3rs")
    assert status == 200
    assert b'"matrix"' in body and b'"triangles"' in body


def test_should_answer_an_unknown_wing_with_400(running):
    status, body = get(running, "/api/flow?wing=evil")
    assert status == 400
    assert b"unknown wing" in body


def test_should_solve_again_when_the_cache_file_is_corrupt(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ASSETS", tmp_path)
    fake_flow_build(monkeypatch)
    cache = tmp_path / "porsche-992-gt3rs" / "flow_low.npz"
    cache.parent.mkdir(parents=True)
    cache.write_bytes(b"half a file")
    assert server.flow_blob("porsche-992-gt3rs", "low")
    with np.load(cache) as data:
        assert data["counts"].tolist() == [2]


def test_should_keep_an_unreadable_cfd_result_and_fall_back_to_the_estimate(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ASSETS", tmp_path)
    fake_flow_build(monkeypatch)
    cfd = tmp_path / "porsche-992-gt3rs" / "cfd_low.npz"
    cfd.parent.mkdir(parents=True)
    cfd.write_bytes(b"half a file")
    assert server.flow_blob("porsche-992-gt3rs", "low")
    assert cfd.read_bytes() == b"half a file"


def test_should_not_leave_a_broken_cache_when_saving_is_cut_short(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ASSETS", tmp_path)
    fake_flow_build(monkeypatch)

    def cut_short(path, **arrays):
        open(path, "wb").write(b"half a file")
        raise KeyboardInterrupt

    monkeypatch.setattr(server.np, "savez_compressed", cut_short)
    with pytest.raises(KeyboardInterrupt):
        server.flow_blob("porsche-992-gt3rs", "low")
    assert not (tmp_path / "porsche-992-gt3rs" / "flow_low.npz").exists()


def header_of(blob):
    (size,) = struct.unpack("<I", blob[:4])
    return json.loads(blob[4:4 + size])


def test_should_serve_cfd_lines_and_measured_forces_when_a_cfd_run_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ASSETS", tmp_path)
    monkeypatch.setitem(sys.modules, "flow_build", None)
    (tmp_path / "porsche-992-gt3rs").mkdir()
    np.savez_compressed(tmp_path / "porsche-992-gt3rs" / "cfd_low.npz", points=np.zeros((3, 3)), speed=np.ones(3),
                        counts=np.array([3]), downforce_n=1500.0, drag_n=900.0)
    header = header_of(server.flow_blob("porsche-992-gt3rs", "low"))
    assert header["source"] == "cfd" and header["counts"] == [3]
    assert SI_RHO * SI_U**2 * header["lift_area"] == pytest.approx(1500.0)
    assert SI_RHO * SI_U**2 * header["drag_area"] == pytest.approx(900.0)


def test_should_mark_solved_lines_as_an_estimate_without_a_cfd_run(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ASSETS", tmp_path)
    fake_flow_build(monkeypatch)
    assert header_of(server.flow_blob("porsche-992-gt3rs", "low"))["source"] == "estimate"
