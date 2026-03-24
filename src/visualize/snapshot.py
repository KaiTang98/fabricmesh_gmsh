from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def save_mesh_preview(points: np.ndarray, triangles: np.ndarray, output_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6, 6), dpi=180)
    ax.triplot(points[:, 0], points[:, 1], triangles, linewidth=0.35)
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("2D Cloth Mesh Preview")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
