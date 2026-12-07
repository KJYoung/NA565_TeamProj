# From Pixels to Pipes

A mobile-friendly research results board for NA565 Group 35 at the University of Michigan. The board compares depth estimation, frame selection, and feature matching on 20 shipboard iPad recordings.

[Open the results board](https://kjyoung.github.io/NA565_TeamProj/)

[Download the QR code (PNG)](docs/share/fraser-board-qr.png) · [Print the QR code (SVG)](docs/share/fraser-board-qr.svg)

The QR code opens the public results board. The vector version is suitable for the printed poster. Keep the white border when placing it.

## Run locally

From the repository root:

```sh
python3 -m http.server 8000 --directory docs
```

Open `http://localhost:8000`. Use the tabs to switch experiments. Each experiment includes its evaluation protocol and downloadable results.

## Update and publish

Edit the static HTML, CSS, JavaScript, images, or result tables in `docs/`, then commit and push to `main`. GitHub Pages publishes `/docs` from that branch using its built-in deployment workflow. The board has no package installation or build step. The web font, figures, and data are served from this repository.

## Results

- **Depth:** masked sensor evaluation with 7,821 target frames. The CSV retains all 19 masked configurations. Per-frame errors measure agreement with iPad LiDAR.
- **Frame selection:** 28 VGGT-Ω configurations at 512 × 512, spanning seven selectors and four frame budgets. Reconstruction errors are measured over the full route and averaged across recordings.
- **Feature matching:** 50 feature choices evaluated on the same pairs with 256 corner-selected source cells. The patch metrics average exact-cell accuracy across recordings.
- **3D scans:** interactive VGGT-Ω point clouds of six recordings and all 20 combined, built from 600-frame blocks with 160 frames per pass and placed with ARKit poses. The viewer and the 92 MB of scan data load only when the tab is opened. `docs/scans/*.bin` holds quantised positions (`uint16`), RGB and a block or recording index per point; `tools/export_scans.py` regenerates them as random subsamples of the Frame Budget viewer's block clouds. three.js 0.160 is vendored in `docs/vendor/three/` with its MIT license. Points more than 3 m from their own camera are removed.
- **Room photos:** the photos under the 3D viewer are listed in `docs/scans/photos.json`, one list per recording (`src` is the image path from `docs/`, `alt` a short description). Put new images in `docs/scans/photos/<recording>/` and edit the list; four or five per room fit one row. Images can be `.jpg`, `.jpeg` or `.png`: if the listed file is missing, the viewer tries the other extensions with the same name, so `1.png` can replace `1.jpg` without editing the list. Before committing new photos, run `python3 tools/prepare_photos.py`: it shrinks them to at most 1200 px and removes their metadata, including GPS location.

Project authors: Junyoung Kim, Shayesteh Hafezi, and Cole Malinchock. Instrument Sans is distributed with its license in `docs/assets/`.
