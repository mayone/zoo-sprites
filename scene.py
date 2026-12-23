import json
import math
import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Protocol

from canvas import Color, Frame, Point
from palette import SHADE, SHADE_OPACITY, SHADOW, in_shade

VIEW = (1600, 1000)
LEGS = 6
FRAMES_PER_SECOND = 8
FLY_SPEED_FACTOR = 1.5
HOVER_PIXELS = 2
HOVER_SECONDS = 2 * math.pi / 2.4
SHORTEST_SEGMENT_FACTOR = 0.75
SEGMENT_FACTOR_SPREAD = 0.5
LONGEST_WALK_SHARE = 0.9
LIGHT_PAGE = (246, 241, 231)
DARK_PAGE = (16, 18, 22)
DARK_TEXT = (230, 237, 243)
BORDERS = (
    (0.19509032201612825, 0.9807852804032304),
    (0.5555702330196022, 0.8314696123025452),
    (0.8314696123025452, 0.5555702330196022),
    (0.9807852804032304, 0.19509032201612825),
    (0.9807852804032304, -0.19509032201612825),
    (0.8314696123025452, -0.5555702330196022),
    (0.5555702330196022, -0.8314696123025452),
    (0.19509032201612825, -0.9807852804032304),
)

Indexed = tuple[int, ...]
# A frame as a scene stores it: the number of the color of each pixel, 0 for
# none, and the pixels in shade
Stored = tuple[Indexed, frozenset[Point]]


class Sprite(Protocol):
    @property
    def walk(self) -> tuple[Frame, ...]: ...

    @property
    def idle(self) -> tuple[Frame, ...]: ...


class Turns(Protocol):
    @property
    def walk(self) -> tuple[tuple[Frame, ...], ...]: ...

    @property
    def idle(self) -> tuple[Frame, ...]: ...


@dataclass(frozen=True)
class Settings:
    scale: float
    opacity: float
    speed: float
    segment: float
    contrast: float


@dataclass(frozen=True)
class Group:
    name: str
    walk: tuple[str, ...]
    fly: tuple[str, ...]


@dataclass(frozen=True)
class Shape:
    name: str
    side: int
    frames: tuple[Stored, ...]
    walk: tuple[int, ...]
    idle: tuple[int, ...]
    turns: tuple[tuple[int, ...], ...] = ()
    solid: bool = False
    # The shadow on the ground under each walk, in the order of turns or for
    # the one walk, and under the idle
    walk_shadows: tuple[frozenset[Point], ...] = ()
    idle_shadow: frozenset[Point] = frozenset()


def indexed(frame: Frame, palette: Sequence[Color]) -> Indexed:
    numbers = {color: number for number, color in enumerate(palette, 1)}
    return tuple(0 if pixel is None else numbers[pixel] for row in frame for pixel in row)


def shape_of(
    name: str,
    side: int,
    walk: Sequence[Stored],
    idle: Sequence[Stored],
    solid: bool = False,
    shadows: tuple[frozenset[Point], frozenset[Point]] = (frozenset(), frozenset()),
) -> Shape:
    frames = tuple(dict.fromkeys(tuple(walk) + tuple(idle)))
    return Shape(
        name=name,
        side=side,
        frames=frames,
        walk=tuple(frames.index(frame) for frame in walk),
        idle=tuple(frames.index(frame) for frame in idle),
        solid=solid,
        walk_shadows=shadows[:1],
        idle_shadow=shadows[1],
    )


def turning_shape_of(
    name: str,
    side: int,
    walks: Sequence[Sequence[Stored]],
    idle: Sequence[Stored],
    walk_shadows: tuple[frozenset[Point], ...] = (),
    idle_shadow: frozenset[Point] = frozenset(),
) -> Shape:
    frames = tuple(dict.fromkeys([frame for walk in walks for frame in walk] + list(idle)))
    turns = tuple(tuple(frames.index(frame) for frame in walk) for walk in walks)
    return Shape(
        name=name,
        side=side,
        frames=frames,
        walk=turns[0],
        idle=tuple(frames.index(frame) for frame in idle),
        turns=turns,
        solid=True,
        walk_shadows=walk_shadows or (frozenset(),) * len(walks),
        idle_shadow=idle_shadow,
    )


