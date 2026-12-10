from animals.bear import bear, panda, polar_bear
from animals.bunny import bunny
from animals.elephant import elephant
from animals.flyers import bird, butterfly
from animals.giraffe import giraffe
from animals.lion import lion
from animals.penguin import penguin
from animals.seal import seal
from animals.zebra import zebra
from sprite import Character

COPIED = ("bunny", "bird", "butterfly")
NEW_STYLE: tuple[str, ...] = (
    "lion", "zebra", "giraffe", "elephant", "penguin", "polar_bear", "seal", "bear", "panda",
)
CAST: dict[str, Character] = {
    "lion": lion(),
    "zebra": zebra(),
    "giraffe": giraffe(),
    "elephant": elephant(),
    "penguin": penguin(),
    "polar_bear": polar_bear(),
    "seal": seal(),
    "bear": bear(),
    "panda": panda(),
    "bunny": bunny(),
    "bird": bird(),
    "butterfly": butterfly(),
}
