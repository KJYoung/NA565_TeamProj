"""Export VGGT-Omega scans for the 3D scans tab (docs/scans/*.bin + docs/scans/index.json).

Input: the Frame Budget viewer's "Blocks x 160 - ARKit poses" clouds (assets/<capture>/bark.bin,
built on the lab desktop, not in this repo): 600-frame blocks, 160 frames per VGGT-Omega pass, each
frame placed at its own ARKit pose, ~595k points sampled per block.
Points more than MAX_DEPTH (3 m) from the camera that produced them are removed (the viewer's
'<= 3 m' clean-up); each scan is then a random subsample of what is left.

Single captures are shown in their own ARKit frame turned z up. For the whole-ship scan each
capture gets one yaw + translation into the ShipMap ship frame, fitted robustly (RANSAC) to
ShipMap's cameras; ShipMap's per-frame poses are not used because they move parts of some routes
1.5-4 m vertically. The lower engine room captures share one deck, so their floors
(2nd-percentile height) are set to the common median.

Binary layout per scan, little endian, n points:
  uint16[n*3]  position, quantised: p = origin + q * step   (origin, step in index.json)
  uint8[n*3]   RGB colour
  uint8[n]     label (600-frame block index; capture index for the whole-ship scan)

usage: export_scans.py VIEWER_ASSETS_DIR TRACKS_DIR SHIPMAP_CAMS_JS docs/scans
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
MAX_POINTS = 1_200_000
SHIP_PER_CAPTURE = 120_000
MAX_DEPTH = 3.0   # metres from the point's own camera
UP = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)   # ARKit (y up) -> z up


def load_cloud(assets, scene):
    """bark.bin -> points (ARKit world minus the first camera centre), RGB, block index, block count,
    keeping only points within MAX_DEPTH of their own camera.
    bark.bin: xyz float32[n,3] | camera distance uint16[n] (cm) | rgb uint8[n,3]."""
    info = json.load(open(assets / scene / "scene.json"))
    c = next(c for c in info["conditions"] if c["key"] == "bark")
    n = c["points"]
    raw = open(assets / scene / c["cloud"], "rb").read()
    assert len(raw) == n * 17
    P = np.frombuffer(raw, "<f4", n * 3).reshape(-1, 3).astype("f8")
    C = np.frombuffer(raw, "u1", n * 3, n * 14).reshape(-1, 3)
    D = np.frombuffer(raw, "<u2", n, n * 12)
    L = np.zeros(n, "u1")
    for i, r in enumerate(c["chunkRanges"]):
        L[r["start"]:r["start"] + r["count"]] = i
    keep = D <= MAX_DEPTH * 100
    return P[keep], C[keep], L[keep], len(c["chunkRanges"])


def c_full(assets, scene):
    info = json.load(open(assets / scene / "scene.json"))
    return next(c for c in info["conditions"] if c["key"] == "bark")["points"]


def sample(n_total, n, seed):
    rng = np.random.default_rng(seed)
    return np.sort(rng.choice(n_total, n, replace=False)) if n_total > n else np.arange(n_total)


def yaw_fit(A, B, iters=2000, tol=0.4, seed=0):
    """B ~ Rz(theta) A + t, robust to stretches where ShipMap and ARKit disagree."""
    rng = np.random.default_rng(seed)
    def solve(a, b):
        ca, cb = a.mean(0), b.mean(0)
        x, y = a[:, :2] - ca[:2], b[:, :2] - cb[:2]
        th = np.arctan2((x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0]).sum(), (x * y).sum())
        R = np.array([[np.cos(th), -np.sin(th), 0], [np.sin(th), np.cos(th), 0], [0, 0, 1]])
        return R, cb - R @ ca
    best = None
    for _ in range(iters):
        i = rng.choice(len(A), 2, replace=False)
        if np.linalg.norm(A[i[0], :2] - A[i[1], :2]) < 1.0:
            continue
        R, t = solve(A[i], B[i])
        inl = np.linalg.norm(A @ R.T + t - B, axis=1) < tol
        if best is None or inl.sum() > best.sum():
            best = inl
    for _ in range(3):
        R, t = solve(A[best], B[best])
        best = np.linalg.norm(A @ R.T + t - B, axis=1) < tol
    return R, t


def to_ship(scene, P, tracks, cams):
    """Cloud (ARKit minus first camera) -> ShipMap ship frame with one yaw + translation."""
    fz = np.load(tracks / f"{scene}.npz")
    idx = {int(f): i for i, f in enumerate(fz["ids"])}
    A, B = [], []
    for fr in cams["ipad_" + scene]["frames"]:
        f = int(fr[-1][6:12])
        if f in idx:
            A.append(UP @ fz["C"][idx[f]]); B.append(fr[1:4])
    R, t = yaw_fit(np.array(A), np.array(B, float))
    return (P + fz["C"][0]) @ (R @ UP).T + t


def write(out, key, P, C, L, meta):
    lo, hi = P.min(0), P.max(0)
    step = np.maximum(hi - lo, 1e-6) / 65535
    q = np.round((P - lo) / step).astype("<u2")
    with open(out / f"{key}.bin", "wb") as f:
        f.write(q.tobytes()); f.write(C.astype("u1").tobytes()); f.write(L.astype("u1").tobytes())
    return dict(meta, key=key, file=f"scans/{key}.bin", points=int(len(P)), origin=lo.round(4).tolist(),
                step=step.tolist(), bytes=(out / f"{key}.bin").stat().st_size)


def main():
    assets, tracks, cams_js, out = map(Path, sys.argv[1:5])
    out.mkdir(parents=True, exist_ok=True)
    s = open(cams_js).read(); i = s.index("=", s.index('"cams"]')) + 1
    cams = json.loads(s[i:].rstrip().rstrip(";"))
    index = []
    for scene, title in SCANS:
        P, C, L, blocks = load_cloud(assets, scene)
        frames = len(np.load(tracks / f"{scene}.npz")["ids"])
        k = sample(len(P), MAX_POINTS, 0)
        index.append(write(out, scene, P[k] @ UP.T, C[k], L[k],
                           dict(title=title, frames=frames, blocks=blocks, label="block", full_points=c_full(assets, scene))))
        print(scene, index[-1]["points"], "of", len(P), index[-1]["bytes"] // 1e6, "MB", flush=True)
    names = sorted(p.parent.name for p in assets.glob("*/scene.json") if (p.parent / "bark.bin").exists())
    Ps, Cs = {}, {}
    for j, scene in enumerate(names):
        P, C, _, _ = load_cloud(assets, scene)
        k = sample(len(P), SHIP_PER_CAPTURE, j)
        Ps[scene], Cs[scene] = to_ship(scene, P[k], tracks, cams), C[k]
    lower = {n: np.percentile(Ps[n][:, 2], 2) for n in names if n.startswith("LowerEngineRoom")}
    deck = np.median(list(lower.values()))
    for n in lower:
        Ps[n] = Ps[n] + [0, 0, deck - lower[n]]
    index.append(write(out, "WholeShip", np.concatenate([Ps[n] for n in names]), np.concatenate([Cs[n] for n in names]),
                       np.concatenate([np.full(len(Ps[n]), j, "u1") for j, n in enumerate(names)]),
                       dict(title="All 20 captures combined", frames=None, blocks=None, label="capture", captures=names)))
    print("WholeShip", index[-1]["points"], index[-1]["bytes"] // 1e6, "MB")
    json.dump(index, open(out / "index.json", "w"), indent=1)


if __name__ == "__main__":
    main()
