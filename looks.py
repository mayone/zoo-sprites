from canvas import SIDE, Color, Frame
from palette import OUTLINE
from scene import DARK_PAGE, blend, contrast, readable_on_dark
from sprite import Character

FEET_ROW = 30
MAX_SHIFT = 1.5
MIN_DARK_CONTRAST = 1.5
MAX_COLORS = 15
WALK_FRAMES = 4
FLY_FRAMES = 2
IDLE_FRAMES = 8
AIRBORNE_FRAME = 2
OPACITY = 0.6
TEXT_CONTRAST = 3.0
MIDDLE = (SIDE - 1) / 2
CROSS_STROKES = ((0, 0), (2, 0), (1, 1), (0, 2), (2, 2))
CROSS_GAPS = ((1, 0), (0, 1), (2, 1), (1, 2))


def centroid_x(frame: Frame) -> float:
    columns = [x for row in frame for x, pixel in enumerate(row) if pixel is not None]
    return sum(columns) / len(columns)


def lowest_row(frame: Frame) -> int:
    return max(y for y, row in enumerate(frame) if any(pixel is not None for pixel in row))


def dark_contrast(color: Color) -> float:
    shown = blend(DARK_PAGE, readable_on_dark(color, OPACITY, TEXT_CONTRAST), OPACITY)
    return contrast(shown, DARK_PAGE)


def has_cross_mouth(frame: Frame) -> bool:
    return any(
        all(frame[y + down][x + right] == OUTLINE for right, down in CROSS_STROKES)
        and all(frame[y + down][x + right] != OUTLINE for right, down in CROSS_GAPS)
        for y in range(SIDE - 2)
        for x in range(SIDE - 2)
    )


def problems(character: Character, hops: bool = False) -> list[str]:
    walk, idle = character.walk, character.idle
    frames = [("walk", index, frame) for index, frame in enumerate(walk)]
    frames += [("idle", index, frame) for index, frame in enumerate(idle)]
    colors = {pixel for _, _, frame in frames for row in frame for pixel in row if pixel is not None}
    found = []
    if character.flies:
        if hops:
            found.append("a flyer does not hop")
        if len(walk) != FLY_FRAMES:
            found.append(f"walk has {len(walk)} frames, a flyer has {FLY_FRAMES}")
        elif walk[0] == walk[1]:
            found.append("the two walk frames of a flyer are the same")
    elif hops:
        if len(walk) != WALK_FRAMES or len(set(walk)) != WALK_FRAMES:
            found.append(
                f"a hop has {WALK_FRAMES} frames that all differ, "
                f"this walk has {len(set(walk))} different frames out of {len(walk)}"
            )
    elif len(walk) != WALK_FRAMES:
        found.append(f"walk has {len(walk)} frames, a walker has {WALK_FRAMES}")
    elif walk[0] != walk[2] or walk[1] == walk[3] or walk[0] in (walk[1], walk[3]):
        found.append("walk is not contact, step, contact, other step")
    if len(idle) != IDLE_FRAMES:
        found.append(f"idle has {len(idle)} frames, it has {IDLE_FRAMES}")
    if len(colors) > MAX_COLORS:
        found.append(f"{len(colors)} colors, the most is {MAX_COLORS}")
    if character.flies:
        found.extend(_off_the_middle(frames))
    else:
        found.extend(_off_the_ground(frames, hops, len(walk) == WALK_FRAMES))
    if walk and idle:
        shift = abs(centroid_x(walk[0]) - centroid_x(idle[0]))
        if shift > MAX_SHIFT:
            found.append(f"idle starts {shift:.2f} pixels aside of walk, the most is {MAX_SHIFT}")
    found.extend(
        f"color {color} has contrast {dark_contrast(color):.2f} on the dark page, the least is {MIN_DARK_CONTRAST}"
        for color in sorted(colors - {OUTLINE})
        if dark_contrast(color) < MIN_DARK_CONTRAST
    )
    found.extend(f"{kind} frame {index} has a cross mouth" for kind, index, frame in frames if has_cross_mouth(frame))
    return found


def _off_the_ground(frames: list[tuple[str, int, Frame]], hops: bool, whole_cycle: bool) -> list[str]:
    found = []
    for kind, index, frame in frames:
        row = lowest_row(frame)
        if hops and kind == "walk":
            if not whole_cycle:
                continue
            if index == AIRBORNE_FRAME:
                if row >= FEET_ROW:
                    found.append(f"walk frame {index} ends on row {row}: the third frame of a hop is in the air")
                continue
        if row != FEET_ROW:
            found.append(f"{kind} frame {index} ends on row {row}, a walker stands on row {FEET_ROW}")
    return found


def _off_the_middle(frames: list[tuple[str, int, Frame]]) -> list[str]:
    points = [
        (x, y)
        for _, _, frame in frames
        for y, row in enumerate(frame)
        for x, pixel in enumerate(row)
        if pixel is not None
    ]
    columns = [x for x, _ in points]
    rows = [y for _, y in points]
    off = max(
        abs((min(columns) + max(columns)) / 2 - MIDDLE),
        abs((min(rows) + max(rows)) / 2 - MIDDLE),
    )
    if off <= MAX_SHIFT:
        return []
    return [f"a flyer is {off:.1f} pixels off the middle of the canvas, the most is {MAX_SHIFT}"]
