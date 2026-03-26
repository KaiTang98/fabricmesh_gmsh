import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Interactive semantic keypoint picker for mesh OBJ files")
    parser.add_argument("--obj", type=Path, required=True, help="Path to mesh OBJ file")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output keypoint JSON path (default: <obj_stem>.keypoints.json)",
    )
    parser.add_argument(
        "--metadata",
        type=Path,
        default=None,
        help="Optional postprocess metadata JSON (for coordinate frame context)",
    )
    parser.add_argument(
        "--show-indices",
        action="store_true",
        help="Show vertex index labels at startup",
    )
    return parser.parse_args()


def load_obj_mesh(path: Path) -> Tuple[np.ndarray, np.ndarray]:
    vertices: List[List[float]] = []
    triangles: List[List[int]] = []

    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        if line.startswith("v "):
            parts = line.split()
            if len(parts) < 3:
                continue
            vertices.append([float(parts[1]), float(parts[2])])
        elif line.startswith("f "):
            parts = line.split()[1:]
            if len(parts) < 3:
                continue
            face = []
            for p in parts[:3]:
                token = p.split("/")[0]
                face.append(int(token) - 1)
            triangles.append(face)

    if not vertices or not triangles:
        raise ValueError(f"Invalid OBJ mesh, missing vertices/faces: {path}")

    return np.array(vertices, dtype=np.float64), np.array(triangles, dtype=np.int64)


