"""Export thinned VGGT-Omega scans for the 3D scans tab (docs/scans/*.bin + docs/scans/index.json).

Inputs (built on the lab desktop, not in this repo): one NPZ per capture with P (points, metres, z up),
  C (uint8 RGB) and L (600-frame block index), from 1.5 cm voxels. Each capture is placed with its own
  ARKit poses (one yaw + translation per capture into the ShipMap ship frame), as in the Frame Budget viewer.
  ShipMap's per-frame poses are not used: they move parts of some routes 1.5-4 m vertically.

Binary layout per scan, little endian, n points:
  uint16[n*3]  position, quantised: p = origin + q * step   (origin, step in index.json)
  uint8[n*3]   RGB colour
  uint8[n]     label (600-frame block index; capture index for the whole-ship scan)

usage: export_scans.py NPZ_DIR docs/scans
"""
import json, sys
from pathlib import Path
import numpy as np

SCANS = [  # (capture, title)
    ("LowerEngineRoom_PumpSide", "Lower engine room · pump side"),
    ("UpperEngineRoom_Back", "Upper engine room · back"),
    ("CatWalk_Pipes", "Catwalk · pipes"),
    ("SteeringRoom1", "Steering room"),
    ("LowerEngineRoom_GeneratorOne", "Lower engine room · generator one"),
    ("LowerEngineRoom_SteamEjector", "Lower engine room · steam ejector"),
]
MAX_POINTS = 600_000
SHIP_PER_CAPTURE = 60_000
FRAMES = {"LowerEngineRoom_PumpSide": 5022, "UpperEngineRoom_Back": 4341, "CatWalk_Pipes": 3644, "SteeringRoom1": 5665,
          "LowerEngineRoom_GeneratorOne": 5349, "LowerEngineRoom_SteamEjector": 2821}


def thin(P, C, L, n, voxel, seed=0):
    """One point per voxel (keeps colours exact), then a random cap at n points."""
    vox = np.floor((P - P.min(0)) / voxel).astype(np.int64)
    keep = np.unique(vox, axis=0, return_index=True)[1]
    if len(keep) > n:
        keep = np.random.default_rng(seed).choice(keep, n, replace=False)
    return P[keep], C[keep], L[keep]


def write(out, key, P, C, L, meta):
    lo, hi = P.min(0), P.max(0)
    step = np.maximum(hi - lo, 1e-6) / 65535
    q = np.round((P - lo) / step).astype("<u2")
    with open(out / f"{key}.bin", "wb") as f:
        f.write(q.tobytes()); f.write(C.astype("u1").tobytes()); f.write(L.astype("u1").tobytes())
    return dict(meta, key=key, file=f"scans/{key}.bin", points=int(len(P)), origin=lo.round(4).tolist(),
                step=step.tolist(), bytes=(out / f"{key}.bin").stat().st_size)


def main():
    src, out = map(Path, sys.argv[1:3])
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for scene, title in SCANS:
        d = np.load(src / f"{scene}.npz")
        P, C, L = thin(d["P"], d["C"], d["L"], MAX_POINTS, 0.025)
        index.append(write(out, scene, P, C, L, dict(title=title, frames=FRAMES[scene], blocks=int(d["blocks"]), label="block")))
        print(scene, index[-1]["points"], index[-1]["bytes"] // 1e6, "MB", flush=True)
    # whole ship: every capture, thinned, labelled by capture. The lower engine room recordings share one
    # deck, so their floors (2nd-percentile height) are set to the common median; this corrects captures
    # whose height ShipMap's cameras fit poorly (LowerEngineRoom_Back1 sat 1.2 m low).
    files = sorted(src.glob("*.npz"))
    lower = {f.stem: np.percentile(np.load(f)["P"][:, 2], 2) for f in files if f.stem.startswith("LowerEngineRoom")}
    deck = np.median(list(lower.values()))
    Ps, Cs, Ls, names = [], [], [], []
    for i, f in enumerate(files):
        d = np.load(f)
        P = d["P"] + [0, 0, deck - lower[f.stem]] if f.stem in lower else d["P"]
        P, C, L = thin(P, d["C"], np.full(len(P), i, "u1"), SHIP_PER_CAPTURE, 0.05, seed=i)
        Ps.append(P); Cs.append(C); Ls.append(L); names.append(f.stem)
    index.append(write(out, "WholeShip", np.concatenate(Ps), np.concatenate(Cs), np.concatenate(Ls),
                       dict(title="All 20 captures combined", frames=None, blocks=None, label="capture", captures=names)))
    print("WholeShip", index[-1]["points"], index[-1]["bytes"] // 1e6, "MB")
    json.dump(index, open(out / "index.json", "w"), indent=1)


if __name__ == "__main__":
    main()