def sizes(walks: Sequence[Sequence[Frame]], idle: Sequence[Frame]) -> tuple:
    return (
        tuple(tuple((len(frame), len(frame[0])) for frame in walk) for walk in walks),
        tuple((len(frame), len(frame[0])) for frame in idle),
    )


def light_of(name: str, frame: Frame, lit: Frame) -> tuple[frozenset[Point], frozenset[Point]]:
    """The pixels of a frame in shade, and the pixels of its shadow, from the frame and the frame in its light.

    The frame in its light has the color of each pixel of the frame, or that
    color in shade, and the color of the shadow where the frame is empty.
    """
    shade, shadow = set(), set()
    for y, (row, lit_row) in enumerate(zip(frame, lit)):
        for x, (color, shown) in enumerate(zip(row, lit_row)):
            if shown == color:
                continue
            if color is not None and shown == in_shade(color):
                shade.add((x, y))
            elif color is None and shown == SHADOW:
                shadow.add((x, y))
            else:
                raise ValueError(
                    f"{name}: pixel {(x, y)} with shadows is not its color, its color in shade or the shadow"
                )
    return frozenset(shade), frozenset(shadow)


def shared_shadow(name: str, side: int, frames: Sequence[tuple[Stored, frozenset[Point]]]) -> frozenset[Point]:
    """The shadow that a scene draws once under the frames of a walk or of the idle: the pixels of the shadow of each.

    Each frame covers the pixels of that shadow that its own shadow does not
    have, so that it shows its own shadow and no other.
    """
    shadow = frozenset().union(*(each for _, each in frames))
    for (colors, _), each in frames:
        if any(not colors[y * side + x] for x, y in shadow - each):
            raise ValueError(f"{name}: its shadow is not the same under all the frames of a walk or of the idle")
    return shadow


def rectangles(frame: Indexed, side: int, index: int) -> list[tuple[int, int, int, int]]:
    open_runs: dict[tuple[int, int], int] = {}
    done = []
    for y in range(side + 1):
        runs = set()
        x = 0
        while y < side and x < side:
            if frame[y * side + x] != index:
                x += 1
                continue
            start = x
            while x < side and frame[y * side + x] == index:
                x += 1
            runs.add((start, x - start))
        for run in [run for run in open_runs if run not in runs]:
            top = open_runs.pop(run)
            done.append((run[0], top, run[1], y - top))
        for run in runs:
            open_runs.setdefault(run, y)
    return sorted(done, key=lambda box: (box[1], box[0]))


def outline(pixels: Iterable[Point]) -> str:
    """The path of a set of pixels: loops around its parts and its holes, with the pixels on the right.

    Each edge has the pixels on its right, so the nonzero fill rule paints the pixels and no hole, however
    the loops join where two pixels touch at one corner. A loop starts at its top left corner, which is a
    corner of the loop, and z draws its last edge.
    """
    inside = set(pixels)
    ends: dict[Point, list[Point]] = {}
    for x, y in sorted(inside, key=lambda point: (point[1], point[0])):
        for start, end, beside in (
            ((x, y), (x + 1, y), (x, y - 1)),
            ((x + 1, y), (x + 1, y + 1), (x + 1, y)),
            ((x + 1, y + 1), (x, y + 1), (x, y + 1)),
            ((x, y + 1), (x, y), (x - 1, y)),
        ):
            if beside not in inside:
                ends.setdefault(start, []).append(end)
    loops = []
    while ends:
        start = min(ends, key=lambda point: (point[1], point[0]))
        corners = [start]
        here, heading = start, (0, 0)
        while True:
            end = ends[here].pop(0)
            if not ends[here]:
                del ends[here]
            step = (end[0] - here[0], end[1] - here[1])
            if step == heading:
                corners[-1] = end
            else:
                corners.append(end)
            here, heading = end, step
            if here == start:
                break
        path = f"M{start[0]} {start[1]}"
        for (x, y), (next_x, next_y) in zip(corners, corners[1:-1]):
            path += f"h{next_x - x}" if next_y == y else f"v{next_y - y}"
        loops.append(path + "z")
    return "".join(loops)


