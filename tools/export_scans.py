"""Export thinned VGGT-Omega scans for the 3D scans tab (docs/scans/*.bin + docs/scans/index.json).

Inputs (built on the lab desktop, not in this repo):
  per-capture coloured clouds in the ShipMap ship frame (x/y horizontal, z up, metres), 1.5 cm voxels,
  and the per-block point sets used to colour each point by its 600-frame block.

Binary layout per scan, little endian, n points:
  uint16[n*3]  position, quantised: p = origin + q * step   (origin, step in index.json)
  uint8[n*3]   RGB colour
  uint8[n]     label (600-frame block index; capture index for the whole-ship scan)

usage: export_scans.py BLOCK_DIR PER_SCAN_DIR docs/scans
"""
import json, sys
from pathlib import Path
import numpy as np
import open3d as o3d
from scipy.spatial import cKDTree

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
    blk, per_scan, out = map(Path, sys.argv[1:4])
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for scene, title in SCANS:
        pc = o3d.io.read_point_cloud(str(blk / f"{scene}.ply"))
        P = np.asarray(pc.points); C = (np.asarray(pc.colors) * 255).round().astype("u1")
        B = sorted(blk.glob(f"{scene}_block*.npy"), key=lambda f: int(f.stem.rsplit("block", 1)[1]))
        allp = np.concatenate([np.load(f) for f in B])
        lab = np.concatenate([np.full(len(np.load(f, mmap_mode="r")), i) for i, f in enumerate(B)])
        L = lab[cKDTree(allp).query(P)[1]].astype("u1")
        P, C, L = thin(P, C, L, MAX_POINTS, 0.025)
        index.append(write(out, scene, P, C, L, dict(title=title, frames=FRAMES[scene], blocks=len(B), label="block")))
        print(scene, index[-1]["points"], index[-1]["bytes"] // 1e6, "MB", flush=True)
    # whole ship: every capture, thinned, labelled by capture
    Ps, Cs, Ls, names = [], [], [], []
    for i, f in enumerate(sorted(per_scan.glob("*.ply"))):
        pc = o3d.io.read_point_cloud(str(f))
        P = np.asarray(pc.points); C = (np.asarray(pc.colors) * 255).round().astype("u1")
        P, C, L = thin(P, C, np.full(len(P), i, "u1"), SHIP_PER_CAPTURE, 0.05, seed=i)
        Ps.append(P); Cs.append(C); Ls.append(L); names.append(f.stem)
    index.append(write(out, "WholeShip", np.concatenate(Ps), np.concatenate(Cs), np.concatenate(Ls),
                       dict(title="All 20 captures combined", frames=None, blocks=None, label="capture", captures=names)))
    print("WholeShip", index[-1]["points"], index[-1]["bytes"] // 1e6, "MB")
    json.dump(index, open(out / "index.json", "w"), indent=1)


if __name__ == "__main__":
    main()
