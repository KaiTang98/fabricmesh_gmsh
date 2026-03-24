import json
from pathlib import Path
from typing import Dict

import numpy as np


def compute_quality_metrics(points: np.ndarray, triangles: np.ndarray) -> Dict[str, float]:
    edges = _unique_edges(triangles)
    edge_lengths = np.linalg.norm(points[edges[:, 0]] - points[edges[:, 1]], axis=1)

    tri_pts = points[triangles]
    a = np.linalg.norm(tri_pts[:, 0] - tri_pts[:, 1], axis=1)
    b = np.linalg.norm(tri_pts[:, 1] - tri_pts[:, 2], axis=1)
    c = np.linalg.norm(tri_pts[:, 2] - tri_pts[:, 0], axis=1)

    min_edge = np.minimum(np.minimum(a, b), c)
    max_edge = np.maximum(np.maximum(a, b), c)
    aspect_ratio = max_edge / np.maximum(min_edge, 1e-14)

    min_angles = _triangle_min_angles_deg(a, b, c)

    return {
        "vertex_count": float(points.shape[0]),
        "triangle_count": float(triangles.shape[0]),
        "edge_length_mean": float(np.mean(edge_lengths)),
        "edge_length_std": float(np.std(edge_lengths)),
        "edge_length_min": float(np.min(edge_lengths)),
        "edge_length_max": float(np.max(edge_lengths)),
        "aspect_ratio_mean": float(np.mean(aspect_ratio)),
        "aspect_ratio_max": float(np.max(aspect_ratio)),
        "min_angle_mean_deg": float(np.mean(min_angles)),
        "min_angle_min_deg": float(np.min(min_angles)),
    }


def save_metrics(metrics: Dict[str, float], output_path: Path) -> None:
    output_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")


def _unique_edges(triangles: np.ndarray) -> np.ndarray:
    e1 = triangles[:, [0, 1]]
    e2 = triangles[:, [1, 2]]
    e3 = triangles[:, [2, 0]]
    edges = np.vstack([e1, e2, e3])
    edges = np.sort(edges, axis=1)
    return np.unique(edges, axis=0)


def _triangle_min_angles_deg(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    alpha = _safe_acos((b * b + c * c - a * a) / np.maximum(2 * b * c, 1e-14))
    beta = _safe_acos((a * a + c * c - b * b) / np.maximum(2 * a * c, 1e-14))
    gamma = _safe_acos((a * a + b * b - c * c) / np.maximum(2 * a * b, 1e-14))
    return np.degrees(np.minimum(np.minimum(alpha, beta), gamma))


def _safe_acos(values: np.ndarray) -> np.ndarray:
    return np.arccos(np.clip(values, -1.0, 1.0))
