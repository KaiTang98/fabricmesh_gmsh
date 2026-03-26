# FabricMesh Gmsh Toolkit

Python + Gmsh toolkit for 2D fabric contour meshing.

Core capabilities:
- Load contour from JSON, CSV, or DXF (LINE + ARC)
- Generate 2D triangular mesh with target edge length
- Auto-tune to match target mean edge length
- Export mesh to MSH and OBJ
- Save preview image and quality report
- Batch process a directory of contours

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Command Modes

Single input:

```bash
python -m src.cli --input <contour_file> --h <target_edge_length>
```

Batch input:

```bash
python -m src.cli --batch-input-dir <contour_dir> --h <target_edge_length>
```

Auto-tune enabled:

```bash
python -m src.cli --input <contour_file> --h 15 --auto-tune --tolerance 0.01 --min-iter 3 --max-iter 20
```

## Output Structure

For each run name `name`, files are written to `output/name/`:
- `name.msh`
- `name.obj`
- `name.png` (unless `--no-preview`)
- `name.quality.json` (unless `--no-report`)
- `name.autotune.json` (only when `--auto-tune`)

Batch mode creates one folder per input stem, for example:
- `output/cloth_rect/cloth_rect.msh`
- `output/cloth_notch/cloth_notch.msh`
- `output/trapezoid/trapezoid.msh`

## Input Format Specification

### JSON

Accepted forms:
- Object form: `{ "points": [[x1, y1], [x2, y2], ...] }`
- List form: `[[x1, y1], [x2, y2], ...]`

Example:

```json
{
  "points": [[0.0, 0.0], [1.0, 0.0], [1.0, 0.5], [0.0, 0.5]]
}
```

### CSV

Format:
- First two columns are treated as `x,y`
- Header row is optional

Example:

```csv
x,y
0.0,0.0
1.0,0.0
1.0,0.5
0.0,0.5
```

### DXF

Supported entities:
- `LINE`
- `ARC` (converted to polyline internally)

Notes:
- Best for 2D outlines exported from CAD tools (including SolidWorks)
- If contour continuity fails, run diagnostic script:

```bash
python scripts/dxf_diagnose.py --input data/tshirt.DXF --out output/tshirt_connectivity_debug.png
```

### Geometry Rules (All Input Types)

- Points should follow boundary order around the shape
- Polygon must be non-self-intersecting
- First/last point can be duplicated or not (auto-cleaned)
- Degenerate or zero-area contour is rejected

## Key CLI Options

### Input Selection

- `--input`: single contour file path
- `--batch-input-dir`: directory containing contour files
- `--name`: output run name (single mode)
- `--outdir`: output root directory (default: `output`)

### Mesh Control

- `--h`: target edge length
- `--algorithm`: Gmsh 2D algorithm id (default: `6`)
- `--no-optimize`: disable Netgen optimization

### Auto-Tune Control

- `--auto-tune`: enable edge-length auto-tuning
- `--tolerance`: stop threshold for relative mean-edge error (default: `0.08`)
- `--min-iter`: minimum iterations before early stop (default: `1`)
- `--max-iter`: hard upper bound for iterations (default: `6`)

Auto-tune report includes:
- `history`: per-iteration `h`, mean edge, and relative error
- `stop_reason`: why tuning stopped
- `used_iterations`: actual iteration count

### Output Control

- `--no-obj`: skip OBJ export
- `--no-preview`: skip PNG export
- `--no-report`: skip quality report export

## Notes

- If `max-iter` seems ineffective, check `stop_reason`: tuning may stop early because tolerance is already satisfied.
- For stricter matching to target mean edge length, lower `--tolerance` and/or raise `--min-iter`.
