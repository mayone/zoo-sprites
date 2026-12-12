import math
from collections.abc import Iterable
from dataclasses import dataclass

from canvas import Color, Frame, Point, frozen
from palette import OUTLINE
from solid import BODY, STRAY, Solid

# A line goes on the farther of two pixels that are next to each other, when
# the other one is this much nearer
LINE_GAP = 3.5
# The ground of a flat frame: the bottom edge of the row of the feet
FLOOR = 31
NEIGHBORS = ((1, 0), (-1, 0), (0, 1), (0, -1))

# A voxel that a ray can meet: the pixel of the drawing, its layer, its color and the kind of its pixel
Voxel = tuple[Point, int, Color, str]


@dataclass(frozen=True)
class Shot:
    """From where a picture shows a solid, and where the solid stands in it.

    turn is the sine and the cosine of the turn of the drawing around its
    axis: (0.0, 1.0) shows the drawing as it is drawn, and a sine above zero
    turns its right end away from the viewer. pitch is the sine and the cosine
    of the angle from which the camera looks down: (0.0, 1.0) is eye level.
    They are numbers and not angles, so that a picture is the same on every
    computer. The picture is side by side pixels. The axis is on the left edge
    of the column axis, and the ground on the top edge of the row ground.
    """

    turn: tuple[float, float]
    pitch: tuple[float, float]
    side: int
    axis: int
    ground: int


def picture(solid: Solid, pivot: int, shot: Shot) -> Frame:
    """Draw a solid as the flat sprite is drawn: flat colors, and a line around it.

    The left edge of the column `pivot` of the drawing is on the axis. Each
    pixel looks along a ray through its middle and shows the voxel that the
    ray enters first. A line goes around the solid, but not next to a bare
    pixel, and on the farther of two parts where the nearer one covers it.
    """
    seen = _first_voxels(solid, pivot, shot)
    lines = set()
    for (x, y), (depth, _, kind) in seen.items():
        for right, down in NEIGHBORS:
            beside = (x + right, y + down)
            other = seen.get(beside)
            if other is None:
                if kind == BODY:
                    lines.add(beside)
            elif kind != STRAY and other[2] != STRAY and other[0] > depth + LINE_GAP:
                lines.add((x, y))
    colors = {point: color for point, (_, color, _) in seen.items()}
    colors.update(dict.fromkeys(lines, OUTLINE))
    grid: list[list[Color | None]] = [[None] * shot.side for _ in range(shot.side)]
    for (x, y), color in sorted(colors.items()):
        if not (0 <= x < shot.side and 0 <= y < shot.side):
            raise ValueError(f"pixel {(x, y)} is outside the {shot.side}x{shot.side} canvas")
        grid[y][x] = color
    return frozen(grid)


def _first_voxels(solid: Solid, pivot: int, shot: Shot) -> dict[Point, tuple[float, Color, str]]:
    """For each pixel that shows the solid: how near its voxel is, the color of the voxel, and the kind of its pixel.

    A point of the solid is x to the right of the axis, u above the ground and
    z toward the viewer of the drawing. A ray is a line of such points, and
    the three slopes say how far it goes along each for one step toward the
    viewer of the picture.
    """
    sine, cosine = shot.turn
    down_sine, down_cosine = shot.pitch
    slope_x, slope_u, slope_z = -down_cosine * sine, down_sine, down_cosine * cosine
    half_across = 0.5 * (abs(cosine) + abs(sine))
    half_up = 0.5 * (down_cosine + abs(sine) * down_sine + abs(cosine) * down_sine)
    seen: dict[Point, tuple[float, Color, str]] = {}
    for (x, row), z, color, kind in _surface(solid):
        low_x, low_u, low_z = x - pivot, FLOOR - row - 1, z - 0.5
        middle_x, middle_u = low_x + 0.5, low_u + 0.5
        # The middle of the voxel in the picture, and the pixels that it can reach from there
        across = middle_x * cosine + z * sine
        up = middle_u * down_cosine + middle_x * sine * down_sine - z * cosine * down_sine
        columns = range(
            math.ceil(across - half_across + shot.axis - 0.5), math.floor(across + half_across + shot.axis - 0.5) + 1
        )
        rows = range(
            math.ceil(shot.ground - 0.5 - up - half_up), math.floor(shot.ground - 0.5 - up + half_up) + 1
        )
        for px in columns:
            sx = px + 0.5 - shot.axis
            for py in rows:
                v = shot.ground - py - 0.5
                enter = _entry((
                    (sx * cosine + v * down_sine * sine, slope_x, low_x),
                    (v * down_cosine, slope_u, low_u),
                    (sx * sine - v * down_sine * cosine, slope_z, low_z),
                ))
                # The voxels come in a fixed order, and of two that are as near the first one stays
                if enter is not None and ((px, py) not in seen or enter > seen[(px, py)][0]):
                    seen[(px, py)] = (enter, color, kind)
    return seen


def _surface(solid: Solid) -> list[Voxel]:
    """The voxels that a ray can enter first, by row, then column, then layer.

    A voxel with a voxel on each of its six sides is never the first one.
    """
    voxels = []
    for (x, row), column in sorted(solid.items(), key=lambda item: (item[0][1], item[0][0])):
        around = [solid.get((x + right, row + down)) for right, down in NEIGHBORS]
        lowest = min(-1 if other is None else other.layers for other in around)
        for z in range(-column.layers, column.layers + 1):
            if abs(z) == column.layers or abs(z) > lowest:
                voxels.append(((x, row), z, column.far if z < 0 else column.near, column.kind))
    return voxels


def _entry(sides: Iterable[tuple[float, float, float]]) -> float | None:
    """How near the viewer a ray enters a voxel, or None when it misses the voxel.

    A side is where the ray is along one direction at step 0, how far it goes
    there for each step, and where the voxel starts there. The voxel is 1 long.
    A ray that does not move along a direction, and runs along the border
    between two voxels there, is in the voxel that starts at the border.
    """
    enter, leave = math.inf, -math.inf
    for start, slope, low in sides:
        if slope == 0:
            if not low <= start < low + 1:
                return None
            continue
        first, second = (low - start) / slope, (low + 1 - start) / slope
        if first > second:
            first, second = second, first
        enter, leave = min(enter, second), max(leave, first)
    return enter if leave < enter else None
