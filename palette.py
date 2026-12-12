import math

from canvas import Color

OUTLINE = (20, 20, 20)
WHITE = (255, 255, 255)
ORANGE = (240, 110, 30)
BLUE = (0, 95, 170)
YELLOW = (250, 205, 35)
BROWN = (135, 85, 50)
PINK = (240, 140, 150)
TAN = (235, 175, 85)
CREAM = (250, 228, 180)
STEEL = (150, 168, 192)
DENIM = (118, 138, 170)
GOLD = (250, 210, 70)
RUST = (175, 105, 45)
GRAY = (110, 110, 120)
SLATE = (80, 100, 150)
MIST = (176, 190, 204)
MAUVE = (160, 142, 172)
LILAC = (200, 186, 208)
GREEN = (30, 150, 80)
CHESTNUT = (184, 134, 88)
ROSE = (222, 100, 122)
FAWN = (208, 152, 100)
RED = (215, 50, 45)
SKIN = (245, 200, 170)

# The light on an animal with depth, for a light page. A fill in shade has
# SHADE over its color, as opaque as SHADE_OPACITY, and the shadow on the
# ground has the color SHADOW
SHADE = (0, 36, 114)
SHADE_OPACITY = 0.22
SHADOW = (176, 173, 165)


def in_shade(color: Color) -> Color:
    """A color in shade: SHADE over it, to the nearest whole number, as a scene of the Claude desktop app lays it."""
    red, green, blue = (
        math.floor(channel + (shade - channel) * SHADE_OPACITY + 0.5) for channel, shade in zip(color, SHADE)
    )
    return red, green, blue