@cache
def layers(frame: Indexed, side: int) -> tuple[tuple[int, str], ...]:
    """The paths of a frame, each in one color, to paint in their order.

    A path also covers the pixels of the colors after it, which paint over it, so that it needs fewer
    corners. Of all orders of the colors, the one with the shortest paths comes back, and of two that are
    as short the one with the lower color first.
    """
    pixels: dict[int, list[Point]] = {}
    for place, index in enumerate(frame):
        if index:
            pixels.setdefault(index, []).append((place % side, place // side))

    @cache
    def shortest(left: frozenset[int]) -> tuple[int, tuple[tuple[int, str], ...]]:
        path = outline(point for index in left for point in pixels[index])
        if len(left) == 1:
            return len(path), ((next(iter(left)), path),)
        index = min(sorted(left), key=lambda each: shortest(left - {each})[0])
        length, after = shortest(left - {index})
        return len(path) + length, ((index, path), *after)

    return shortest(frozenset(pixels))[1] if pixels else ()


def frame_markup(shape: Shape, number: int) -> str:
    frame, shade = shape.frames[number]
    if shape.solid:
        # A frame of a solid is larger than a flat frame, and layers keep a 3D scene under the limit of the app
        drawn = layers(frame, shape.side)
    else:
        drawn = tuple(
            (index, "".join(f"M{x} {y}h{w}v{h}h-{w}z" for x, y, w, h in rectangles(frame, shape.side, index)))
            for index in sorted(set(frame) - {0})
        )
    paths = "".join(f'<path class="c{index}" d="{path}"/>' for index, path in drawn)
    if shade:
        # The light page lays the shade over the colors, and the dark page leaves it out
        paths += f'<path class="shade" d="{outline(shade)}"/>'
    return f'<g id="{shape.name}-f{number}">{paths}</g>'


def at_the_top(frame: Stored, side: int) -> tuple[Stored, int]:
    colors, shade = frame
    top = next((place for place, color in enumerate(colors) if color), 0) // side
    return (colors[top * side:] + (0,) * (top * side), frozenset((x, y - top) for x, y in shade)), top


def frames_markup(shape: Shape, numbers: Iterable[int]) -> str:
    markup = ""
    first: dict[Stored, tuple[int, int]] = {}
    for number in sorted(numbers):
        picture, top = at_the_top(shape.frames[number], shape.side)
        same, same_top = first.setdefault(picture, (number, top))
        if shape.solid and same != number:
            markup += (
                f'<g id="{shape.name}-f{number}" transform="translate(0 {top - same_top})">'
                f'<use href="#{shape.name}-f{same}"/></g>'
            )
        else:
            markup += frame_markup(shape, number)
    return markup


def shadow_markup(shadow: frozenset[Point]) -> str:
    return f'<path class="shadow" d="{outline(shadow)}"/>' if shadow else ""


def channel_to_linear(value: float) -> float:
    value /= 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def channel_to_encoded(value: float) -> float:
    return 255 * (value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055)


def luminance(color: Iterable[float]) -> float:
    red, green, blue = (channel_to_linear(channel) for channel in color)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: Iterable[float], second: Iterable[float]) -> float:
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def blend(page: Color, color: Iterable[float], opacity: float) -> tuple[float, ...]:
    return tuple(page[i] + (channel - page[i]) * opacity for i, channel in enumerate(color))


def readable_on_dark(color: Color, opacity: float, floor: float) -> Color:
    shown = blend(DARK_PAGE, color, opacity)
    brightest = (luminance(DARK_TEXT) + 0.05) / floor - 0.05
    if luminance(shown) <= brightest:
        return color
    factor = brightest / luminance(shown)
    target = [channel_to_encoded(channel_to_linear(channel) * factor) for channel in shown]
    return tuple(
        max(0, min(255, math.floor((channel - DARK_PAGE[i] * (1 - opacity)) / opacity)))
        for i, channel in enumerate(target)
    )


def hex_color(color: Iterable[int]) -> str:
    return "#" + "".join(f"{channel:02x}" for channel in color)


def share(value: float) -> str:
    return f"{value * 100:.3f}".rstrip("0").rstrip(".") + "%"


def number(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def frame_keyframes(name: str, order: Sequence[int], wanted: int) -> str:
    stops = []
    shown = None
    for position, frame in enumerate(order):
        if (frame == wanted) != shown:
            shown = frame == wanted
            stops.append(f"{share(position / len(order))}{{visibility:{'visible' if shown else 'hidden'}}}")
    return f"@keyframes {name}{{{''.join(stops)}}}"


def frame_uses(shape: Shape, order: Sequence[int], styles: dict[str, str], used: set[tuple[str, int]]) -> str:
    uses = []
    used.update((shape.name, wanted) for wanted in order)
    for wanted in dict.fromkeys(order):
        rest = "" if wanted == order[0] else ' visibility="hidden"'
        places = "".join(str(place) for place, frame in enumerate(order) if frame == wanted)
        name = f"f{len(order)}-{places}"
        if len(set(order)) > 1:
            seconds = f"{len(order) / FRAMES_PER_SECOND:g}"
            styles[name] = (
                frame_keyframes(f"k-{name}", order, wanted)
                + f".{name}{{animation:k-{name} {seconds}s step-end infinite}}"
            )
        uses.append(f'<use class="{name}" href="#{shape.name}-f{wanted}"{rest}/>')
    return "".join(uses)


def css_name(name: str) -> str:
    return name.replace("_", "-")


def direction_toward(across: float, down: float) -> tuple[int, bool]:
    passed = sum(abs(across) * cosine - down * sine > 0 for sine, cosine in BORDERS)
    return passed, across < 0


def sprite_markup(
    position: int,
    name: str,
    shape: Shape,
    flies: bool,
    settings: Settings,
    dice: random.Random,
    styles: dict[str, str],
    used: set[tuple[str, int]],
) -> str:
    size = shape.side * settings.scale
    margin = HOVER_PIXELS * settings.scale if flies else 0
    points = [
        (dice.uniform(0, VIEW[0] - size), dice.uniform(margin, VIEW[1] - size - margin)) for _ in range(LEGS)
    ]
    points.append(points[0])
    segment = settings.segment * (SHORTEST_SEGMENT_FACTOR + SEGMENT_FACTOR_SPREAD * dice.random())
    speed = settings.speed * settings.scale * (FLY_SPEED_FACTOR if flies else 1)
    path, facing, walking, resting = [], [], [], []
    toward: dict[int, list[str]] = {}
    for leg, (start, end) in enumerate(zip(points, points[1:])):
        walk_share = min(math.dist(start, end) / (speed * segment), LONGEST_WALK_SHARE)
        begins = share(leg / LEGS)
        arrives = share((leg + walk_share) / LEGS)
        path.append(f"{begins}{{transform:translate({number(start[0])}px,{number(start[1])}px)}}")
        path.append(f"{arrives}{{transform:translate({number(end[0])}px,{number(end[1])}px)}}")
        turned = f"translate({number(size)}px) scale(-1,1)" if end[0] < start[0] else "none"
        facing.append(f"{begins}{{transform:{turned}}}")
        walking.append(f"{begins}{{opacity:1}}{arrives}{{opacity:0}}")
        resting.append(f"{begins}{{opacity:0}}{arrives}{{opacity:1}}")
        direction, _ = direction_toward(end[0] - start[0], end[1] - start[1])
        toward.setdefault(direction, []).append(walking[-1])
    path.append(f"100%{{transform:translate({number(points[0][0])}px,{number(points[0][1])}px)}}")
    seconds = number(segment * LEGS)
    offset = number(-dice.uniform(0, segment * LEGS))
    if shape.turns:
        walks = [
            (f"d{direction}", stops if stops[0].startswith("0%") else ["0%{opacity:0}", *stops], "step-end")
            for direction, stops in sorted(toward.items())
        ]
    else:
        walks = [("walk", walking, "step-end")]
    for track, stops, easing in (
        ("path", path, "linear"), ("turn", facing, "step-end"), *walks, ("rest", resting, "step-end"),
    ):
        key = f"s{position}-{track}"
        styles[key] = (
            f"@keyframes k-{key}{{{''.join(stops)}}}"
            f".{key}{{animation:k-{key} {seconds}s {easing} {offset}s infinite}}"
        )
    if shape.turns:
        walking_frames = "".join(
            f'<g class="s{position}-d{direction}" opacity="0">{shadow_markup(shape.walk_shadows[direction])}'
            f"{frame_uses(shape, shape.turns[direction], styles, used)}</g>"
            for direction in sorted(toward)
        )
    else:
        walking_frames = (
            f'<g class="s{position}-walk" opacity="0">{shadow_markup(shape.walk_shadows[0])}'
            f"{frame_uses(shape, shape.walk, styles, used)}</g>"
        )
    body = (
        f'<g class="s{position}-turn"><g transform="scale({number(settings.scale)})">'
        f"{walking_frames}"
        f'<g class="s{position}-rest">{shadow_markup(shape.idle_shadow)}{frame_uses(shape, shape.idle, styles, used)}</g>'
        "</g></g>"
    )
    if flies:
        body = f'<g class="hover">{body}</g>'
    home = f"translate({number(points[0][0])} {number(points[0][1])})"
    return f'<g class="s{position}-path p-{css_name(name)}" transform="{home}">{body}</g>'


def render_scene(
    group: Group,
    cast: Mapping[str, Sprite],
    settings: Settings,
    turning: Mapping[str, Turns] | None = None,
    shaded: Mapping[str, Turns] | None = None,
) -> str:
    turning = turning or {}
    shaded = shaded or {}
    names = group.walk + group.fly
    palettes: dict[str, tuple[Color, ...]] = {}
    shapes: dict[str, Shape] = {}
    by_pixels: dict[tuple, Shape] = {}
    for name in dict.fromkeys(names):
        if name in turning:
            walks, still = turning[name].walk, turning[name].idle
        else:
            walks, still = (cast[name].walk,), cast[name].idle
        # The light page shows the frames with shadows of a sprite with depth, and the dark page its frames
        lit_walks, lit_still = walks, still
        if name in turning and name in shaded:
            lit_walks, lit_still = shaded[name].walk, shaded[name].idle
            if sizes(lit_walks, lit_still) != sizes(walks, still):
                raise ValueError(f"{name}: its frames with shadows do not have the count and the size of its frames")
        palette = tuple(dict.fromkeys(
            pixel for frame in [*(frame for walk in walks for frame in walk), *still]
            for row in frame for pixel in row if pixel is not None
        ))
        palettes[name] = palette

        def stored(frame: Frame, lit: Frame) -> tuple[Stored, frozenset[Point]]:
            shade, shadow = light_of(name, frame, lit)
            return (indexed(frame, palette), shade), shadow

        walk_frames = [
            [stored(frame, lit) for frame, lit in zip(walk, lit_walk)] for walk, lit_walk in zip(walks, lit_walks)
        ]
        idle_frames = [stored(frame, lit) for frame, lit in zip(still, lit_still)]
        label, side = f"x-{css_name(name)}", len(still[0])
        stored_walks = tuple(tuple(frame for frame, _ in walk) for walk in walk_frames)
        stored_idle = tuple(frame for frame, _ in idle_frames)
        walk_shadows = tuple(shared_shadow(name, side, walk) for walk in walk_frames)
        idle_shadow = shared_shadow(name, side, idle_frames)
        # A sprite with depth and one view walks to the right, and the mirror turns it, as it turns a flat sprite
        if len(walks) > 1:
            shape = turning_shape_of(label, side, stored_walks, stored_idle, walk_shadows, idle_shadow)
        else:
            shape = shape_of(
                label, side, stored_walks[0], stored_idle, name in turning, (walk_shadows[0], idle_shadow)
            )
        shapes[name] = by_pixels.setdefault((stored_walks, stored_idle, shape.solid, walk_shadows, idle_shadow), shape)
    dice = random.Random(f"zoo {group.name}")
    styles: dict[str, str] = {}
    used: set[tuple[str, int]] = set()
    sprites = [
        sprite_markup(position, name, shapes[name], position >= len(group.walk), settings, dice, styles, used)
        for position, name in enumerate(names)
    ]
    light = "".join(
        f".p-{css_name(name)}{{"
        + ";".join(f"--c{i}:{hex_color(color)}" for i, color in enumerate(palette, 1))
        + "}"
        for name, palette in palettes.items()
    )
    dark = "".join(
        f".p-{css_name(name)}{{"
        + ";".join(
            f"--c{i}:{hex_color(readable_on_dark(color, settings.opacity, settings.contrast))}"
            for i, color in enumerate(palette, 1)
        )
        + "}"
        for name, palette in palettes.items()
    )
    colors = max(len(palette) for palette in palettes.values())
    lights = any(
        shape.idle_shadow or any(shape.walk_shadows) or any(shade for _, shade in shape.frames)
        for shape in by_pixels.values()
    )
    hover = number(HOVER_PIXELS * settings.scale)
    css = (
        f".page{{fill:{hex_color(LIGHT_PAGE)}}}"
        + "".join(f".c{i}{{fill:var(--c{i})}}" for i in range(1, colors + 1))
        + (
            f".shade{{fill:{hex_color(SHADE)};fill-opacity:{SHADE_OPACITY}}}.shadow{{fill:{hex_color(SHADOW)}}}"
            if lights
            else ""
        )
        + light
        + f"@media (prefers-color-scheme:dark){{.page{{fill:{hex_color(DARK_PAGE)}}}{dark}"
        + (".shade,.shadow{display:none}" if lights else "")
        + "}"
        + f"@keyframes k-hover{{0%,100%{{transform:translateY(-{hover}px)}}50%{{transform:translateY({hover}px)}}}}"
        + f".hover{{animation:k-hover {HOVER_SECONDS:.2f}s ease-in-out infinite}}"
        + "".join(styles.values())
    )
    frames = "".join(
        frames_markup(shape, (index for name, index in used if name == shape.name)) for shape in by_pixels.values()
    )
    faded = "".join(f'<g opacity="{settings.opacity}">{sprite}</g>' for sprite in sprites)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VIEW[0]} {VIEW[1]}" '
        'preserveAspectRatio="xMidYMid slice" shape-rendering="crispEdges">'
        f"<style>{css}</style><defs>{frames}</defs>"
        f'<rect class="page" width="{VIEW[0]}" height="{VIEW[1]}"/>{faded}</svg>'
    )


def scenes_module(scenes: Mapping[str, str], solid_scenes: Mapping[str, str]) -> str:
    return (
        "export const SCENES = " + json.dumps(scenes, indent=2) + "\n"
        + "export const SOLID_SCENES = " + json.dumps(solid_scenes, indent=2) + "\n"
    )
