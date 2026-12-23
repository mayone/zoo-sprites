import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache

from camera import Picture, Shot, Spot, picture
from canvas import Frame, frozen
from characters import CAST, HOPPERS, NEW_STYLE
from looks import lowest_row
from palette import SHADOW, in_shade
from solid import Solid, ground_shadow, solid_of
from sprite import Character

# An animal with depth is drawn from above, so it needs more room than the
# flat one: its near end goes below the ground, and its far end above its flat
# place. In a cell, the axis of its turn is on the left edge of the column
# AXIS, and the ground on the top edge of the row GROUND. A program that shows
# the frames mirrors a cell around its middle, so the axis is there.
SIDE = 40
AXIS = SIDE // 2
GROUND = 33
# The directions of a walk, at equal steps in the picture: 0 comes toward the
# viewer, 4 goes to the right, and 8 goes away. A program that shows the frames
# mirrors them for the directions to the left.
DIRECTIONS = 9
# The sine and the cosine of the angle from which the camera looks down: 25
# degrees. All of these numbers are written out and the computer works none
# of them out, so that every computer draws the same pixels.
PITCH = (0.42261826174069944, 0.9063077870366499)
LEVEL = (0.0, 1.0)
AS_DRAWN = (0.0, 1.0)
# The sines and cosines of 0, 22.5, 45, 67.5 and 90 degrees
QUARTER_TURN = (
    (0.0, 1.0),
    (0.3826834323650898, 0.9238795325112867),
    (0.7071067811865476, 0.7071067811865476),
    (0.9238795325112867, 0.3826834323650898),
    (1.0, 0.0),
)
# The directions that the side drawing of a new animal shows: to the right,
# and one step to each side of it. Past them the side drawing gets narrow, so
# the front drawing shows the other directions.
FROM_THE_SIDE = (3, 4, 5)
# The most half depth of an animal, in pixels. The wings of a butterfly are thin
THIN = {"butterfly": 0.5}
STEP_LIFTS = (0, 1, 0, 1)
ARCH_LIFTS = {"seal": (0, 1, 0, 0)}


@dataclass(frozen=True)
class Turning:
    """An animal with depth: its walk in each direction, and its idle.

    walk[direction][number] is a frame. A new animal has DIRECTIONS walks and
    rests toward the viewer. A copied animal has one view: it has one walk, to
    the right, and it rests that way too.
    """

    walk: tuple[tuple[Frame, ...], ...]
    idle: tuple[Frame, ...]


def heading(direction: int) -> tuple[float, float]:
    """The sine and the cosine of the turn of a solid that walks in a direction of the picture: (0.0, 1.0) faces the viewer.

    The camera looks down, so it sees the ground squashed from top to bottom:
    a solid that walks along a diagonal of the picture has turned less than
    half of a quarter turn on the ground.
    """
    half = DIRECTIONS // 2
    sine, cosine = QUARTER_TURN[direction] if direction <= half else QUARTER_TURN[2 * half - direction]
    if direction > half:
        cosine = -cosine
    across = sine * PITCH[0]
    length = math.sqrt(across * across + cosine * cosine)
    return across / length, cosine / length


HEADINGS = tuple(heading(direction) for direction in range(DIRECTIONS))


def turn_of(direction: int, faces_viewer: bool) -> tuple[float, float]:
    """The turn that shows a drawing in a direction. A front drawing faces the viewer as it is drawn, and a side drawing the right."""
    sine, cosine = HEADINGS[direction]
    return (sine, cosine) if faces_viewer else (-cosine, sine)


def pivot(frames: Sequence[Frame]) -> int:
    """The column of the drawings that goes on the axis: its left edge is nearest the middle of all their pixels.

    A tail pulls the middle of the columns away from the body, and the middle
    of the pixels much less. So the body stays in place when the animal turns
    or stops, as the flat animal does, and a mirrored frame stands where the
    frame stands.
    """
    # Whole numbers in a loop, because the test of the arithmetic allows no sum()
    count = total = 0
    for frame in frames:
        for row in frame:
            for x, pixel in enumerate(row):
                if pixel is not None:
                    count += 1
                    total += x
    # The middle of the pixels is total / count + 0.5, and the left edge nearest it is total // count + 1
    return total // count + 1


@cache
def _solid(frame: Frame, faces_viewer: bool, thickest: float | None) -> Solid:
    return solid_of(frame, faces_viewer, thickest)


