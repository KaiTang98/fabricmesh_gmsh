from typing import Dict, List, Tuple

import numpy as np


def postprocess_mesh(
    points: np.ndarray,
    triangles: np.ndarray,
    center_mesh: bool,
    reorder_vertices: bool,
    reorder_method: str = "boundary-first",
    save_index_map: bool = False,
) -> Dict[str, object]:
    proc_points = np.asarray(points, dtype=np.float64).copy()
    proc_triangles = np.asarray(triangles, dtype=np.int64).copy()

    if proc_points.ndim != 2 or proc_points.shape[1] != 2:
        raise ValueError("points must have shape (N, 2)")
    if proc_triangles.ndim != 2 or proc_triangles.shape[1] != 3:
        raise ValueError("triangles must have shape (M, 3)")

    metadata: Dict[str, object] = {
        "schema_version": "1.0",
        "center_applied": bool(center_mesh),
        "reorder_applied": bool(reorder_vertices),
        "reorder_method": reorder_method if reorder_vertices else "none",
    }

    centroid = np.mean(proc_points, axis=0)
    metadata["center_offset_xy"] = [float(centroid[0]), float(centroid[1])]

    if center_mesh:
        proc_points -= centroid
        metadata["coordinate_frame"] = "centered"
    else:
        metadata["coordinate_frame"] = "original"

    if reorder_vertices:
        if reorder_method != "boundary-first":
            raise ValueError(f"Unsupported reorder method: {reorder_method}")
        old_to_new, new_to_old, boundary_loop = _build_boundary_first_reorder(
            proc_points, proc_triangles
        )
        proc_points = proc_points[new_to_old]
        proc_triangles = old_to_new[proc_triangles]

        metadata["boundary_vertex_count"] = int(len(boundary_loop))
        metadata["interior_vertex_count"] = int(proc_points.shape[0] - len(boundary_loop))
        if save_index_map:
            metadata["old_to_new"] = old_to_new.tolist()
            metadata["new_to_old"] = new_to_old.tolist()

    return {
        "points": proc_points,
        "triangles": proc_triangles,
        "metadata": metadata,
    }


def _build_boundary_first_reorder(
    points: np.ndarray, triangles: np.ndarray
) -> Tuple[np.ndarray, np.ndarray, List[int]]:
    n_vertices = points.shape[0]
    boundary_edges = _extract_boundary_edges(triangles)
    if len(boundary_edges) == 0:
        raise ValueError("Cannot reorder vertices: no boundary edges found")

    adjacency = _boundary_adjacency(boundary_edges)
    boundary_vertices = sorted(adjacency.keys())
    start = min(boundary_vertices, key=lambda i: (points[i, 1], points[i, 0], i))

    neighbors = adjacency[start]
    if len(neighbors) != 2:
        raise ValueError("Boundary is not a simple closed loop; expected degree-2 boundary vertices")

    loop_a = _trace_loop(start, neighbors[0], adjacency)
    loop_b = _trace_loop(start, neighbors[1], adjacency)

    if len(loop_a) != len(boundary_vertices) or set(loop_a) != set(boundary_vertices):
        raise ValueError("Detected multiple/disconnected boundary loops; expected a single closed boundary")

    area_a = _signed_area(points[loop_a])
    area_b = _signed_area(points[loop_b])
    if area_a >= 0 and area_b < 0:
        boundary_loop = loop_a
    elif area_b >= 0 and area_a < 0:
        boundary_loop = loop_b
    else:
        boundary_loop = loop_a if area_a >= area_b else loop_b

    boundary_set = set(boundary_loop)
    interior = np.array([i for i in range(n_vertices) if i not in boundary_set], dtype=np.int64)
    interior_sorted = _sort_interior_vertices(points, interior)

    new_to_old = np.concatenate(
        [np.array(boundary_loop, dtype=np.int64), interior_sorted], axis=0
    )
    old_to_new = np.empty(n_vertices, dtype=np.int64)
    old_to_new[new_to_old] = np.arange(n_vertices, dtype=np.int64)

    return old_to_new, new_to_old, boundary_loop


def _extract_boundary_edges(triangles: np.ndarray) -> np.ndarray:
    e1 = triangles[:, [0, 1]]
    e2 = triangles[:, [1, 2]]
    e3 = triangles[:, [2, 0]]
    edges = np.vstack([e1, e2, e3])
    edges = np.sort(edges, axis=1)
    unique_edges, counts = np.unique(edges, axis=0, return_counts=True)
    return unique_edges[counts == 1]


def _boundary_adjacency(boundary_edges: np.ndarray) -> Dict[int, List[int]]:
    adjacency: Dict[int, List[int]] = {}
    for a, b in boundary_edges.tolist():
        adjacency.setdefault(a, []).append(b)
        adjacency.setdefault(b, []).append(a)

    for v, nbrs in adjacency.items():
        if len(nbrs) != 2:
            raise ValueError(
                f"Boundary vertex {v} has degree {len(nbrs)}; expected degree 2 for closed loop"
            )
    return adjacency


def _trace_loop(start: int, first_neighbor: int, adjacency: Dict[int, List[int]]) -> List[int]:
    loop = [start]
    prev = start
    current = first_neighbor
    max_steps = len(adjacency) + 2

    for _ in range(max_steps):
        loop.append(current)
        nbrs = adjacency[current]
        if len(nbrs) != 2:
            raise ValueError("Boundary loop traversal failed: non-manifold boundary")

        if nbrs[0] == prev:
            nxt = nbrs[1]
        elif nbrs[1] == prev:
            nxt = nbrs[0]
        else:
            raise ValueError("Boundary loop traversal failed: broken adjacency")

        prev, current = current, nxt
        if current == start:
            return loop

    raise ValueError("Boundary loop traversal exceeded expected steps")


def _sort_interior_vertices(points: np.ndarray, interior_indices: np.ndarray) -> np.ndarray:
    if interior_indices.size == 0:
        return interior_indices

    center = np.mean(points, axis=0)
    rel = points[interior_indices] - center
    r2 = np.sum(rel * rel, axis=1)
    angle = np.arctan2(rel[:, 1], rel[:, 0])
    x = points[interior_indices, 0]
    y = points[interior_indices, 1]

    # Boundary-to-center ordering: larger radius first, then stable angular/xy/index tiebreakers.
    order = np.lexsort((interior_indices, y, x, angle, -r2))
    return interior_indices[order]


def _signed_area(loop_points: np.ndarray) -> float:
    x = loop_points[:, 0]
    y = loop_points[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))