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


def save_index_order_preview(
    points: np.ndarray,
    triangles: np.ndarray,
    output_path: Path,
    annotate: bool = False,
) -> None:
    fig, ax = plt.subplots(figsize=(6, 6), dpi=200)
    ax.triplot(points[:, 0], points[:, 1], triangles, linewidth=0.25, color="#999999", alpha=0.45)

    indices = np.arange(points.shape[0], dtype=np.int64)
    scatter = ax.scatter(
        points[:, 0],
        points[:, 1],
        c=indices,
        cmap="turbo",
        s=12,
        edgecolors="none",
        zorder=3,
    )
    cbar = fig.colorbar(scatter, ax=ax, pad=0.02)
    cbar.set_label("vertex index order")

    if annotate:
        for i, (x, y) in enumerate(points):
            ax.text(x, y, str(i), fontsize=5, alpha=0.65)

    ax.set_aspect("equal", adjustable="box")
    ax.set_title("Vertex Index Order Preview")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_path)
    plt.close(fig)
