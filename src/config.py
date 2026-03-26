from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MeshConfig:
    target_edge_length: float = 0.05
    mesh_algorithm: int = 6
    optimize: bool = True
    enforce_ccw: bool = True
    center_mesh: bool = False
    reorder_vertices: bool = False
    reorder_method: str = "boundary-first"
    save_index_map: bool = False


@dataclass(frozen=True)
class OutputConfig:
    output_dir: Path = Path("output")
    save_preview: bool = True
    save_obj: bool = True
    save_quality_report: bool = True
    save_index_order_preview: bool = False
    annotate_index_order_preview: bool = False