class KeypointPicker:
    def __init__(
        self,
        points: np.ndarray,
        triangles: np.ndarray,
        source_obj: Path,
        output_path: Path,
        metadata_path: Optional[Path],
        show_indices: bool,
    ) -> None:
        self.points = points
        self.triangles = triangles
        self.source_obj = source_obj
        self.output_path = output_path
        self.metadata_path = metadata_path
        self.show_indices = show_indices
        self.selected: Dict[int, str] = {}
        self.dirty = False

        self.coordinate_frame = "unknown"
        if metadata_path is not None and metadata_path.exists():
            data = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.coordinate_frame = str(data.get("coordinate_frame", "unknown"))

        self.fig, self.ax = plt.subplots(figsize=(8, 8), dpi=140)
        self.fig.canvas.mpl_connect("button_press_event", self.on_click)
        self.fig.canvas.mpl_connect("key_press_event", self.on_key)
        self.redraw()

    def redraw(self) -> None:
        self.ax.clear()
        self.ax.triplot(self.points[:, 0], self.points[:, 1], self.triangles, linewidth=0.35)

        if self.show_indices:
            for i, (x, y) in enumerate(self.points):
                self.ax.text(x, y, str(i), fontsize=6, alpha=0.55)

        if self.selected:
            idxs = np.array(sorted(self.selected.keys()), dtype=np.int64)
            sel_pts = self.points[idxs]
            self.ax.scatter(sel_pts[:, 0], sel_pts[:, 1], c="#e15759", s=36, zorder=3)
            for idx in idxs.tolist():
                x, y = self.points[idx]
                self.ax.text(x, y, self.selected[idx], fontsize=8, color="#e15759")

        self.ax.set_aspect("equal", adjustable="box")
        self.ax.grid(alpha=0.2)
        self.ax.set_title(
            "Keypoint Picker | click=add/remove | i=toggle indices | l=list | r=rename | d=delete | s=save | q=quit"
        )
        self.fig.tight_layout()
        self.fig.canvas.draw_idle()

    def on_click(self, event) -> None:
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return

        idx = self._nearest_vertex_index(float(event.xdata), float(event.ydata))
        x, y = self.points[idx]

        if idx in self.selected:
            removed = self.selected.pop(idx)
            self.dirty = True
            print(f"Removed keypoint: {removed} (vertex={idx}, xy=({x:.6g}, {y:.6g}))")
            self.redraw()
            return

        name = self._prompt_keypoint_name(idx)
        if name is None:
            return

        existing_idx = self._find_index_by_name(name)
        if existing_idx is not None and existing_idx != idx:
            ans = input(
                f"Name '{name}' already used by vertex {existing_idx}. Overwrite with vertex {idx}? [y/N]: "
            ).strip().lower()
            if ans != "y":
                print("Skipped add")
                return
            self.selected.pop(existing_idx)

        self.selected[idx] = name
        self.dirty = True
        print(f"Added keypoint: {name} (vertex={idx}, xy=({x:.6g}, {y:.6g}))")
        self.redraw()

    def on_key(self, event) -> None:
        key = (event.key or "").lower()
        if key == "i":
            self.show_indices = not self.show_indices
            self.redraw()
            print(f"show_indices={self.show_indices}")
        elif key == "l":
            self._print_selected()
        elif key == "d":
            self._delete_by_name()
        elif key == "r":
            self._rename_keypoint()
        elif key == "s":
            self.save()
        elif key == "q":
            self._quit()

    def _nearest_vertex_index(self, x: float, y: float) -> int:
        dx = self.points[:, 0] - x
        dy = self.points[:, 1] - y
        return int(np.argmin(dx * dx + dy * dy))

    def _prompt_keypoint_name(self, idx: int) -> Optional[str]:
        default_name = f"kp_{idx}"
        raw = input(f"Name for vertex {idx} (blank -> {default_name}, /cancel to skip): ").strip()
        if raw == "/cancel":
            return None
        return raw or default_name

    def _find_index_by_name(self, name: str) -> Optional[int]:
        for idx, nm in self.selected.items():
            if nm == name:
                return idx
        return None

    def _print_selected(self) -> None:
        if not self.selected:
            print("No keypoints selected")
            return
        print("Selected keypoints:")
        for idx, name in sorted(self.selected.items(), key=lambda kv: kv[1]):
            x, y = self.points[idx]
            print(f"  - {name}: vertex={idx}, xy=({x:.6g}, {y:.6g})")

    def _delete_by_name(self) -> None:
        if not self.selected:
            print("No keypoints to delete")
            return
        name = input("Delete keypoint by name: ").strip()
        idx = self._find_index_by_name(name)
        if idx is None:
            print(f"Keypoint not found: {name}")
            return
        self.selected.pop(idx)
        self.dirty = True
        print(f"Deleted keypoint: {name}")
        self.redraw()

    def _rename_keypoint(self) -> None:
        if not self.selected:
            print("No keypoints to rename")
            return
        old = input("Rename from keypoint name: ").strip()
        idx = self._find_index_by_name(old)
        if idx is None:
            print(f"Keypoint not found: {old}")
            return
        new = input("Rename to: ").strip()
        if not new:
            print("New name cannot be blank")
            return
        collision = self._find_index_by_name(new)
        if collision is not None and collision != idx:
            print(f"Name already in use by vertex {collision}")
            return
        self.selected[idx] = new
        self.dirty = True
        print(f"Renamed {old} -> {new}")
        self.redraw()

    def _build_payload(self) -> Dict[str, object]:
        keypoints = []
        for idx, name in sorted(self.selected.items(), key=lambda kv: kv[1]):
            x, y = self.points[idx]
            keypoints.append(
                {
                    "name": name,
                    "vertex_index": int(idx),
                    "xy": [float(x), float(y)],
                }
            )

        return {
            "schema_version": "1.0",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "source_mesh_path": str(self.source_obj),
            "source_mesh_hash_sha256": hashlib.sha256(self.source_obj.read_bytes()).hexdigest(),
            "coordinate_frame": self.coordinate_frame,
            "postprocess_metadata_path": str(self.metadata_path) if self.metadata_path else None,
            "keypoints": keypoints,
        }

    def save(self) -> None:
        payload = self._build_payload()
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self.dirty = False
        print(f"Saved keypoints: {self.output_path}")

    def _quit(self) -> None:
        if self.dirty:
            ans = input("Unsaved changes. Save before quit? [y/N]: ").strip().lower()
            if ans == "y":
                self.save()
        plt.close(self.fig)


def main() -> None:
    args = parse_args()
    output = args.output or args.obj.with_suffix(".keypoints.json")
    points, triangles = load_obj_mesh(args.obj)

    picker = KeypointPicker(
        points=points,
        triangles=triangles,
        source_obj=args.obj,
        output_path=output,
        metadata_path=args.metadata,
        show_indices=args.show_indices,
    )
    print("Interactive controls: click=add/remove, i=toggle indices, l=list, r=rename, d=delete, s=save, q=quit")
    plt.show()


if __name__ == "__main__":
    main()