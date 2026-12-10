import json
import math
import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from canvas import Color, Frame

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

Indexed = tuple[int, ...]


class Sprite(Protocol):
    @property
    def walk(self) -> tuple[Frame, ...]: ...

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
    frames: tuple[Indexed, ...]
    walk: tuple[int, ...]
    idle: tuple[int, ...]


def palette_of(sprite: Sprite) -> tuple[Color, ...]:
    return tuple(dict.fromkeys(
        pixel for frame in sprite.walk + sprite.idle for row in frame for pixel in row if pixel is not None
    ))


def indexed(frame: Frame, palette: Sequence[Color]) -> Indexed:
    numbers = {color: number for number, color in enumerate(palette, 1)}
    return tuple(0 if pixel is None else numbers[pixel] for row in frame for pixel in row)


def shape_of(name: str, side: int, walk: Sequence[Indexed], idle: Sequence[Indexed]) -> Shape:
    frames = tuple(dict.fromkeys(tuple(walk) + tuple(idle)))
    return Shape(
        name=name,
        side=side,
        frames=frames,
        walk=tuple(frames.index(frame) for frame in walk),
        idle=tuple(frames.index(frame) for frame in idle),
    )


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


def frame_markup(shape: Shape, number: int) -> str:
    frame = shape.frames[number]
    paths = "".join(
        f'<path class="c{index}" d="'
        + "".join(f"M{x} {y}h{w}v{h}h-{w}z" for x, y, w, h in rectangles(frame, shape.side, index))
        + '"/>'
        for index in sorted(set(frame) - {0})
    )
    return f'<g id="{shape.name}-f{number}">{paths}</g>'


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


def frame_uses(shape: Shape, kind: str, order: Sequence[int], styles: dict[str, str]) -> str:
    uses = []
    for wanted in dict.fromkeys(order):
        rest = "" if wanted == order[0] else ' visibility="hidden"'
        name = f"{shape.name}-{kind}{wanted}"
        if len(set(order)) > 1:
            seconds = number(len(order) / FRAMES_PER_SECOND)
            styles[name] = (
                frame_keyframes(f"k-{name}", order, wanted)
                + f".{name}{{animation:k-{name} {seconds}s step-end infinite}}"
            )
        uses.append(f'<use class="{name}" href="#{shape.name}-f{wanted}"{rest}/>')
    return "".join(uses)


def css_name(name: str) -> str:
    return name.replace("_", "-")


def sprite_markup(
    position: int,
    name: str,
    shape: Shape,
    flies: bool,
    settings: Settings,
    dice: random.Random,
    styles: dict[str, str],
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
    path.append(f"100%{{transform:translate({number(points[0][0])}px,{number(points[0][1])}px)}}")
    seconds = number(segment * LEGS)
    offset = number(-dice.uniform(0, segment * LEGS))
    for track, stops, easing in (
        ("path", path, "linear"), ("turn", facing, "step-end"), ("walk", walking, "step-end"), ("rest", resting, "step-end"),
    ):
        key = f"s{position}-{track}"
        styles[key] = (
            f"@keyframes k-{key}{{{''.join(stops)}}}"
            f".{key}{{animation:k-{key} {seconds}s {easing} {offset}s infinite}}"
        )
    body = (
        f'<g class="s{position}-turn"><g transform="scale({number(settings.scale)})">'
        f'<g class="s{position}-walk" opacity="0">{frame_uses(shape, "w", shape.walk, styles)}</g>'
        f'<g class="s{position}-rest">{frame_uses(shape, "i", shape.idle, styles)}</g>'
        "</g></g>"
    )
    if flies:
        body = f'<g class="hover">{body}</g>'
    home = f"translate({number(points[0][0])} {number(points[0][1])})"
    return f'<g class="s{position}-path p-{css_name(name)}" transform="{home}">{body}</g>'


def render_scene(group: Group, cast: Mapping[str, Sprite], settings: Settings) -> str:
    names = group.walk + group.fly
    palettes = {name: palette_of(cast[name]) for name in dict.fromkeys(names)}
    shapes: dict[str, Shape] = {}
    by_pixels: dict[tuple[tuple[Indexed, ...], tuple[Indexed, ...]], Shape] = {}
    for name, palette in palettes.items():
        sprite = cast[name]
        walk = tuple(indexed(frame, palette) for frame in sprite.walk)
        idle = tuple(indexed(frame, palette) for frame in sprite.idle)
        shapes[name] = by_pixels.setdefault(
            (walk, idle), shape_of(f"x-{css_name(name)}", len(sprite.walk[0]), walk, idle)
        )
    dice = random.Random(f"zoo {group.name}")
    styles: dict[str, str] = {}
    sprites = [
        sprite_markup(position, name, shapes[name], position >= len(group.walk), settings, dice, styles)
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
    hover = number(HOVER_PIXELS * settings.scale)
    css = (
        f".page{{fill:{hex_color(LIGHT_PAGE)}}}"
        + "".join(f".c{i}{{fill:var(--c{i})}}" for i in range(1, colors + 1))
        + light
        + f"@media (prefers-color-scheme:dark){{.page{{fill:{hex_color(DARK_PAGE)}}}{dark}}}"
        + f"@keyframes k-hover{{0%,100%{{transform:translateY(-{hover}px)}}50%{{transform:translateY({hover}px)}}}}"
        + f".hover{{animation:k-hover {HOVER_SECONDS:.2f}s ease-in-out infinite}}"
        + "".join(styles.values())
    )
    frames = "".join(
        frame_markup(shape, index) for shape in by_pixels.values() for index in range(len(shape.frames))
    )
    faded = "".join(f'<g opacity="{settings.opacity}">{sprite}</g>' for sprite in sprites)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VIEW[0]} {VIEW[1]}" '
        'preserveAspectRatio="xMidYMid slice" shape-rendering="crispEdges">'
        f"<style>{css}</style><defs>{frames}</defs>"
        f'<rect class="page" width="{VIEW[0]}" height="{VIEW[1]}"/>{faded}</svg>'
    )


def scenes_module(scenes: Mapping[str, str]) -> str:
    return "export const SCENES = " + json.dumps(scenes, indent=2) + "\n"
