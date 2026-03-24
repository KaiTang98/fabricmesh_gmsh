import argparse
from pathlib import Path

from src.config import MeshConfig, OutputConfig
from src.export.exporters import export_obj
from src.io.contour_loader import load_contour
from src.mesh.generate_2d import generate_2d_mesh
from src.mesh.quality_metrics import compute_quality_metrics, save_metrics
from src.visualize.snapshot import save_mesh_preview


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate 2D cloth mesh from contour points")
    parser.add_argument("--input", required=True, type=Path, help="Path to contour (.json or .csv)")
    parser.add_argument("--name", default="cloth", help="Output name prefix")
    parser.add_argument("--h", type=float, default=0.05, help="Target average edge length")
    parser.add_argument("--algorithm", type=int, default=6, help="Gmsh mesh algorithm id")
    parser.add_argument("--outdir", type=Path, default=Path("output"), help="Output folder")
    parser.add_argument("--no-optimize", action="store_true", help="Disable mesh optimization")
    parser.add_argument("--no-obj", action="store_true", help="Skip OBJ export")
    parser.add_argument("--no-preview", action="store_true", help="Skip PNG preview")
    parser.add_argument("--no-report", action="store_true", help="Skip quality report")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    mesh_cfg = MeshConfig(
        target_edge_length=args.h,
        mesh_algorithm=args.algorithm,
        optimize=not args.no_optimize,
    )
    out_cfg = OutputConfig(
        output_dir=args.outdir,
        save_preview=not args.no_preview,
        save_obj=not args.no_obj,
        save_quality_report=not args.no_report,
    )

    out_cfg.output_dir.mkdir(parents=True, exist_ok=True)

    contour = load_contour(args.input, enforce_ccw=mesh_cfg.enforce_ccw)

    msh_path = out_cfg.output_dir / f"{args.name}.msh"
    mesh = generate_2d_mesh(
        contour_points=contour,
        target_edge_length=mesh_cfg.target_edge_length,
        output_msh_path=str(msh_path),
        mesh_algorithm=mesh_cfg.mesh_algorithm,
        optimize=mesh_cfg.optimize,
    )

    points = mesh["points"]
    triangles = mesh["triangles"]

    if out_cfg.save_obj:
        export_obj(points, triangles, out_cfg.output_dir / f"{args.name}.obj")

    if out_cfg.save_preview:
        save_mesh_preview(points, triangles, out_cfg.output_dir / f"{args.name}.png")

    if out_cfg.save_quality_report:
        metrics = compute_quality_metrics(points, triangles)
        save_metrics(metrics, out_cfg.output_dir / f"{args.name}.quality.json")

    print(f"Generated mesh: {msh_path}")


if __name__ == "__main__":
    main()
