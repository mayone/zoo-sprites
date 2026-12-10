from animals.bunny import bunny
from animals.flyers import bird, butterfly
from sprite import Character

COPIED = ("bunny", "bird", "butterfly")
NEW_STYLE: tuple[str, ...] = ()
CAST: dict[str, Character] = {
    "bunny": bunny(),
    "bird": bird(),
    "butterfly": butterfly(),
}
