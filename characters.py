from animals.bear import bear, panda, polar_bear
from animals.bunny import bunny
from animals.capybara import capybara
from animals.crocodile import crocodile
from animals.elephant import elephant
from animals.flamingo import flamingo
from animals.flyers import bird, butterfly
from animals.fox import fox
from animals.giraffe import giraffe
from animals.hippo import hippo
from animals.kangaroo import kangaroo
from animals.lion import lion
from animals.monkey import monkey
from animals.owl import owl
from animals.peacock import peacock
from animals.santa import santa
from animals.penguin import penguin
from animals.seal import seal
from animals.zebra import zebra
from sprite import Character

COPIED = ("bunny", "bird", "butterfly")
HOPPERS: tuple[str, ...] = ("kangaroo",)
NEW_STYLE: tuple[str, ...] = (
    "lion", "zebra", "giraffe", "elephant", "hippo", "penguin", "polar_bear", "seal", "bear", "panda", "fox",
    "monkey", "crocodile", "capybara", "flamingo", "peacock", "kangaroo", "owl", "santa",
)
CAST: dict[str, Character] = {
    "lion": lion(),
    "zebra": zebra(),
    "giraffe": giraffe(),
    "elephant": elephant(),
    "hippo": hippo(),
    "penguin": penguin(),
    "polar_bear": polar_bear(),
    "seal": seal(),
    "bear": bear(),
    "panda": panda(),
    "fox": fox(),
    "bunny": bunny(),
    "monkey": monkey(),
    "crocodile": crocodile(),
    "capybara": capybara(),
    "flamingo": flamingo(),
    "peacock": peacock(),
    "kangaroo": kangaroo(),
    "owl": owl(),
    "santa": santa(),
    "bird": bird(),
    "butterfly": butterfly(),
}
