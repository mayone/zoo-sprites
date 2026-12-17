import math
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from functools import cache

from canvas import Color, Frame, Point, frozen
from palette import OUTLINE
from solid import BODY, STRAY, Solid

# A line goes on the farther of two pixels that are next to each other, when
# the other one is this much nearer
LINE_GAP = 3.5
# The ground of a flat frame: the bottom edge of the row of the feet
FLOOR = 31
NEIGHBORS = ((1, 0), (-1, 0), (0, 1), (0, -1))
# The light comes from halfway between up in the picture and the camera, so
# from neither side. A fill is in shade where its surface faces the light less
# than SHADE_BELOW, by the cosine of the angle between the two. The empty
# voxels up to REACH away from a voxel say which way its surface faces
SHADE_BELOW = 0.12
REACH = 3
# The sine and the cosine of 45 degrees
DIAGONAL = 0.7071067811865476

# A voxel that a ray can meet: the pixel of the drawing, its layer, its color and the kind of its pixel
Voxel = tuple[Point, int, Color, str]
# A place on the ground under a drawing: a column of the drawing and a layer
Spot = tuple[int, int]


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


@dataclass(frozen=True)
class Picture:
    """A picture of a solid in the light.

    frame is the picture as the flat sprite is drawn. shade holds the fill
    pixels of the frame where the solid faces away from the light, and shadow
    the empty pixels of the frame that show the shadow on the ground.
    """

    frame: Frame
    shade: frozenset[Point]
    shadow: frozenset[Point]


def picture(
    solid: Solid, pivot: int, shot: Shot, shadow: Collection[Spot] = frozenset(), lift: int = 0
) -> Picture:
    """Draw a solid as the flat sprite is drawn: flat colors, and a line around it. Find its shade and its shadow too.

    The left edge of the column `pivot` of the drawing is on the axis. Each
    pixel looks along a ray through its middle and shows the voxel that the
    ray enters first. A line goes around the solid, but not next to a bare
    pixel, and on the farther of two parts where the nearer one covers it.
    A fill pixel is in shade where its voxel faces away from the light, unless
    no pixel next to it is. `shadow` holds the spots of the ground in shadow,
    and an empty pixel shows the shadow where its ray meets one of them.
    """
    seen = {(x, y - lift): first for (x, y), first in _first_voxels(solid, pivot, shot).items()}
    lines = set()
    for (x, y), (depth, _, kind, _) in seen.items():
        for right, down in NEIGHBORS:
            beside = (x + right, y + down)
            other = seen.get(beside)
            if other is None:
                if kind == BODY:
                    lines.add(beside)
            elif kind != STRAY and other[2] != STRAY and other[0] > depth + LINE_GAP:
                lines.add((x, y))
    colors = {point: color for point, (_, color, _, _) in seen.items()}
    colors.update(dict.fromkeys(lines, OUTLINE))
    grid: list[list[Color | None]] = [[None] * shot.side for _ in range(shot.side)]
    for (x, y), color in sorted(colors.items()):
        if not (0 <= x < shot.side and 0 <= y < shot.side):
            raise ValueError(f"pixel {(x, y)} is outside the {shot.side}x{shot.side} canvas")
        grid[y][x] = color
    light = _light(shot)
    facing: dict[tuple[Point, int], float] = {}
    dim = set()
    for point, (_, color, _, voxel) in seen.items():
        # A line and a mark in the color of the line stay as they are drawn
        if color == OUTLINE or point in lines:
            continue
        if voxel not in facing:
            facing[voxel] = _facing_the_light(solid, voxel, light)
        if facing[voxel] < SHADE_BELOW:
            dim.add(point)
    shade = frozenset(
        (x, y) for x, y in dim if any((x + right, y + down) in dim for right, down in NEIGHBORS)
    )
    on_shadow = frozenset(
        (x, y)
        for y in range(shot.side)
        for x in range(shot.side)
        if shadow and grid[y][x] is None and _ground_under(x, y, pivot, shot) in shadow
    )
    return Picture(frozen(grid), shade, on_shadow)


def _light(shot: Shot) -> tuple[float, float, float]:
    """The way to the light, in the solid: x to the right, the row down, and z toward the viewer of the drawing.

    It is halfway between up in the picture and toward the camera, and both of
    them are one long, so the light is one long too.
    """
    sine, cosine = shot.turn
    down_sine, down_cosine = shot.pitch
    return (
        (sine * down_sine - down_cosine * sine) * DIAGONAL,
        -(down_cosine + down_sine) * DIAGONAL,
        (down_cosine * cosine - cosine * down_sine) * DIAGONAL,
    )


def _facing_the_light(solid: Solid, voxel: tuple[Point, int], light: tuple[float, float, float]) -> float:
    """How much the surface at a voxel faces the light: the cosine of the angle between the two.

    The surface faces the empty voxels around the voxel, up to REACH away
    along each axis: the way it faces is the sum of the steps to each of them.
    A voxel with as many of them on each side faces no way, and gets 0.
    """
    (x, row), z = voxel
    across = down = toward = 0
    for step_down in range(-REACH, REACH + 1):
        for step_across in range(-REACH, REACH + 1):
            column = solid.get((x + step_across, row + step_down))
            count, steps = _empty(z, -1 if column is None else column.layers)
            across += step_across * count
            down += step_down * count
            toward += steps
    length = math.sqrt(across * across + down * down + toward * toward)
    if length == 0:
        return 0.0
    return (across * light[0] + down * light[1] + toward * light[2]) / length


@cache
def _empty(z: int, layers: int) -> tuple[int, int]:
    """In a column that is `layers` deep on each side of its middle: how many of the layers up to REACH from z are empty, and the sum of the steps to them."""
    count = steps = 0
    for step in range(-REACH, REACH + 1):
        if abs(z + step) > layers:
            count += 1
            steps += step
    return count, steps


def _ground_under(x: int, y: int, pivot: int, shot: Shot) -> Spot | None:
    """Where the ray of a pixel meets the ground: a column of the drawing and a layer. None from eye level, where the rays run along the ground.

    The ray rises down_sine with each step toward the viewer, as in
    _first_voxels, so it meets the ground `steps` steps toward the viewer.
    """
    sine, cosine = shot.turn
    down_sine, down_cosine = shot.pitch
    if down_sine == 0:
        return None
    across = x + 0.5 - shot.axis
    up = shot.ground - y - 0.5
    steps = -up * down_cosine / down_sine
    along = across * cosine + up * down_sine * sine - steps * down_cosine * sine
    toward = across * sine - up * down_sine * cosine + steps * down_cosine * cosine
    return math.floor(along) + pivot, math.floor(toward + 0.5)


def _first_voxels(solid: Solid, pivot: int, shot: Shot) -> dict[Point, tuple[float, Color, str, tuple[Point, int]]]:
    """For each pixel that shows the solid: how near its voxel is, the color of the voxel, the kind of its pixel, and the voxel: its pixel of the drawing and its layer.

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
    seen: dict[Point, tuple[float, Color, str, tuple[Point, int]]] = {}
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
                    seen[(px, py)] = (enter, color, kind, ((x, row), z))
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
