import csv
import json
import math
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

Point2D = Tuple[float, float]


def load_contour(
    path: Path, enforce_ccw: bool = True, target_edge_length: Optional[float] = None
) -> List[Point2D]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        points = _load_from_json(path)
    elif suffix == ".csv":
        points = _load_from_csv(path)
    elif suffix == ".dxf":
        points = _load_from_dxf_entities(path, target_edge_length=target_edge_length)
    else:
        raise ValueError(f"Unsupported contour format: {suffix}. Use .json, .csv or .dxf")

    cleaned = _clean_points(points)
    _validate_polygon(cleaned)

    if enforce_ccw and _signed_area(cleaned) < 0:
        cleaned.reverse()

    return cleaned


def _load_from_json(path: Path) -> List[Point2D]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "points" in data:
        raw_points = data["points"]
    elif isinstance(data, list):
        raw_points = data
    else:
        raise ValueError("JSON contour must be a list or an object with key 'points'")

    points: List[Point2D] = []
    for item in raw_points:
        if not isinstance(item, Sequence) or len(item) < 2:
            raise ValueError(f"Invalid point entry: {item}")
        points.append((float(item[0]), float(item[1])))
    return points


def _load_from_csv(path: Path) -> List[Point2D]:
    points: List[Point2D] = []
    with path.open("r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row:
                continue
            if len(row) < 2:
                raise ValueError(f"CSV row must contain at least 2 columns, got: {row}")
            try:
                x = float(row[0])
                y = float(row[1])
            except ValueError as exc:
                if row[0].strip().lower() in {"x", "x_coord"}:
                    continue
                raise ValueError(f"Invalid CSV numeric row: {row}") from exc
            points.append((x, y))
    return points


def _load_from_dxf_entities(
    path: Path, eps: float = 1e-6, target_edge_length: Optional[float] = None
) -> List[Point2D]:
    # Supports mixed LINE+ARC contours from CAD exports (e.g., SolidWorks DXF).
    raw = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    tokens: List[Tuple[str, str]] = []
    i = 0
    while i + 1 < len(raw):
        tokens.append((raw[i].strip(), raw[i + 1].strip()))
        i += 2

    pieces: List[List[Point2D]] = []
    idx = 0
    while idx < len(tokens):
        code, value = tokens[idx]
        if code == "0" and value in {"LINE", "ARC"}:
            idx += 1
            data = {}
            while idx < len(tokens):
                c, v = tokens[idx]
                if c == "0":
                    break
                data[c] = v
                idx += 1

            if value == "LINE":
                if all(k in data for k in ("10", "20", "11", "21")):
                    p0 = (float(data["10"]), float(data["20"]))
                    p1 = (float(data["11"]), float(data["21"]))
                    pieces.append([p0, p1])
            else:
                required = ("10", "20", "40", "50", "51")
                if all(k in data for k in required):
                    cx = float(data["10"])
                    cy = float(data["20"])
                    r = float(data["40"])
                    a0 = float(data["50"])
                    a1 = float(data["51"])
                    pieces.append(
                        _arc_to_polyline(
                            cx,
                            cy,
                            r,
                            a0,
                            a1,
                            target_edge_length=target_edge_length,
                        )
                    )
            continue
        idx += 1

    if not pieces:
        raise ValueError("No supported DXF entities found; expected LINE and/or ARC")

    return _chain_piece_polylines_to_polygon(pieces, eps=eps)


def _arc_to_polyline(
    cx: float,
    cy: float,
    r: float,
    start_deg: float,
    end_deg: float,
    target_edge_length: Optional[float] = None,
    max_step_deg: float = 8.0,
) -> List[Point2D]:
    a0 = math.radians(start_deg)
    a1 = math.radians(end_deg)
    if a1 < a0:
        a1 += 2.0 * math.pi

    delta = a1 - a0

    if target_edge_length is not None and target_edge_length > 0:
        chord = max(1e-6, min(target_edge_length, 1.999999 * r))
        step_angle = 2.0 * math.asin(chord / (2.0 * r))
        step_angle = max(step_angle, math.radians(1.0))
    else:
        step_angle = math.radians(max_step_deg)

    steps = max(2, int(math.ceil(delta / step_angle)) + 1)

    points: List[Point2D] = []
    for i in range(steps):
        t = a0 + delta * i / (steps - 1)
        points.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return points


def _chain_piece_polylines_to_polygon(
    pieces: Sequence[List[Point2D]], eps: float = 1e-6
) -> List[Point2D]:
    remaining = [list(piece) for piece in pieces]
    polygon: List[Point2D] = list(remaining[0])
    remaining.pop(0)

    while remaining:
        last = polygon[-1]
        found_idx = -1
        reverse = False
        for i, piece in enumerate(remaining):
            if _dist2(last, piece[0]) <= eps * eps:
                found_idx = i
                reverse = False
                break
            if _dist2(last, piece[-1]) <= eps * eps:
                found_idx = i
                reverse = True
                break

        if found_idx < 0:
            nearest = min(remaining, key=lambda p: min(_dist2(last, p[0]), _dist2(last, p[-1])))
            nearest_dist = math.sqrt(min(_dist2(last, nearest[0]), _dist2(last, nearest[-1])))
            raise ValueError(
                f"DXF entities do not form a continuous contour near point {last}; closest gap={nearest_dist:.6g}"
            )

        piece = remaining.pop(found_idx)
        if reverse:
            piece = list(reversed(piece))
        polygon.extend(piece[1:])

        if len(polygon) > 3 and _dist2(polygon[-1], polygon[0]) <= eps * eps:
            if remaining:
                raise ValueError(
                    "DXF contains extra disconnected segments; keep one closed outline"
                )
            break

    if _dist2(polygon[0], polygon[-1]) > eps * eps:
        raise ValueError("DXF contour is not closed after chaining LINE/ARC entities")

    return polygon


def _clean_points(points: Iterable[Point2D], eps: float = 1e-12) -> List[Point2D]:
    pts = list(points)
    if len(pts) < 3:
        raise ValueError("At least 3 points are required to build a polygon")

    cleaned: List[Point2D] = []
    for p in pts:
        if not cleaned or _dist2(cleaned[-1], p) > eps:
            cleaned.append(p)

    if len(cleaned) >= 2 and _dist2(cleaned[0], cleaned[-1]) <= eps:
        cleaned.pop()

    if len(cleaned) < 3:
        raise ValueError("Not enough distinct points after cleaning")

    return cleaned


def _validate_polygon(points: Sequence[Point2D]) -> None:
    if abs(_signed_area(points)) < 1e-14:
        raise ValueError("Polygon area is near zero; contour is degenerate")

    n = len(points)
    for i in range(n):
        a1 = points[i]
        a2 = points[(i + 1) % n]
        for j in range(i + 1, n):
            if j in {i, (i + 1) % n, (i - 1) % n}:
                continue
            b1 = points[j]
            b2 = points[(j + 1) % n]
            if i == 0 and (j + 1) % n == 0:
                continue
            if _segments_intersect(a1, a2, b1, b2):
                raise ValueError("Contour has self-intersections; please provide a simple polygon")


def _signed_area(points: Sequence[Point2D]) -> float:
    total = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return 0.5 * total


def _segments_intersect(p1: Point2D, p2: Point2D, q1: Point2D, q2: Point2D) -> bool:
    o1 = _orientation(p1, p2, q1)
    o2 = _orientation(p1, p2, q2)
    o3 = _orientation(q1, q2, p1)
    o4 = _orientation(q1, q2, p2)

    if o1 != o2 and o3 != o4:
        return True

    return (
        (o1 == 0 and _on_segment(p1, q1, p2))
        or (o2 == 0 and _on_segment(p1, q2, p2))
        or (o3 == 0 and _on_segment(q1, p1, q2))
        or (o4 == 0 and _on_segment(q1, p2, q2))
    )


def _orientation(a: Point2D, b: Point2D, c: Point2D, eps: float = 1e-12) -> int:
    val = (b[1] - a[1]) * (c[0] - b[0]) - (b[0] - a[0]) * (c[1] - b[1])
    if abs(val) <= eps:
        return 0
    return 1 if val > 0 else 2


def _on_segment(a: Point2D, b: Point2D, c: Point2D, eps: float = 1e-12) -> bool:
    return (
        min(a[0], c[0]) - eps <= b[0] <= max(a[0], c[0]) + eps
        and min(a[1], c[1]) - eps <= b[1] <= max(a[1], c[1]) + eps
    )


def _dist2(a: Point2D, b: Point2D) -> float:
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return dx * dx + dy * dy
