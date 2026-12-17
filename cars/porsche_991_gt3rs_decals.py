"""Glass, trim and panel-gap shapes of the 991.1 GT3 RS, in blueprint pixels per view."""

from carviz.decals import Shape, ViewMap, mirrored

VIEWS = {
    "side": ViewMap(box=(478, 0, 1486, 305)),
    "top": ViewMap(box=(478, 300, 1486, 762)),
    "front": ViewMap(box=(0, 0, 465, 305)),
    "rear": ViewMap(box=(0, 350, 465, 655)),
}
FRONT_CENTRE, REAR_CENTRE, TOP_CENTRE = 233.0, 232.5, 531.0

SIDE_GLASS = [(872, 99), (900, 77), (925, 60), (950, 47), (975, 38), (1000, 33), (1030, 31), (1060, 31), (1090, 33),
              (1120, 37), (1160, 43), (1200, 52), (1235, 64), (1255, 77), (1242, 87), (1180, 90), (1130, 93),
              (1090, 97), (1000, 100), (930, 100)]
DOOR = [(846, 104), (838, 140), (837, 180), (840, 212), (849, 232), (872, 238), (1060, 236), (1082, 228),
        (1100, 200), (1109, 165), (1110, 130), (1106, 103)]


def side_shapes() -> list[Shape]:
    louvres = [Shape("trim", [(704 + 11 * i, 128), (714 + 11 * i, 112)], width=3.0, closed=False) for i in range(5)]
    return [
        Shape("glass", SIDE_GLASS),
        Shape("trim", SIDE_GLASS, width=2.0),
        Shape("trim", [(1092, 34), (1112, 37), (1093, 97), (1083, 97)]),
        Shape("trim", [(518, 203), (548, 200), (555, 210), (551, 243), (537, 248), (519, 246), (515, 225)]),
        Shape("trim", [(1178, 106), (1188, 112), (1182, 128), (1165, 150), (1148, 164), (1138, 162), (1137, 150),
                       (1150, 130), (1165, 112)]),
        Shape("trim", [(1418, 183), (1458, 180), (1462, 195), (1420, 198)]),
        Shape("trim", [(1372, 128), (1440, 126), (1446, 136), (1376, 141)]),
        Shape("trim", [(1033, 130), (1062, 128), (1064, 136), (1035, 139)]),
        Shape("trim", [(1380, 222), (1476, 214), (1478, 232), (1380, 240)]),
        *louvres,
        Shape("gap", DOOR, width=0.8, closed=False),
        Shape("gap", [(620, 165), (624, 210), (628, 255)], width=0.7, closed=False),
        Shape("gap", [(1330, 165), (1336, 210), (1338, 250)], width=0.7, closed=False),
    ]


def _symmetric(shapes: list[Shape], centre: float, axis: int) -> list[Shape]:
    return shapes + [mirrored(s, centre, axis) for s in shapes]


def _ellipse(cx: float, cy: float, rx: float, ry: float, n: int = 40) -> list:
    import math

    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def front_shapes() -> list[Shape]:
    one_side = [
        Shape("gap", _ellipse(75, 142, 33, 31), width=1.2),
        Shape("trim", [(65, 212), (130, 212), (135, 240), (132, 252), (70, 252), (62, 235)]),
        Shape("trim", [(52, 198), (140, 197), (142, 206), (54, 208)]),
    ]
    return [
        Shape("glass", [(100, 28), (366, 28), (386, 98), (233, 103), (80, 98)]),
        Shape("trim", [(100, 28), (366, 28), (386, 98), (233, 103), (80, 98)], width=2.0),
        Shape("trim", [(162, 228), (305, 228), (310, 240), (300, 262), (170, 262), (158, 240)]),
        Shape("gap", [(107, 150), (160, 166), (233, 172), (306, 166), (360, 150)], width=0.7, closed=False),
        *_symmetric(one_side, FRONT_CENTRE, axis=0),
    ]


def top_shapes() -> list[Shape]:
    windshield = [(845, 370), (815, 395), (790, 440), (775, 490), (772, 531), (775, 572), (790, 622), (815, 667),
                  (845, 692), (940, 668), (946, 600), (948, 531), (946, 462), (940, 394)]
    rear_window = [(1182, 420), (1330, 425), (1338, 440), (1338, 620), (1330, 637), (1182, 642), (1176, 630), (1176, 432)]
    one_side = [
        Shape("trim", [(712, 345), (760, 338), (768, 350), (720, 360)]),
        Shape("gap", [(548, 437), (600, 420), (700, 388), (790, 366), (845, 360)], width=0.7, closed=False),
    ]
    return [
        Shape("glass", windshield),
        Shape("trim", windshield, width=2.0),
        Shape("glass", rear_window),
        Shape("trim", rear_window, width=2.0),
        Shape("trim", [(1346, 438), (1392, 434), (1395, 628), (1346, 624)]),
        Shape("trim", [(508, 445), (518, 442), (512, 480), (510, 531), (512, 582), (518, 620), (508, 617), (503, 582),
                       (501, 531), (503, 480)]),
        Shape("gap", [(548, 437), (532, 480), (528, 531), (532, 582), (548, 625)], width=0.7, closed=False),
        *_symmetric(one_side, TOP_CENTRE, axis=1),
    ]


def rear_shapes() -> list[Shape]:
    one_side = [
        Shape("trim", [(40, 470), (125, 466), (135, 480), (120, 492), (50, 494), (38, 484)]),
        Shape("trim", [(57, 541), (105, 540), (108, 552), (60, 555)]),
    ]
    return [
        Shape("trim", [(135, 428), (330, 428), (325, 452), (140, 452)]),
        Shape("trim", [(60, 595), (405, 595), (410, 640), (55, 640)]),
        Shape("trim", [(200, 567), (268, 567), (270, 592), (198, 592)]),
        Shape("gap", [(150, 548), (165, 515), (300, 515), (318, 548)], width=0.7, closed=False),
        *_symmetric(one_side, REAR_CENTRE, axis=0),
    ]


SHAPES = {"side": side_shapes, "top": top_shapes, "front": front_shapes, "rear": rear_shapes}
