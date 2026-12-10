from animals.bunny import bunny
from animals.elephant import elephant
from animals.flyers import bird, butterfly
from animals.giraffe import giraffe
from animals.lion import lion
from animals.zebra import zebra
from sprite import Character

COPIED = ("bunny", "bird", "butterfly")
NEW_STYLE: tuple[str, ...] = ("lion", "zebra", "giraffe", "elephant")
CAST: dict[str, Character] = {
    "lion": lion(),
    "zebra": zebra(),
    "giraffe": giraffe(),
    "elephant": elephant(),
    "bunny": bunny(),
    "bird": bird(),
    "butterfly": butterfly(),
}
