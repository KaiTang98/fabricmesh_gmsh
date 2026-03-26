from typing import Dict, List, Sequence, Tuple

import gmsh
import numpy as np

Point2D = Tuple[float, float]


def generate_2d_mesh(
    contour_points: Sequence[Point2D],
    target_edge_length: float,
    output_msh_path: str,
    mesh_algorithm: int = 6,
    optimize: bool = True,
) -> Dict[str, np.ndarray]:
    if len(contour_points) < 3:
        raise ValueError("Need at least 3 contour points")

    gmsh.initialize()
    try:
        gmsh.model.add("cloth_2d")
        gmsh.option.setNumber("Mesh.Algorithm", mesh_algorithm)
        # Enforce near-uniform edge sizing and avoid hidden fine-size sources.
        gmsh.option.setNumber("Mesh.MeshSizeMin", target_edge_length)
        gmsh.option.setNumber("Mesh.MeshSizeMax", target_edge_length)
        gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)

        point_tags: List[int] = []
        for x, y in contour_points:
            tag = gmsh.model.geo.addPoint(x, y, 0.0, target_edge_length)
            point_tags.append(tag)

        line_tags: List[int] = []
        n = len(point_tags)
        for i in range(n):
            start = point_tags[i]
            end = point_tags[(i + 1) % n]
            line_tags.append(gmsh.model.geo.addLine(start, end))

        loop_tag = gmsh.model.geo.addCurveLoop(line_tags)
        surface_tag = gmsh.model.geo.addPlaneSurface([loop_tag])
        gmsh.model.geo.synchronize()

        gmsh.model.addPhysicalGroup(1, line_tags, tag=1)
        gmsh.model.setPhysicalName(1, 1, "boundary")
        gmsh.model.addPhysicalGroup(2, [surface_tag], tag=2)
        gmsh.model.setPhysicalName(2, 2, "cloth_surface")

        gmsh.model.mesh.generate(2)
        if optimize:
            gmsh.model.mesh.optimize("Netgen")

        gmsh.write(output_msh_path)
        return _extract_surface_mesh(surface_tag)
    finally:
        gmsh.finalize()


def _extract_surface_mesh(surface_tag: int) -> Dict[str, np.ndarray]:
    node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
    if len(node_tags) == 0:
        raise RuntimeError("No nodes found in generated mesh")

    node_tags = np.array(node_tags, dtype=np.int64)
    coords = np.array(node_coords, dtype=np.float64).reshape(-1, 3)

    element_types, _, element_node_tags = gmsh.model.mesh.getElements(2, surface_tag)
    if not element_types:
        raise RuntimeError("No surface elements found")

    tri_nodes = None
    for etype, nodes in zip(element_types, element_node_tags):
        if etype == 2:
            tri_nodes = np.array(nodes, dtype=np.int64).reshape(-1, 3)
            break

    if tri_nodes is None:
        raise RuntimeError("No triangular elements found; check mesh algorithm")

    tag_to_index = {tag: i for i, tag in enumerate(node_tags.tolist())}
    triangles = np.vectorize(tag_to_index.get)(tri_nodes)

    return {
        "points": coords[:, :2],
        "triangles": triangles,
    }
