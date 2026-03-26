import argparse
import json
from pathlib import Path
from typing import Iterable, List

from src.config import MeshConfig, OutputConfig
from src.export.exporters import export_obj
from src.io.contour_loader import load_contour
from src.mesh.auto_tune import auto_tune_edge_length
from src.mesh.generate_2d import generate_2d_mesh
from src.mesh.postprocess import postprocess_mesh
from src.mesh.quality_metrics import compute_quality_metrics, save_metrics
from src.visualize.snapshot import save_index_order_preview, save_mesh_preview


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate 2D cloth mesh from contour points")
    parser.add_argument("--input", type=Path, help="Path to contour (.json, .csv or .dxf)")
    parser.add_argument("--batch-input-dir", type=Path, help="Directory containing contour files")
    parser.add_argument("--name", default=None, help="Output name prefix")
    parser.add_argument("--h", type=float, default=0.05, help="Target average edge length")
    parser.add_argument("--algorithm", type=int, default=6, help="Gmsh mesh algorithm id")
    parser.add_argument("--outdir", type=Path, default=Path("output"), help="Output folder")
    parser.add_argument("--auto-tune", action="store_true", help="Auto-tune h to match target mean edge length")
    parser.add_argument("--tolerance", type=float, default=0.08, help="Relative tolerance for auto-tune")
    parser.add_argument("--max-iter", type=int, default=6, help="Maximum auto-tune iterations")
    parser.add_argument("--min-iter", type=int, default=1, help="Minimum auto-tune iterations before early stop")
    parser.add_argument("--no-optimize", action="store_true", help="Disable mesh optimization")
    parser.add_argument("--center-mesh", action="store_true", help="Center mesh vertices around origin")
    parser.add_argument(
        "--reorder-vertices",
        action="store_true",
        help="Reorder vertices deterministically (boundary-first)",
    )
    parser.add_argument(
        "--reorder-method",
        choices=["boundary-first"],
        default="boundary-first",
        help="Vertex reorder method",
    )
    parser.add_argument(
        "--save-index-map",
        action="store_true",
        help="Store old/new vertex index maps in postprocess metadata",
    )
    parser.add_argument("--no-obj", action="store_true", help="Skip OBJ export")
    parser.add_argument("--no-preview", action="store_true", help="Skip PNG preview")
    parser.add_argument(
        "--save-index-order-preview",
        action="store_true",
        help="Save colored PNG showing vertex index order",
    )
    parser.add_argument(
        "--annotate-index-order-preview",
        action="store_true",
        help="Draw index number text in index-order preview",
    )
    parser.add_argument("--no-report", action="store_true", help="Skip quality report")
    args = parser.parse_args()

    if args.input is None and args.batch_input_dir is None:
        parser.error("Specify either --input or --batch-input-dir")
    if args.input is not None and args.batch_input_dir is not None:
        parser.error("Use only one of --input and --batch-input-dir")

    return args


def _iter_input_files(batch_input_dir: Path) -> List[Path]:
    supported = {".json", ".csv", ".dxf"}
    files = [p for p in batch_input_dir.iterdir() if p.is_file() and p.suffix.lower() in supported]
    return sorted(files)


