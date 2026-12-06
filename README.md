# NA565 Team Project — Fraser engine room scans

Interactive 3D point clouds of the Fraser engine room, reconstructed with **VGGT-Ω** from iPad Pro video.

Each capture is split into back-to-back 600-frame blocks. VGGT-Ω runs once per block on 160 evenly spaced frames
(512 × 512, one RTX 5090). Each block is scaled to metres and placed with the iPad's ARKit camera poses, and all
captures share the ShipMap ship frame (metres, z up).

## View the scans

The page loads its data with `fetch`, so it must be served over HTTP (opening `index.html` as a file won't work).

```bash
python3 -m http.server 8000      # from this folder
```

Then open <http://localhost:8000/>. Or enable **GitHub Pages** (Settings → Pages → Deploy from branch → `main`, `/ (root)`)
and open the Pages URL.

Controls: drag to rotate, right-drag to pan, scroll to zoom. **Colour** switches between real colour, the 600-frame
block each point came from (or the capture, for the combined scan) and height. **Ceiling cut** hides points above a
height so you can look into rooms. Link to a scan with `#<key>`, e.g. `#LowerEngineRoom_PumpSide`.

## Scans

| Key | Scan | Video frames | Blocks | Points shown |
|---|---|---:|---:|---:|
| `LowerEngineRoom_PumpSide` | Lower engine room · pump side | 5,022 | 9 | 600 k |
| `UpperEngineRoom_Back` | Upper engine room · back | 4,341 | 7 | 600 k |
| `CatWalk_Pipes` | Catwalk · pipes | 3,644 | 6 | 600 k |
| `SteeringRoom1` | Steering room | 5,665 | 10 | 600 k |
| `LowerEngineRoom_GeneratorOne` | Lower engine room · generator one | 5,349 | 9 | 600 k |
| `LowerEngineRoom_SteamEjector` | Lower engine room · steam ejector | 2,821 | 5 | 268 k |
| `WholeShip` | All 20 captures combined | — | — | 1.19 M |

The clouds are thinned for the web: one point per 2.5 cm voxel (5 cm for the combined scan), capped at 600 k points
(60 k per capture for the combined scan). About 43 MB in total.

## Files

- `index.html` — the viewer (three.js 0.160 from jsDelivr; no build step).
- `scans/index.json` — scan list with point counts and the quantisation of each file.
- `scans/<key>.bin` — `uint16[n·3]` positions (`origin + q·step`), `uint8[n·3]` RGB, `uint8[n]` block / capture index.
- `tools/export_scans.py` — writes `scans/` from the full-resolution clouds (needs numpy, scipy, open3d).
