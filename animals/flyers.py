from canvas import Frame, Point, blank_frame, frozen, mirrored, paint, put, spans
from palette import BLUE, BROWN, ORANGE, OUTLINE, YELLOW
from sprite import Character

BIRD_BODY = spans({
    11: (18, 20), 12: (17, 21), 13: (17, 21), 14: (13, 21), 15: (9, 21), 16: (7, 20),
    17: (8, 19), 18: (10, 18), 19: (11, 17), 20: (13, 15),
})
BIRD_BEAK = spans({12: (22, 23), 13: (22, 22)})
BIRD_EYE: frozenset[Point] = frozenset({(19, 12)})
BIRD_WING_UP = spans({11: (11, 13), 12: (10, 14), 13: (10, 15), 14: (11, 15)})
BIRD_WING_DOWN = spans({16: (11, 16), 17: (11, 15), 18: (12, 14)})

BUTTERFLY_BODY = spans({row: (16, 16) for row in range(12, 22)})
BUTTERFLY_FEELERS: frozenset[Point] = frozenset({(15, 10), (14, 9), (17, 10), (18, 9)})
BUTTERFLY_UPPER_WING_OPEN = spans({11: (9, 12), 12: (8, 13), 13: (8, 14), 14: (8, 14), 15: (9, 14)})
BUTTERFLY_LOWER_WING_OPEN = spans({17: (10, 14), 18: (9, 14), 19: (9, 13), 20: (10, 13), 21: (11, 12)})
BUTTERFLY_SPOT_OPEN = spans({13: (10, 11), 14: (10, 11)})
BUTTERFLY_UPPER_WING_CLOSED = spans({11: (12, 13), 12: (11, 14), 13: (11, 14), 14: (11, 14), 15: (12, 14)})
BUTTERFLY_LOWER_WING_CLOSED = spans({17: (12, 14), 18: (11, 14), 19: (11, 14), 20: (12, 14), 21: (12, 13)})
BUTTERFLY_SPOT_CLOSED = spans({13: (12, 13), 14: (12, 13)})


def _bird_frame(wing: frozenset[Point]) -> Frame:
    grid = blank_frame()
    paint(grid, [(BIRD_BODY, YELLOW), (BIRD_BEAK, ORANGE)], OUTLINE)
    put(grid, BIRD_EYE, OUTLINE)
    paint(grid, [(wing, ORANGE)], OUTLINE)
    return frozen(grid)


def bird() -> Character:
    flap = (_bird_frame(BIRD_WING_UP), _bird_frame(BIRD_WING_DOWN))
    return Character(walk=flap, idle=flap, flies=True)


def _butterfly_frame(upper: frozenset[Point], lower: frozenset[Point], spot: frozenset[Point]) -> Frame:
    grid = blank_frame()
    paint(grid, [(upper | mirrored(upper), BLUE)], OUTLINE)
    paint(grid, [(lower | mirrored(lower), ORANGE)], OUTLINE)
    put(grid, spot | mirrored(spot), YELLOW)
    paint(grid, [(BUTTERFLY_BODY, BROWN)], OUTLINE)
    put(grid, BUTTERFLY_FEELERS, OUTLINE)
    return frozen(grid)


def butterfly() -> Character:
    flap = (
        _butterfly_frame(BUTTERFLY_UPPER_WING_OPEN, BUTTERFLY_LOWER_WING_OPEN, BUTTERFLY_SPOT_OPEN),
        _butterfly_frame(BUTTERFLY_UPPER_WING_CLOSED, BUTTERFLY_LOWER_WING_CLOSED, BUTTERFLY_SPOT_CLOSED),
    )
    return Character(walk=flap, idle=flap, flies=True)
