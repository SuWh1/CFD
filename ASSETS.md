# Assets

| File | What | Author | Licence | Source |
|---|---|---|---|---|
| `reference/porsche-992-gt3rs/model.glb` | Porsche GT3 RS | Black Snow | CC BY 4.0 | https://sketchfab.com/3d-models/porsche-gt3-rs-e738eae819c34d19a31dd066c45e0f3d |
| `reference/amg-gt3-2020/model.glb` | 2020 Mercedes-Benz AMG GT3 | Ddiaz Design | CC BY-NC-SA 4.0 (no commercial use) | https://sketchfab.com/3d-models/2020-mercedes-benz-amg-gt3-758daf8084624e8faefa509e845607bd |
| `reference/amg-gt-black-series-2021/model.glb` | 2021 Mercedes-Benz AMG GT Black Series | Ddiaz Design | CC BY-NC-SA 4.0 (no commercial use) | https://sketchfab.com/3d-models/2021-mercedes-benz-amg-gt-black-series-df992f65277e4865a2531408a6f7c096 |
| `reference/mercedes-w17-2026/model.glb` | 2026 Mercedes W17 | Dave Love | CC BY 4.0 | https://sketchfab.com/3d-models/2026-mercedes-w17-b806f1e70aa343219e7158169549b97b |
| `app/static/fonts/barlow-semi-condensed-*.woff2` | Barlow Semi Condensed | Jeremy Tribby | SIL OFL 1.1 | https://fonts.google.com/specimen/Barlow+Semi+Condensed |
| `app/static/fonts/ibm-plex-mono-*.woff2` | IBM Plex Mono | IBM | SIL OFL 1.1 | https://fonts.google.com/specimen/IBM+Plex+Mono |
| `app/static/vendor/` | three.js r170 | three.js authors | MIT | https://github.com/mrdoob/three.js |

Credit the authors above wherever the app, its screenshots or videos are shared. The two AMG models may not be used commercially.

## Downforce

The readout is the rear wing only: downforce = air density x speed² x circulation x span (Kutta-Joukowski),
with the circulation from thin-aerofoil theory at the wing's angle, scaled per car (`wing_lift` in
`cars/catalog.py`) so it lands near what is published. Floor and body downforce are not included.

| Car | Rear wing at 200 km/h (stock) | Basis |
|---|---|---|
| Porsche 911 GT3 RS | about 155 kg | Porsche: 409 kg for the whole car at 200 km/h, 860 kg at 285 km/h (https://www.porsche.com/stories/innovation/eight-things-you-need-to-know-about-the-911-gt3/) |
| AMG GT Black Series | about 190 kg | Over 400 kg at 250 km/h, about 100 kg of it on the front axle (https://www.autoevolution.com/news/the-aerodynamics-that-helped-the-amg-gt-black-series-become-king-of-the-ring-154850.html) |
| Mercedes-AMG GT3 | about 220 kg | No published figure; same wing factor as the Black Series, on the GT3's larger wing |
| Mercedes W17 | about 300 kg | Estimate: 2026 cars make about 30% less downforce than 2025 cars (about 1.6 t at 200 km/h), and the rear wing carries roughly 25-30% of it (https://formulakite.org/tech/fia-2026-rear-wing-and-beam-wing-aerodynamic-regulations/) |