@cache
def _shadow(frames: tuple[Frame, ...], faces_viewer: bool, thickest: float | None) -> frozenset[Spot]:
    return ground_shadow([_solid(frame, faces_viewer, thickest) for frame in frames])


@cache
def _view(
    frame: Frame, faces_viewer: bool, thickest: float | None, at: int, shot: Shot, shadow: frozenset[Spot], lift: int
) -> Picture:
    return picture(_solid(frame, faces_viewer, thickest), at, shot, shadow, lift)


def front_lifts(name: str, character: Character) -> tuple[int, ...]:
    if character.flies:
        return (0,) * len(character.walk)
    if name in HOPPERS:
        return tuple(lowest_row(character.walk[0]) - lowest_row(frame) for frame in character.walk)
    return ARCH_LIFTS.get(name, STEP_LIFTS)


def pictures_of(name: str, character: Character) -> tuple[tuple[tuple[Picture, ...], ...], tuple[Picture, ...]]:
    """The pictures of an animal with depth, from the frames of the flat animal and no other drawing: its walks, and its idle.

    The frames of a walk, or of the idle, share the shadow of all of them on the
    ground. A flyer is up in the air, and has no shadow.
    """
    thickest = THIN.get(name)
    walk_pivot, idle_pivot = pivot(character.walk), pivot(character.idle)

    def shadow(frames: tuple[Frame, ...], faces_viewer: bool) -> frozenset[Spot]:
        return frozenset() if character.flies else _shadow(frames, faces_viewer, thickest)

    def view(
        frame: Frame, faces_viewer: bool, at: int, turn: tuple[float, float], under: frozenset[Spot], lift: int = 0
    ) -> Picture:
        return _view(frame, faces_viewer, thickest, at, Shot(turn, PITCH, SIDE, AXIS, GROUND), under, lift)

    try:
        if name not in NEW_STYLE:
            walk_shadow, idle_shadow = shadow(character.walk, False), shadow(character.idle, False)
            return (
                (tuple(view(frame, False, walk_pivot, AS_DRAWN, walk_shadow) for frame in character.walk),),
                tuple(view(frame, False, idle_pivot, AS_DRAWN, idle_shadow) for frame in character.idle),
            )
        side_shadow, idle_shadow = shadow(character.walk, False), shadow(character.idle, True)
        front_shadow = shadow((character.idle[0],), True)
        return (
            tuple(
                tuple(
                    view(frame, False, walk_pivot, turn_of(direction, False), side_shadow)
                    for frame in character.walk
                )
                if direction in FROM_THE_SIDE
                else tuple(
                    view(character.idle[0], True, idle_pivot, turn_of(direction, True), front_shadow, lift)
                    for lift in front_lifts(name, character)
                )
                for direction in range(DIRECTIONS)
            ),
            tuple(view(frame, True, idle_pivot, turn_of(0, True), idle_shadow) for frame in character.idle),
        )
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error


def turning_of(name: str, character: Character) -> Turning:
    """The frames of an animal with depth, from the frames of the flat animal and no other drawing."""
    walk, idle = pictures_of(name, character)
    return Turning(
        walk=tuple(tuple(image.frame for image in direction) for direction in walk),
        idle=tuple(image.frame for image in idle),
    )


def lit(image: Picture) -> Frame:
    """The frame of a picture in its light: its fills in shade in their shaded colors, and its shadow on the ground."""
    grid = [list(row) for row in image.frame]
    for x, y in image.shade:
        color = grid[y][x]
        if color is not None:
            grid[y][x] = in_shade(color)
    for x, y in image.shadow:
        grid[y][x] = SHADOW
    return frozen(grid)


def shaded_of(name: str, character: Character) -> Turning:
    """The frames of an animal with depth with its shade and its shadow, for a light page."""
    walk, idle = pictures_of(name, character)
    return Turning(
        walk=tuple(tuple(lit(image) for image in direction) for direction in walk),
        idle=tuple(lit(image) for image in idle),
    )


def strip(walk: Sequence[Sequence[Frame]]) -> tuple[Frame, ...]:
    """The frames of a walk, each with the directions side by side from left to right."""
    return tuple(
        tuple(
            tuple(pixel for direction in walk for pixel in direction[number][row])
            for row in range(len(walk[0][number]))
        )
        for number in range(len(walk[0]))
    )


TURNING_CAST: dict[str, Turning] = {name: turning_of(name, character) for name, character in CAST.items()}
SHADED_CAST: dict[str, Turning] = {name: shaded_of(name, character) for name, character in CAST.items()}
