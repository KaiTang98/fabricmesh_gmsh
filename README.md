# Python + Gmsh 2D Cloth Meshing Starter

This repository is a fast-start implementation for:
- Input a 2D cloth contour (JSON or CSV points)
- Generate a triangular mesh with target edge length
- Export `.msh` and `.obj`
- Save mesh preview image `.png`
- Save quality report `.quality.json`
- Auto-tune edge length to hit target mean edge size
- Support DXF contour input (LINE and ARC entities)
- Batch process a folder of contour files

## 1) Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2) Quick Start

### Rectangular cloth

```bash
python -m src.cli \
  --input examples/contours/cloth_rect.json \
  --name cloth_rect \
  --h 0.08
```

### Notched cloth contour

```bash
python -m src.cli \
  --input examples/contours/cloth_notch.csv \
  --name cloth_notch \
  --h 0.06
```

Outputs are written to `output/name/`:
- `name.msh`
- `name.obj`
- `name.png`
- `name.quality.json`
- `name.autotune.json` (when `--auto-tune` is enabled)

## 3) Input Formats

### JSON

```json
{
  "points": [[0.0, 0.0], [1.0, 0.0], [1.0, 0.5], [0.0, 0.5]]
}
```

### CSV

```csv
x,y
0.0,0.0
1.0,0.0
1.0,0.5
0.0,0.5
```

Rules:
- Provide ordered boundary points around the contour
- Do not self-intersect
- First and last point may be same or different (auto-closed)

### DXF

DXF support targets CAD outlines built by LINE and ARC entities (including common SolidWorks exports).

```bash
python -m src.cli \
  --input examples/contours/trapezoid.DXF \
  --name trapezoid \
  --h 5
```

If a DXF fails continuity checks, you can generate a debug plot:

```bash
python scripts/dxf_diagnose.py --input data/tshirt.DXF --out output/tshirt_connectivity_debug.png
```

## 4) Key CLI Options

- `--h`: target edge length
- `--algorithm`: Gmsh algorithm id (default 6)
- `--auto-tune`: iteratively adjust `h` to match target mean edge length
- `--tolerance`: relative error threshold for auto-tune (default 0.08)
- `--max-iter`: max auto-tune iterations (default 6)
- `--min-iter`: force at least N auto-tune iterations before early stop (default 1)
- `--no-optimize`: skip Netgen optimization
- `--no-obj`: skip OBJ export
- `--no-preview`: skip PNG snapshot
- `--no-report`: skip quality metrics report

## 5) Batch Processing

```bash
python -m src.cli \
  --batch-input-dir examples/contours \
  --h 0.06 \
  --auto-tune
```

Each input file gets its own output folder:
- `output/cloth_rect/cloth_rect.msh`
- `output/cloth_notch/cloth_notch.msh`
- `output/trapezoid/trapezoid.msh`

## 6) TODO Status

- [x] Add auto-tune loop to match target mean edge length tighter
- [x] Add CAD pathway for DXF contour extraction using `examples/contours/trapezoid.DXF`
- [x] Add batch processing with per-input output folders (e.g., `output/cloth_rect/cloth_rect.msh`)
