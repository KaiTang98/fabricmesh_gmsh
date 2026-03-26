# Copilot instructions for FabricMesh Gmsh

## Big picture architecture
- This project is a small pipeline: **contour input -> 2D mesh generation (Gmsh) -> optional auto-tune -> exports/reports/preview**.
- CLI orchestration is in `src/cli.py` (`main()`, `_run_one()`), and is the canonical entrypoint for both single-file and batch workflows.
- Input normalization is centralized in `src/io/contour_loader.py` via `load_contour()`, which:
  - loads `.json`, `.csv`, `.dxf`
  - cleans duplicate endpoints (`_clean_points`)
  - validates simple non-degenerate polygon (`_validate_polygon`)
  - enforces CCW winding by signed area.
- Meshing is isolated to `src/mesh/generate_2d.py` (`generate_2d_mesh()`), with fixed size controls (`Mesh.MeshSizeMin/Max`) and optional Netgen optimize.
- Tuning logic is isolated to `src/mesh/auto_tune.py` (`auto_tune_edge_length()`), using iterative proportional scaling of `h` with clamp `[0.25, 4.0]`.
- Quality computation is in `src/mesh/quality_metrics.py`; outputs are float-valued JSON fields.

## Key workflows (use these exact commands)
- Setup:
  - `python3 -m venv .venv && source .venv/bin/activate`
  - `pip install -r requirements.txt`
- Single input run:
  - `python -m src.cli --input data/trapezoid.DXF --h 15`
- Batch run:
  - `python -m src.cli --batch-input-dir examples/contours --h 15`
- Auto-tune run:
  - `python -m src.cli --input data/tshirt.DXF --h 15 --auto-tune --tolerance 0.01 --min-iter 3 --max-iter 20`
- DXF continuity debugging (when chaining LINE/ARC fails):
  - `python scripts/dxf_diagnose.py --input data/tshirt.DXF --out output/tshirt_connectivity_debug.png`

## Project-specific conventions
- Keep data flow modular: parsing/validation (`src/io`), meshing/tuning/metrics (`src/mesh`), presentation/export (`src/export`, `src/visualize`), orchestration (`src/cli.py`).
- Prefer extending existing flags in `parse_args()` and propagating through `MeshConfig` / `OutputConfig` (`src/config.py`) rather than adding ad-hoc globals.
- Maintain output contract per run directory (`output/<name>/`): `.msh` is always written; `.obj`, `.png`, `.quality.json`, `.autotune.json` are conditional by flags.
- Preserve ndarray shapes used across modules:
  - `points`: `(N, 2)`
  - `triangles`: `(M, 3)` int indices into `points`.
- When touching DXF loading, preserve support for mixed `LINE` + `ARC` entities and closed-chain checks in `_chain_piece_polylines_to_polygon()`.

## Dependencies and integration points
- Core dependencies: `gmsh`, `numpy`, `matplotlib`, `meshio` (see `requirements.txt`).
- `gmsh` lifecycle must stay paired (`gmsh.initialize()` / `gmsh.finalize()` in `generate_2d_mesh()`).
- Exports are direct writers, not framework abstractions:
  - OBJ writer: `src/export/exporters.py`
  - preview image: `src/visualize/snapshot.py`
  - metrics JSON: `save_metrics()` in `src/mesh/quality_metrics.py`.

## Notes for AI coding agents
- There is no formal test suite in this repo; validate behavior by running CLI commands on files in `data/` and checking artifacts in `output/`.
- For behavior changes, update both implementation and README command/docs when CLI flags or output files change.
