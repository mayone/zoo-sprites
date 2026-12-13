#!/usr/bin/env python3
import argparse
import os
import re
import sys
import tomllib
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path

from scene import Group, Settings, Sprite, Turns, render_scene, scenes_module

MAX_SCENE_CHARACTERS = 100_000
SETTING_DEFAULTS = {"scale": 3.0, "opacity": 0.6, "speed": 24.0, "segment": 24.0, "contrast": 3.0}
SOLID_ENDING = "-3d"
GROUP_NAME = re.compile(r"[A-Za-z0-9_-]{1,61}")
COMMAND_WORDS = ("off", "random", "2d", "3d")
KINDS = ("walk", "fly")


class ThemeError(ValueError):
    pass


def load_theme(path: Path, names: Collection[str]) -> tuple[Settings, tuple[Group, ...]]:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ThemeError(f"{path}: {error}") from error
    settings = dict(SETTING_DEFAULTS)
    groups = []
    for key, value in raw.items():
        if isinstance(value, dict):
            groups.append(_group(key, value, names))
        elif key in SETTING_DEFAULTS:
            settings[key] = _setting(key, value)
        else:
            raise ThemeError(f"{key} is not a setting: use {', '.join(SETTING_DEFAULTS)}, or a [group] table")
    if not groups:
        raise ThemeError(f"{path} has no group: add a [group] table with walk or fly")
    return Settings(**settings), tuple(groups)


def _setting(key: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ThemeError(f"{key} is {value!r}: it must be a number above 0")
    if key == "opacity" and value > 1:
        raise ThemeError(f"opacity is {value}: it must be 1 or less")
    if key == "contrast" and value < 1:
        raise ThemeError(f"contrast is {value}: it must be 1 or more")
    return float(value)


def _group(name: str, table: dict, names: Collection[str]) -> Group:
    if not GROUP_NAME.fullmatch(name):
        raise ThemeError(f"[{name}]: a group name has letters, digits, _ and - only, at most 61 of them")
    if name.lower() in COMMAND_WORDS:
        raise ThemeError(
            f"[{name}]: a group cannot be named {', '.join(COMMAND_WORDS)}: /zoo takes these words as commands"
        )
    if name.endswith(SOLID_ENDING):
        raise ThemeError(f"[{name}]: a group name cannot end with {SOLID_ENDING}: the 3D scene of a group ends so")
    unknown = sorted(set(table) - set(KINDS))
    if unknown:
        raise ThemeError(f"[{name}]: {', '.join(unknown)} is not walk or fly")
    lists: dict[str, tuple[str, ...]] = {}
    for kind in KINDS:
        value = table.get(kind, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ThemeError(f"[{name}]: {kind} must be a list of character names")
        missing = [item for item in value if item not in names]
        if missing:
            raise ThemeError(f"[{name}]: no character named {', '.join(missing)}")
        lists[kind] = tuple(value)
    if not lists["walk"] + lists["fly"]:
        raise ThemeError(f"[{name}]: the group has no characters: list some under walk or fly")
    return Group(name, walk=lists["walk"], fly=lists["fly"])


def write_scenes(
    out: Path,
    cast: Mapping[str, Sprite],
    theme_path: Path,
    turning: Mapping[str, Turns] | None = None,
    shaded: Mapping[str, Turns] | None = None,
) -> dict[str, tuple[int, int]]:
    settings, groups = load_theme(theme_path, cast.keys())
    scenes = {group.name: render_scene(group, cast, settings) for group in groups}
    solid_scenes = {group.name: render_scene(group, cast, settings, turning, shaded) for group in groups}
    for kind, each in (("", scenes), ("3D ", solid_scenes)):
        for name, svg in each.items():
            if len(svg) > MAX_SCENE_CHARACTERS:
                raise ThemeError(
                    f"the {kind}{name} scene has {len(svg)} characters, more than {MAX_SCENE_CHARACTERS}: "
                    f"take characters out of [{name}]"
                )
    temporary = out.with_name(out.name + ".tmp")
    temporary.write_text(scenes_module(scenes, solid_scenes), encoding="utf-8", newline="\n")
    os.replace(temporary, out)
    return {name: (len(scenes[name]), len(solid_scenes[name])) for name in scenes}


def main(
    argv: Sequence[str] | None = None,
    cast: Mapping[str, Sprite] | None = None,
    turning: Mapping[str, Turns] | None = None,
    shaded: Mapping[str, Turns] | None = None,
) -> int:
    here = Path(__file__).parent
    parser = argparse.ArgumentParser(description="Write the scenes of the Claude desktop background.")
    parser.add_argument("--theme", type=Path, default=here / "theme.toml")
    parser.add_argument("--out", type=Path, default=here / "plugin" / "zoo-theme" / "hooks" / "scenes.js")
    arguments = parser.parse_args(argv)
    if cast is None:
        from characters import CAST
        from turning import SHADED_CAST, TURNING_CAST

        cast, turning, shaded = CAST, TURNING_CAST, SHADED_CAST
    try:
        sizes = write_scenes(arguments.out, cast, arguments.theme, turning, shaded)
    except ThemeError as error:
        print(f"theme: {error}", file=sys.stderr)
        return 1
    for name, (flat, solid) in sizes.items():
        print(f"{name}: {flat} characters, {solid} in 3D")
    return 0


if __name__ == "__main__":
    sys.exit(main())
