from collections.abc import Collection, Iterable, Mapping, Sequence

SIDE = 32
CENTER = 16

Color = tuple[int, int, int]
Point = tuple[int, int]
Frame = tuple[tuple[Color | None, ...], ...]
Grid = list[list[Color | None]]


def spans(rows: Mapping[int, tuple[int, int]]) -> frozenset[Point]:
    return frozenset((x, y) for y, (first, last) in rows.items() for x in range(first, last + 1))


def moved(points: Iterable[Point], shift_x: int, shift_y: int) -> frozenset[Point]:
    return frozenset((x + shift_x, y + shift_y) for x, y in points)


def mirrored(points: Iterable[Point]) -> frozenset[Point]:
    return frozenset((2 * CENTER - x, y) for x, y in points)


def ring(points: Collection[Point]) -> frozenset[Point]:
    return frozenset(
        neighbor
        for x, y in points
        for neighbor in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
        if neighbor not in points
    )


def blank_frame() -> Grid:
    return [[None] * SIDE for _ in range(SIDE)]


def put(grid: Grid, points: Iterable[Point], color: Color) -> None:
    for x, y in points:
        if not (0 <= x < SIDE and 0 <= y < SIDE):
            raise ValueError(f"pixel {(x, y)} is outside the {SIDE}x{SIDE} canvas")
        grid[y][x] = color


def paint(grid: Grid, fills: Sequence[tuple[Collection[Point], Color]], outline: Color) -> None:
    shape = frozenset().union(*(points for points, _ in fills))
    put(grid, ring(shape), outline)
    for points, color in fills:
        put(grid, points, color)


def frozen(grid: Grid) -> Frame:
    return tuple(tuple(row) for row in grid)


def drawn(art: str, legend: Mapping[str, Color | None]) -> Frame:
    lines = art.split("\n")
    if len(lines) != SIDE:
        raise ValueError(f"{len(lines)} rows, a frame has {SIDE}")
    grid = blank_frame()
    for y, line in enumerate(lines):
        if len(line) != SIDE:
            raise ValueError(f"row {y} has {len(line)} pixels, a frame is {SIDE} wide")
        for x, letter in enumerate(line):
            if letter not in legend:
                raise ValueError(f"letter {letter!r} at {(x, y)} is not in the legend")
            grid[y][x] = legend[letter]
    return frozen(grid)
