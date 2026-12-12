import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from canvas import Color, Frame, Point, ring
from palette import OUTLINE

BODY, BARE, STRAY = "body", "bare", "stray"
NEIGHBORS = ((1, 0), (-1, 0), (0, 1), (0, -1))
# How far the shadow on the ground reaches past the solids of a drawing, in
# columns and in layers
SHADOW_MARGIN = 1


@dataclass(frozen=True)
class Column:
    """One pixel of a drawing, with its depth.

    The pixel is `layers` voxels deep on each side of its middle voxel. The
    middle voxel and the half toward the viewer have the color `near`, and the
    other half has the color `far`. A BARE pixel has no line next to it in the
    drawing, and a STRAY pixel is a line that touches no fill.
    """

    kind: str
    layers: int
    near: Color
    far: Color


Solid = dict[Point, Column]


def solid_of(frame: Frame, faces_viewer: bool, thickest: float | None = None) -> Solid:
    """Give a flat frame a depth, without a new drawing.

    The line around the drawing is not in the solid: a picture of the solid
    gets a new line. The rest is as deep as the balls that fit in its flat
    shape, so a round head becomes a ball and a leg a thin rod. `thickest`
    limits the half depth. A drawing that faces the viewer shows the color of
    its nearest edge on its far half, so the back of a head has no face.
    """
    opaque = {(x, y) for y, row in enumerate(frame) for x, pixel in enumerate(row) if pixel is not None}
    open_pixels = {
        (x, y) for x, y in opaque if any((x + right, y + down) not in opaque for right, down in NEIGHBORS)
    }
    edge = {(x, y) for x, y in open_pixels if frame[y][x] == OUTLINE}
    body = opaque - edge
    half_depths = _half_depths(body)
    far_colors = _far_colors(frame, body) if faces_viewer else {}
    solid = {}
    for x, y in sorted(body):
        half = half_depths[(x, y)] if thickest is None else min(half_depths[(x, y)], thickest)
        kind = BARE if (x, y) in open_pixels else BODY
        solid[(x, y)] = Column(kind, math.floor(half), frame[y][x], far_colors.get((x, y), frame[y][x]))
    for point in sorted(edge - ring(body)):
        solid[point] = Column(STRAY, 0, OUTLINE, OUTLINE)
    return solid


def _half_depths(body: Collection[Point]) -> dict[Point, float]:
    """The half depth of each pixel: the solid is every ball that fits in the body, with its middle on the drawing."""
    outside = ring(body)
    depths = dict.fromkeys(body, 0.0)
    for x, y in body:
        reach = math.sqrt(min((x - other_x) ** 2 + (y - other_y) ** 2 for other_x, other_y in outside)) - 0.5
        span = math.floor(reach)
        for down in range(-span, span + 1):
            for right in range(-span, span + 1):
                left_over = reach * reach - right * right - down * down
                if left_over >= 0:
                    point = (x + right, y + down)
                    depths[point] = max(depths[point], math.sqrt(left_over))
    return depths


def _far_colors(frame: Frame, body: Collection[Point]) -> dict[Point, Color]:
    """The color of the nearest fill at the edge of the body, for each pixel. Of two that are as near, the first one."""
    rim = sorted(
        (x, y)
        for x, y in body
        if frame[y][x] != OUTLINE and any((x + right, y + down) not in body for right, down in NEIGHBORS)
    )
    colors = {}
    for x, y in body:
        if rim:
            near_x, near_y = min(rim, key=lambda point: (point[0] - x) ** 2 + (point[1] - y) ** 2)
            colors[(x, y)] = frame[near_y][near_x]
    return colors


def ground_shadow(solids: Sequence[Solid]) -> frozenset[tuple[int, int]]:
    """Where the shadow of a drawing lies on the ground: an ellipse of spots, each a column of the drawing and a layer.

    The light comes from above, so the shadow lies under the drawing: the
    ellipse goes around the columns and the layers of all of its solids, and
    SHADOW_MARGIN past them. The frames of a walk share one shadow, so that it
    stays still while the animal walks.
    """
    columns = [x for solid in solids for x, _ in solid]
    deepest = max(column.layers for solid in solids for column in solid.values())
    middle = (min(columns) + max(columns) + 1) / 2
    across = (max(columns) + 1 - min(columns)) / 2 + SHADOW_MARGIN
    deep = deepest + 0.5 + SHADOW_MARGIN
    return frozenset(
        (x, z)
        for x in range(math.floor(middle - across), math.ceil(middle + across))
        for z in range(math.floor(-deep), math.ceil(deep) + 1)
        if ((x + 0.5 - middle) / across) ** 2 + (z / deep) ** 2 <= 1
    )
