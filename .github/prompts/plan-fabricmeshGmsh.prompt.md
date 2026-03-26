## Plan: Mesh Postprocess + Keypoint Picker

Implement an optional post-processing layer in the existing mesh pipeline to (1) center mesh coordinates, (2) reorder vertices into a stable, contour-aware index scheme, and (3) add an interactive keypoint annotation script that supports semantic naming. Keep this integrated with current CLI outputs and add a dedicated JSON keypoint format suitable for training and downstream tooling.

**Steps**
1. Define post-processing contract and CLI options in argument parsing and config flow.
2. Phase A - Mesh post-processing in generation path.
3. Phase B - Output compatibility and metadata persistence.
4. Phase C - Interactive keypoint annotation script.
5. Phase D - Documentation and usage examples.
6. Verification across single/batch runs and annotation workflow.

1. Define post-processing contract and CLI options in argument parsing and config flow.
- Add optional flags in parse_args() for center/reorder behavior and selectable reordering method with defaults aligned to user preference (during generation).
- Extend MeshConfig (or a new postprocess config object) so options propagate through _run_one() cleanly and stay consistent with current architecture conventions.
- Keep current behavior as default-compatible when new flags are disabled, to avoid regressions.

2. Phase A - Mesh post-processing in generation path.
- Add a postprocess module under src/mesh that takes points/triangles and returns transformed points plus remapped triangles.
- Centering: compute mesh centroid from vertex coordinates and shift all vertices so centroid is at origin; persist translation vector metadata for reversibility.
- Vertex reordering strategy (primary): contour-traced boundary first, then interior ordering.
- Boundary extraction: derive boundary edges from triangle connectivity (edges that appear once), then reconstruct closed boundary loop order.
- Boundary order policy: align loop order with contour direction (CCW) and rotate start index deterministically (e.g., lowest y then x) for stable indexing across runs.
- Interior order policy: sort remaining vertices by radial distance to center then angle (or nearest-boundary projection as fallback) to improve locality and consistency.
- Apply index remap to triangles and ensure triangle winding remains valid.
- Integrate this postprocess step immediately after mesh generation in _run_one() before metrics/export.

3. Phase B - Output compatibility and metadata persistence.
- Keep existing output files (.msh/.obj/.png/.quality.json) unchanged in naming contract.
- Decide .msh handling explicitly: either keep gmsh-generated .msh as raw while OBJ/preview/report use processed arrays, or add optional processed export format for consistency.
- Add lightweight postprocess metadata JSON per run (e.g., centering offset, reorder method, boundary vertex count, optional old_to_new/new_to_old index maps).
- Ensure quality metrics are computed from final processed arrays when postprocess is enabled.

4. Phase C - Interactive keypoint annotation script.
- Add scripts/keypoint_picker.py to load mesh arrays (prefer OBJ + optional companion metadata/map file; or direct from in-memory export format if added).
- Visualization: matplotlib triplot with optional vertex index overlay toggle to avoid clutter.
- Interaction mode: click nearest vertex to select/unselect, display selected index and coordinates, and support both boundary and interior vertices (including center-point-like picks).
- Naming flow: for each selected vertex, prompt user for semantic keypoint name; enforce unique names or ask overwrite/rename on conflicts.
- Save annotations in JSON (recommended): include schema version, source mesh path, optional mesh hash, coordinate frame, and keypoints list with name/index/xy.
- Support variable number of keypoints naturally (append until user finishes).
- Add optional command to list/edit/delete selected keypoints before save.

5. Phase D - Documentation and usage examples.
- Update README with new CLI flags for post-processing, recommendation for stable indexing, and keypoint picker usage.
- Add example commands for single mesh generation with centering + reorder and for launching annotation.
- Document JSON schema fields so downstream training pipelines can parse deterministically.

6. Verification across single/batch runs and annotation workflow.
- Run single-file generation on tshirt/pant/trapezoid with postprocess enabled and confirm outputs are produced.
- Validate index remap integrity: triangle indices in range, no dropped vertices, unchanged triangle count.
- Validate determinism: rerun same input and compare boundary index sequence and keypoint index stability.
- Validate annotation script: select points by click, assign names, save JSON, reload and verify indices/coordinates correspond to mesh.
- Optional sanity check: compare pre/post quality metrics to confirm geometry quality is unchanged apart from rigid translation/reindexing.

**Relevant files**
- /home/ktang/ws/fabricmesh_gmsh/src/cli.py - add CLI flags and hook postprocess step in _run_one().
- /home/ktang/ws/fabricmesh_gmsh/src/config.py - extend config dataclasses for postprocessing options.
- /home/ktang/ws/fabricmesh_gmsh/src/mesh/generate_2d.py - keep generation unchanged except any interface needed for metadata handoff.
- /home/ktang/ws/fabricmesh_gmsh/src/mesh (new module, e.g., mesh_postprocess.py) - centering + vertex reorder + index remap logic.
- /home/ktang/ws/fabricmesh_gmsh/src/export/exporters.py - optional helper for writing processed-mesh metadata or alternate mesh array dump.
- /home/ktang/ws/fabricmesh_gmsh/scripts/keypoint_picker.py - interactive click-based semantic keypoint annotation tool.
- /home/ktang/ws/fabricmesh_gmsh/README.md - document new workflow and keypoint JSON format.

**Verification**
1. python -m src.cli --input data/tshirt.DXF --h 15 [new flags]
2. python -m src.cli --batch-input-dir examples/contours --h 15 [new flags]
3. Run keypoint picker on generated mesh, annotate variable number of points, save JSON, then re-open to verify mapping.
4. Compare output/{name}/{name}.quality.json before/after for expected invariants and non-regression.

**Decisions**
- Vertex ordering approach: contour-traced order for boundary vertices, then deterministic interior ordering.
- Reordering timing: during mesh generation pipeline (not only offline).
- Annotation interaction: click-based selection with naming prompts.
- Keypoint storage format: JSON (human-readable, versionable, extensible for semantic metadata).
- Keypoint scope: boundary plus optional center/interior vertices are allowed.

**Further Considerations**
1. Processed .msh consistency choice: if strict downstream consistency is needed, add a processed mesh export format (e.g., NPZ/JSON arrays) alongside gmsh .msh because rewriting gmsh node order post-generation is non-trivial.
2. If training depends on index stability across different meshing resolutions, consider a second semantic remap stage based on geodesic anchors or contour arc-length landmarks, not only geometric sorting.
3. Add optional nearest-neighbor snapping tolerance and minimum spacing checks in keypoint picker to reduce accidental duplicate semantic labels.
