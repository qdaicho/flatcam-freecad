"""Optional location suggestions for the original FlatCAM 2-Sided Tool."""
from shapely.geometry import Point, box


def suggest_alignment_seed(blank_bounds, board_bounds, axis, diameter,
                           margin=2.0, keepouts=()):
    """Suggest one seed and a Point reference for FlatCAM's alignment holes.

    Bounds use (xmin, ymin, xmax, ymax) in project units. Pass clamp envelopes
    as keepout bounds. Margin is measured from the drill edge to obstacles.
    Return None when there is insufficient space on the outer scrap rails.
    """
    if axis not in ("X", "Y") or diameter <= 0 or margin < 0:
        raise ValueError("Specify an X/Y axis, positive diameter and nonnegative margin")
    xmin, ymin, xmax, ymax = blank_bounds
    bxmin, bymin, bxmax, bymax = board_bounds
    center = ((bxmin + bxmax) / 2, (bymin + bymax) / 2)
    inset = diameter / 2 + margin
    blank = box(*blank_bounds).buffer(-inset, join_style=2)
    if blank.is_empty:
        return None

    obstacles = [box(*board_bounds), *(box(*bounds) for bounds in keepouts)]
    if axis == "Y":
        low = center[0] - min(center[0] - xmin, xmax - center[0]) + inset
        rails = (ymax - inset, ymin + inset)
        candidates = (((low, y), (2 * center[0] - low, y)) for y in rails)
    else:
        low = center[1] - min(center[1] - ymin, ymax - center[1]) + inset
        rails = (xmax - inset, xmin + inset)
        candidates = (((x, low), (x, 2 * center[1] - low)) for x in rails)

    for seed, other in candidates:
        if Point(seed).distance(Point(other)) < diameter + 2 * margin:
            continue
        if all(blank.covers(Point(p)) and all(ob.distance(Point(p)) >= inset for ob in obstacles)
               for p in (seed, other)):
            return seed, center
    return None