def _run_one(args: argparse.Namespace, input_path: Path, out_root: Path, default_name: str) -> None:
    mesh_cfg = MeshConfig(
        target_edge_length=args.h,
        mesh_algorithm=args.algorithm,
        optimize=not args.no_optimize,
        center_mesh=args.center_mesh,
        reorder_vertices=args.reorder_vertices,
        reorder_method=args.reorder_method,
        save_index_map=args.save_index_map,
    )
    out_cfg = OutputConfig(
        output_dir=out_root,
        save_preview=not args.no_preview,
        save_obj=not args.no_obj,
        save_quality_report=not args.no_report,
        save_index_order_preview=args.save_index_order_preview,
        annotate_index_order_preview=args.annotate_index_order_preview,
    )
    out_cfg.output_dir.mkdir(parents=True, exist_ok=True)

    contour = load_contour(
        input_path,
        enforce_ccw=mesh_cfg.enforce_ccw,
        target_edge_length=mesh_cfg.target_edge_length,
    )
    name = args.name or default_name
    msh_path = out_cfg.output_dir / f"{name}.msh"

    def _generate(h: float):
        return generate_2d_mesh(
            contour_points=contour,
            target_edge_length=h,
            output_msh_path=str(msh_path),
            mesh_algorithm=mesh_cfg.mesh_algorithm,
            optimize=mesh_cfg.optimize,
        )

    if args.auto_tune:
        tune = auto_tune_edge_length(
            contour_points=contour,
            target_mean_edge_length=mesh_cfg.target_edge_length,
            initial_h=mesh_cfg.target_edge_length,
            tolerance_ratio=args.tolerance,
            max_iterations=args.max_iter,
            min_iterations=args.min_iter,
            generate_mesh=_generate,
        )
        points = tune["best_mesh"]["points"]
        triangles = tune["best_mesh"]["triangles"]
        history_path = out_cfg.output_dir / f"{name}.autotune.json"
        history_path.write_text(
            json.dumps(
                {
                    "target_mean_edge_length": mesh_cfg.target_edge_length,
                    "best_h": tune["best_h"],
                    "best_relative_error": tune["best_relative_error"],
                    "stop_reason": tune["stop_reason"],
                    "requested_min_iterations": tune["requested_min_iterations"],
                    "requested_max_iterations": tune["requested_max_iterations"],
                    "used_iterations": tune["used_iterations"],
                    "history": tune["history"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        history = tune["history"]
        first = history[0]
        last = history[-1]
        print(
            "Auto-tune summary: "
            f"iters={len(history)}, "
            f"target={mesh_cfg.target_edge_length:.6g}, "
            f"stop_reason={tune['stop_reason']}, "
            f"h_start={first['h']:.6g}, h_best={tune['best_h']:.6g}, "
            f"mean_start={first['mean_edge']:.6g}, mean_best={last['mean_edge']:.6g}, "
            f"err_start={first['relative_error']:.4f}, err_best={tune['best_relative_error']:.4f}"
        )
        print(f"Auto-tune history saved: {history_path}")
    else:
        mesh = _generate(mesh_cfg.target_edge_length)
        points = mesh["points"]
        triangles = mesh["triangles"]

    if mesh_cfg.center_mesh or mesh_cfg.reorder_vertices:
        post = postprocess_mesh(
            points=points,
            triangles=triangles,
            center_mesh=mesh_cfg.center_mesh,
            reorder_vertices=mesh_cfg.reorder_vertices,
            reorder_method=mesh_cfg.reorder_method,
            save_index_map=mesh_cfg.save_index_map,
        )
        points = post["points"]
        triangles = post["triangles"]
        post_meta = post["metadata"]
        post_meta["source_msh"] = str(msh_path)
        post_meta_path = out_cfg.output_dir / f"{name}.postprocess.json"
        post_meta_path.write_text(json.dumps(post_meta, indent=2), encoding="utf-8")
        print(f"Postprocess metadata saved: {post_meta_path}")

    metrics = compute_quality_metrics(points, triangles)

    if out_cfg.save_obj:
        export_obj(points, triangles, out_cfg.output_dir / f"{name}.obj")

    if out_cfg.save_preview:
        save_mesh_preview(points, triangles, out_cfg.output_dir / f"{name}.png")

    if out_cfg.save_index_order_preview:
        save_index_order_preview(
            points,
            triangles,
            out_cfg.output_dir / f"{name}.index_order.png",
            annotate=out_cfg.annotate_index_order_preview,
        )

    if out_cfg.save_quality_report:
        save_metrics(metrics, out_cfg.output_dir / f"{name}.quality.json")

    print(f"Generated mesh: {msh_path}")


def main() -> None:
    args = parse_args()
    if args.input is not None:
        base_name = args.input.stem
        run_name = args.name or base_name
        run_dir = args.outdir / run_name
        _run_one(args, args.input, run_dir, run_name)
        return

    input_files = _iter_input_files(args.batch_input_dir)
    if not input_files:
        raise ValueError(f"No contour files found in {args.batch_input_dir}")

    for path in input_files:
        run_name = path.stem
        run_dir = args.outdir / run_name
        _run_one(args, path, run_dir, run_name)


if __name__ == "__main__":
    main()
