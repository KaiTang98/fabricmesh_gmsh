from pathlib import Path

import numpy as np


def export_obj(points: np.ndarray, triangles: np.ndarray, output_path: Path) -> None:
    lines = []
    for x, y in points:
        lines.append(f"v {x:.10f} {y:.10f} 0.0")

    for t in triangles:
        i, j, k = (t + 1).tolist()
        lines.append(f"f {i} {j} {k}")

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
