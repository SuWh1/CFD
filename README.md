# Virtual wind tunnel

Real car models in a virtual wind tunnel: the air is solved around each car and drawn as
speed-coloured streamlines with moving arrows.

```sh
.venv/bin/python -m app.server     # then open http://127.0.0.1:8765
```

Click the car name to pick a car (Porsche 911 GT3 RS, Mercedes-AMG GT3, AMG GT Black Series,
Mercedes W17). The bar at the bottom sets the rear wing (stock, steeper or shallower), the inlet
speed and the camera. Changing the wing bends the same streamlines into the new flow while the
wing tilts, rather than swapping them. Line colour is the local air speed in m/s, so the colours and the rear-wing
downforce change with the speed. The settings button opens layers (lines, arrows, see-through,
hiding the lines on the camera's side, readout, colour scale), line density and opacity, arrow
speed, the colour-scale range and the paint (the model's own colours or a dark studio look with
the rear wing in red). H hides every control, Esc closes menus. All four cars are at their real
size relative to each other (wheelbase and tyres match the published figures).

A car and wing pair is solved on first use (about 5 s and 2 GB of memory) and cached in
`build/app/<car>/flow_<wing>.npz`. Delete those files after changing the solver, the wings or
`cars/catalog.py`.

To add a car, put its `.glb` in `reference/<id>/model.glb` and add a `CarSpec` to
`cars/catalog.py` with its scale to metres and the box around its rear wing in the car frame.

Renders and videos (Blender, slow on purpose so the laptop stays usable):

```sh
.venv/bin/python flow_build.py build/porsche992 porsche-992-gt3rs
.venv/bin/python safe_render.py -P blender/scene.py -- build/porsche992 build/final 128 1920x1080 hero side rear34 top
.venv/bin/python hud.py build/final/hero.png build/final/hero_hud.png
```

`safe_render.py` renders on 3 CPU cores at the lowest priority, pauses while the laptop is busy
and stops Blender if memory runs short. For videos, render with `noarrows` into `build/final/clean`,
project the lines with `blender/project_points.py`, then `animate.py` adds the moving arrows and HUD.

Tests:

```sh
.venv/bin/python -m pytest -q tests/
node --test tests/js/*.test.mjs
```

The flow is a fast approximation (potential flow, a porous wake behind the car, lifting-line
vortices from the rear wing, curl-noise turbulence in the wake), not a full CFD solve.
Model credits and licences are in [ASSETS.md](ASSETS.md).
