# Virtual wind tunnel

Real car models in a virtual wind tunnel: the air is solved around each car and drawn as
speed-coloured streamlines with moving arrows.

**Live:** https://cfd-wind-tunnel.vercel.app (the first visit downloads the car model, 14 to 30 MB)

<p align="center"><img src="docs/screenshots/porsche-34.jpg" alt="Porsche 911 GT3 RS in the wind tunnel, three-quarter view with CFD streamlines"></p>
<p align="center">
  <img src="docs/screenshots/w17-34.jpg" width="49%" alt="Mercedes W17 2026 F1 car with streamlines">
  <img src="docs/screenshots/amg-gt3-34.jpg" width="49%" alt="Mercedes-AMG GT3 with streamlines">
</p>
<p align="center">
  <img src="docs/screenshots/black-series-side.jpg" width="49%" alt="AMG GT Black Series side view">
  <img src="docs/screenshots/amg-gt3-rear.jpg" width="49%" alt="Mercedes-AMG GT3 wake seen from behind">
</p>
<p align="center">
  <img src="docs/screenshots/black-series-top.jpg" width="49%" alt="AMG GT Black Series from above">
  <img src="docs/screenshots/w17-wheel.jpg" width="49%" alt="W17 rear wheel with motion blur at 300 km/h">
</p>

Car models: Porsche GT3 RS by Black Snow (CC BY 4.0), AMG GT3 and AMG GT Black Series by Ddiaz Design
(CC BY-NC-SA 4.0), Mercedes W17 by Dave Love (CC BY 4.0). Details in [ASSETS.md](ASSETS.md).

```sh
.venv/bin/python -m app.server     # then open http://127.0.0.1:8765
```

To publish, export a static copy and deploy it from that folder (Vercel CLI, linked once with `vercel link`):

```sh
.venv/bin/python -m app.export build/site
cd build/site && npx vercel deploy --prod
```

Click the car name to pick a car (Porsche 911 GT3 RS, Mercedes-AMG GT3, AMG GT Black Series,
Mercedes W17), driving on a road that moves at the real speed with its wheels turning and
blurred like a 1/60 s camera shot; the flow arrows stay in slow motion so they can be followed. The bar at the bottom sets the rear wing (stock, steeper or shallower), the inlet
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

By default the flow is a fast approximation (potential flow, a porous wake behind the car,
lifting-line vortices from the rear wing, curl-noise turbulence in the wake), and the readout is
an estimate of the rear wing alone.

Real CFD: a car and wing pair can also be solved with [FluidX3D](https://github.com/ProjectPhysX/FluidX3D),
a lattice Boltzmann solver that runs on the GPU. The app then draws streamlines through the
time-averaged flow and shows the measured drag and downforce of the whole car.

```sh
.venv/bin/python -m cfd.solver                          # clone and build FluidX3D into external/ (once)
.venv/bin/python -m cfd.run porsche-992-gt3rs gt3rs     # about 4-6 min and 3 GB on an M-series Mac
.venv/bin/python -m cfd.run all                         # every car and wing without a result, one at a time
```

Results go to `build/app/<car>/cfd_<wing>.npz` and take priority over the estimate. The run uses
24M cells of 2.8 cm, a moving ground and 200 km/h, waits until the laptop has free memory and
stops if memory runs short. The tyres rest on the road, with the thin wedge under each one filled
in (a contact plinth, as car CFD usually does), because air trapped there blew the solver up. The wheels
spin in the 3D view but stand still in the simulation, where spinning them blew it up too; still
wheels on a moving road read extra lift. FluidX3D's own notes say forces at car speeds can read 1.3–2x too high
without a wall model. FluidX3D is free for non-commercial use only and is not included here;
`cfd/setup.cpp` is the altered FluidX3D setup this project uses, published as its
[licence](https://github.com/ProjectPhysX/FluidX3D/blob/master/LICENSE.md) requires.

Model credits and licences are in [ASSETS.md](ASSETS.md).
