import argparse
import math
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt

Point = Tuple[float, float]


def parse_dxf_entities(path: Path):
    raw = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    tokens = []
    i = 0
    while i + 1 < len(raw):
        tokens.append((raw[i].strip(), raw[i + 1].strip()))
        i += 2

    entities = []
    idx = 0
    while idx < len(tokens):
        code, value = tokens[idx]
        if code == "0" and value in {"LINE", "ARC"}:
            etype = value
            idx += 1
            data: Dict[str, str] = {}
            while idx < len(tokens):
                c, v = tokens[idx]
                if c == "0":
                    break
                data[c] = v
                idx += 1
            entities.append((etype, data))
            continue
        idx += 1

    return entities


def endpoint_segments(entities):
    segs = []
    for etype, d in entities:
        if etype == "LINE":
            p0 = (float(d["10"]), float(d["20"]))
            p1 = (float(d["11"]), float(d["21"]))
            segs.append((p0, p1, "LINE"))
        elif etype == "ARC":
            cx, cy = float(d["10"]), float(d["20"])
            r = float(d["40"])
            a0 = math.radians(float(d["50"]))
            a1 = math.radians(float(d["51"]))
            p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0))
            p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
            segs.append((p0, p1, "ARC"))
    return segs


def cluster_connectivity(segments, tol: float):
    clusters: List[List[float]] = []

    def find(p: Point) -> int:
        for i, c in enumerate(clusters):
            dx = p[0] - c[0]
            dy = p[1] - c[1]
            if dx * dx + dy * dy <= tol * tol:
                return i
        clusters.append([p[0], p[1]])
        return len(clusters) - 1

    degree: Dict[int, int] = {}
    seg_pairs = []
    for p0, p1, etype in segments:
        i0 = find(p0)
        i1 = find(p1)
        seg_pairs.append((i0, i1, etype, p0, p1))
        degree[i0] = degree.get(i0, 0) + 1
        degree[i1] = degree.get(i1, 0) + 1

    odd = [i for i, d in degree.items() if d % 2 == 1]
    return clusters, degree, odd, seg_pairs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--tol", type=float, default=1e-4)
    parser.add_argument("--out", type=Path, default=Path("output/dxf_connectivity_debug.png"))
    args = parser.parse_args()

    entities = parse_dxf_entities(args.input)
    segments = endpoint_segments(entities)
    clusters, degree, odd, seg_pairs = cluster_connectivity(segments, args.tol)

    print(f"input={args.input}")
    print(f"entities_total={len(entities)}")
    print(f"segments_total={len(segments)}")
    print(f"cluster_points={len(clusters)}")
    print(f"odd_degree_points={len(odd)}")

    if odd:
        print("open_endpoints:")
        for i in odd:
            x, y = clusters[i]
            print(f"  ({x:.6f}, {y:.6f}) degree={degree[i]}")

    fig, ax = plt.subplots(figsize=(8, 8), dpi=180)
    for _, _, etype, p0, p1 in seg_pairs:
        xs = [p0[0], p1[0]]
        ys = [p0[1], p1[1]]
        color = "#4c78a8" if etype == "LINE" else "#59a14f"
        ax.plot(xs, ys, color=color, linewidth=1)

    if odd:
        ox = [clusters[i][0] for i in odd]
        oy = [clusters[i][1] for i in odd]
        ax.scatter(ox, oy, color="#e15759", s=30, label="open endpoints")

    ax.set_aspect("equal", adjustable="box")
    ax.set_title("DXF Connectivity Debug")
    ax.grid(alpha=0.2)
    if odd:
        ax.legend(loc="best")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(args.out)
    print(f"saved_plot={args.out}")


if __name__ == "__main__":
    main()
