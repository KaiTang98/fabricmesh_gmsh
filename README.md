# Python + Gmsh 2D Cloth Meshing Starter

This repository is a fast-start implementation for:
- Input a 2D cloth contour (JSON or CSV points)
- Generate a triangular mesh with target edge length
- Export `.msh` and `.obj`
- Save mesh preview image `.png`
- Save quality report `.quality.json`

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

Outputs are written to `output/`:
- `name.msh`
- `name.obj`
- `name.png`
- `name.quality.json`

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

## 4) Key CLI Options

- `--h`: target edge length
- `--algorithm`: Gmsh algorithm id (default 6)
- `--no-optimize`: skip Netgen optimization
- `--no-obj`: skip OBJ export
- `--no-preview`: skip PNG snapshot
- `--no-report`: skip quality metrics report

## 5) Next Steps

- Add auto-tune loop to match target mean edge length tighter
- Add CAD pathway (e.g., imported 2D contour extraction)
- Add batch processing for a folder of contour files
