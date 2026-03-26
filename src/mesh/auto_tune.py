from typing import Callable, Dict, List, Sequence, Tuple

import numpy as np

from src.mesh.quality_metrics import compute_quality_metrics

Point2D = Tuple[float, float]


def auto_tune_edge_length(
    contour_points: Sequence[Point2D],
    target_mean_edge_length: float,
    initial_h: float,
    tolerance_ratio: float,
    max_iterations: int,
    min_iterations: int,
    generate_mesh: Callable[[float], Dict[str, np.ndarray]],
) -> Dict[str, object]:
    if target_mean_edge_length <= 0:
        raise ValueError("target_mean_edge_length must be positive")
    if initial_h <= 0:
        raise ValueError("initial_h must be positive")
    if tolerance_ratio <= 0:
        raise ValueError("tolerance_ratio must be positive")
    if max_iterations <= 0:
        raise ValueError("max_iterations must be positive")
    if min_iterations <= 0:
        raise ValueError("min_iterations must be positive")
    if min_iterations > max_iterations:
        raise ValueError("min_iterations cannot be greater than max_iterations")

    h = initial_h
    history: List[Dict[str, float]] = []
    best = None
    stop_reason = "max_iterations_reached"

    for i in range(max_iterations):
        mesh = generate_mesh(h)
        metrics = compute_quality_metrics(mesh["points"], mesh["triangles"])
        mean_edge = float(metrics["edge_length_mean"])
        rel_error = abs(mean_edge - target_mean_edge_length) / target_mean_edge_length

        entry = {
            "iteration": float(i + 1),
            "h": float(h),
            "mean_edge": float(mean_edge),
            "relative_error": float(rel_error),
        }
        history.append(entry)

        if best is None or rel_error < best["relative_error"]:
            best = {
                "h": h,
                "mesh": mesh,
                "metrics": metrics,
                "relative_error": rel_error,
            }

        if rel_error <= tolerance_ratio and (i + 1) >= min_iterations:
            stop_reason = "tolerance_reached"
            break

        # Proportional update with clamp to avoid overshooting.
        scale = target_mean_edge_length / max(mean_edge, 1e-12)
        scale = max(0.25, min(4.0, scale))
        h = max(1e-8, h * scale)

    return {
        "best_h": float(best["h"]),
        "best_mesh": best["mesh"],
        "best_metrics": best["metrics"],
        "best_relative_error": float(best["relative_error"]),
        "history": history,
        "point_count": float(len(contour_points)),
        "stop_reason": stop_reason,
        "requested_max_iterations": float(max_iterations),
        "requested_min_iterations": float(min_iterations),
        "used_iterations": float(len(history)),
    }