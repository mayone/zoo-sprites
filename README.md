# zoo-sprites

Pixel sprites of zoo animals for the background of a terminal: each animal walks or flies behind the text, and most of them turn to face you when they stop. A Python script draws them, and the GIF files it writes are in this repository.

![All frames of all animals](preview.png)

## Animals

| Name | Animal | Moves | Rests |
| --- | --- | --- | --- |
| `lion` | lion | walks | flicks its tail |
| `zebra` | zebra | walks | flicks its tail |
| `giraffe` | giraffe | walks | chews |
| `elephant` | elephant | walks | flaps its ears |
| `hippo` | hippo | walks | yawns |
| `penguin` | penguin | waddles | flaps its flippers |
| `polar_bear` | polar bear | walks | waves |
| `seal` | seal | arches and stretches on its belly | claps its flippers |
| `bear` | brown bear | walks | waves |
| `panda` | panda | walks | waves |
| `fox` | fox | walks | lifts its tail |
| `bunny` | rabbit | hops | sniffs and blinks |
| `monkey` | monkey | walks on all fours | scratches its head |
| `crocodile` | crocodile | walks low to the ground | opens its jaws |
| `capybara` | capybara | walks | balances an orange on its head |
| `flamingo` | flamingo | walks on two long legs | stands on one leg |
| `peacock` | peacock | walks with its train folded | fans its train |
| `kangaroo` | kangaroo | hops | shows the joey in its pouch |
| `owl` | owl | flies | hovers and blinks |
| `santa` | Santa in a sleigh that a reindeer pulls | flies | hovers and waves |
| `bird` | small bird | flies | flaps |
| `butterfly` | butterfly | flies | flaps |

A moving animal is a side view that faces right, and most of them have a big head and a small body. A resting animal faces the viewer, and a four-legged one sits or stands upright like a plush toy. `bunny`, `bird`, and `butterfly` are older drawings and keep one view. The three bears share one drawing and differ in color only.

## Files

Each animal has `sprites/<name>/walk.gif` and `sprites/<name>/idle.gif`:

- GIF89a, 32 by 32 pixels, a global color table, index 0 transparent.
- Every frame covers the whole canvas, is not interlaced, restores to the background (disposal 2), and lasts 12 centiseconds. The animation loops.
- A walker has 4 walk frames and 8 idle frames. Its feet are on row 30, except for the one frame in the air of `bunny` and of `kangaroo`.
- A flyer has 2 walk frames. `owl` and `santa` have 8 idle frames, and `bird` and `butterfly` have 2.
- The frames face right. A program that shows them mirrors the frames for the other direction.
- The walk and idle files of an animal have at most 15 colors together.

## 3D sprites

Each animal also has sprites with depth. A script makes them from the flat frames, and they need no other drawing.

![Each animal in the directions of its walk](preview3d.png)

Each animal has `sprites3d/<name>/walk.gif` and `sprites3d/<name>/idle.gif`. They have the format of the flat files, with these differences:

- A cell is 40 by 40 pixels. The camera looks down from 25 degrees, so the near end of an animal goes below the ground, and its far end above its flat place. The animal turns around the left edge of column 20, and the ground is the top edge of row 33.
- `walk.gif` is 360 by 40 pixels. Each of its frames holds 9 cells side by side, one for each direction of the walk. The animal of cell `k` walks toward `k` times 22.5 degrees in the picture: cell 0 comes toward the viewer, cell 4 goes to the right, and cell 8 goes away. A program that shows the frames mirrors them for the directions to the left.
- Cells 3, 4, and 5 show the side view of each walk frame, so the animal walks in them. The other cells show the front view of the first idle frame, because the side view gets narrow when it turns farther. In them, the whole animal rises in step with its side view: one pixel in every second frame when it walks, three pixels in the frame in the air for `kangaroo`, and one pixel in the frame where `seal` arches. `owl` and `santa` fly, so they stay level.
- `idle.gif` has the idle frames in one cell. The animal faces the viewer.
- `bunny`, `bird`, and `butterfly` have one view, so they do not turn. Their `walk.gif` is 40 by 40 pixels: it holds one cell, which goes to the right. Their `idle.gif` faces right too.

`solid.py` gives a flat frame a depth: each part is as deep as the balls that fit in its flat shape, so a round head becomes a ball and a leg a thin rod. `camera.py` draws that solid as a picture, with flat colors and a line around it, as in the flat sprite. Its picture also holds the [shadows](#shadows). `turning.py` holds the directions, and it lists the animals with depth in `TURNING_CAST`. From the front at eye level, a solid is the flat frame again, pixel for pixel, and a test holds that for every frame.

A program can download these files as it downloads the flat ones:

```
https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites3d/<name>/walk.gif
https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites3d/<name>/idle.gif
```

### Shadows

Each animal also has `sprites3d-shaded/<name>/walk.gif` and `sprites3d-shaded/<name>/idle.gif`, in the format of its files in `sprites3d/`. An animal in these files has a shade on its body and a shadow on the ground.

![Each animal with its shadows in the directions of its walk, on the color of a light page](preview3d-shaded.png)

- The files are for a light background. On a dark background, the shade does not show well and the shadow is lighter than the background, so a program shows the files of `sprites3d/` there.
- A frame of `sprites3d-shaded/` without its shade and its shadow is the frame of `sprites3d/`, pixel for pixel. A program can thus keep the pixels once, with one set of colors for each background: an animal has at most 15 pairs of a color in `sprites3d/` and its color in `sprites3d-shaded/`.
- The light comes from above and a little from the viewer, not from the left or the right. A mirrored frame is thus the correct picture of the walk to the other side.
- A fill in shade has the color (0, 36, 114) over it, 22 percent opaque: white becomes (199, 207, 224). A line, and a mark in the color of the line, have no shade.
- The shadow is an ellipse on the ground in the color (176, 173, 165). It goes around the animal in all the frames of a walk, and one pixel past it on each side. It thus stays still while the animal walks, and on the ground while the animal rises in a step or in a hop. `owl`, `santa`, `bird`, and `butterfly` fly, so they have no shadow.

`camera.py` finds the shade and the shadow of each picture, `palette.py` holds their colors, and `turning.py` lists the animals with their shadows in `SHADED_CAST`. A program can download these files too:

```
https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites3d-shaded/<name>/walk.gif
https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites3d-shaded/<name>/idle.gif
```

## Change or add an animal

`animals/` holds one module for each drawing. A frame is a picture of 32 lines of 32 letters, and a legend gives each letter its color. `characters.py` lists the animals in `CAST`, and `palette.py` holds the colors. `looks.py` holds the rules of a zoo animal, such as the row of its feet and how far its resting pose may sit from its walking pose, and the tests apply them to every name in `NEW_STYLE`. An animal that hops is also named in `HOPPERS`: the four frames of its walk all differ, and the third is in the air. Its front view in the 3D sprites rises as high as that frame. `theme.toml` lists the areas of the [Claude desktop app](#claude-desktop-app) background.

After a change, write the files again and run the tests:

```console
python3 -B draw.py
python3 -B theme.py
python3 -B -m unittest discover -p 'test_*.py'
```

`draw.py` writes the GIF files in `sprites/`, `sprites3d/`, and `sprites3d-shaded/`, `preview.png`, `preview3d.png`, and `preview3d-shaded.png`, and `theme.py` writes `plugin/zoo-theme/hooks/scenes.js`. A new animal needs no drawing for its 3D sprites. `THIN` in `turning.py` limits the depth of an animal with thin parts, such as the wings of `butterfly`, and `ARCH_LIFTS` there names an animal whose front view rises once in its walk, such as `seal`. The same code always writes the same bytes, and a test fails when a file in the repository is not what the code writes. The scripts need Python 3.11 or later and nothing else. Two tests run the `claude` command and skip without it.

## Use in Ghostty

The files fit the sprite background of Ghostty in [mayone/dotfiles](https://github.com/mayone/dotfiles): a generator there turns the walk and idle GIF files of each sprite into a shader that draws the sprites behind the text. It accepts the flat files and the 3D files. Each frame of a GIF holds square cells side by side: one in an idle file, and one for each direction in a walk file, at most 16. The side of a cell is a multiple of 8 and at most 96 pixels, the same in both files of a sprite. A GIF has no interlace and at most 64 frames, a walk has at most 64 frames in all its directions together, and the walk and idle files of a sprite have at most 15 colors together. `ghostty/zoo_shader.py` of the dotfiles uses the flat files of a commit of this repository, which it pins in its `COMMIT`.

A program can download the files of one commit over HTTPS, without a GitHub login:

```
https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites/<name>/walk.gif
https://raw.githubusercontent.com/mayone/zoo-sprites/<commit>/sprites/<name>/idle.gif
```

## Claude desktop app

`plugin/zoo-theme` is a Claude Code mod: the animals walk and fly behind the conversation in the Code tab of the Claude desktop app, on a cream page in light mode and a dark one in dark mode. In dark mode their colors get darker, so that the text keeps a contrast of 3 to 1. The background is flat or in 3D: `/zoo 3d` and `/zoo 2d` switch between the two.

It shows in local sessions of the Code tab on Windows and macOS. A WSL session loads no plugins. It needs Claude Code 2.1.324 or later in the Code tab: `/status` there shows the version.

### Install

Clone this repository and run the script of your system. It copies `plugin/zoo-theme` to `.claude/skills/zoo-theme` in your home folder, or in `CLAUDE_CONFIG_DIR` when that is set, and replaces an older copy there.

On Windows, in PowerShell or cmd:

```console
git clone https://github.com/mayone/zoo-sprites.git
cd zoo-sprites
.\apply.cmd
```

`apply.cmd` has never been run on Windows.

On macOS:

```console
git clone https://github.com/mayone/zoo-sprites.git
cd zoo-sprites
./apply.sh
```

Then start a new session in the Code tab and send a message: the background shows after the first message.

If another mod on this computer also sets the theme, the two compete for the background: turn one of them off. `/zoo off` turns this one off.

### Pick the background

Each new session shows a random area of `theme.toml`. `/zoo` in the Code tab changes that on this computer:

| Command | What it does |
| --- | --- |
| `/zoo` | Shows the choice, 2D or 3D, and the areas |
| `/zoo <area>` | Shows that area now and in new sessions |
| `/zoo random` | Shows a random area in each new session |
| `/zoo 3d` | Shows the area in 3D, now and in new sessions |
| `/zoo 2d` | Shows the area flat again, now and in new sessions |
| `/zoo off` | Turns the background off, now and in new sessions |

In 3D, the animals are the [3D sprites](#3d-sprites): an animal that walks faces where it goes, and an animal that rests faces you. A walk takes the nearest of the nine directions, and the animal turns in one step. In light mode, the animals have their [shadows](#shadows). In dark mode, they have none. `bunny`, `bird`, and `butterfly` have one view, so they turn as in 2D, by a mirror. A new install shows the flat background until `/zoo 3d`.

An area name in `theme.toml` has at most 61 letters, digits, `_` and `-`. It does not end with `-3d`, because the 3D scene of an area has the name of the area and that ending. It is not `off`, `random`, `2d`, or `3d` either: `/zoo` takes these words as commands, in any case.

### Update and remove

To update, run `git pull`, run `apply.cmd` or `apply.sh` again, and start a new session.

To remove the background, delete `.claude/skills/zoo-theme` in your home folder and start a new session. If the colors stay, open Settings in the Code tab, search for `code appearance`, and select **Remove colors**.

## License

The code is under the MIT License (`LICENSE`). The sprites are dedicated to the public domain under CC0 1.0 (`LICENSE-SPRITES`): the GIF files in `sprites/`, `sprites3d/`, and `sprites3d-shaded/`, `preview.png`, `preview3d.png`, `preview3d-shaded.png`, the pixel art in the source files, and the scenes in `plugin/zoo-theme/hooks/scenes.js`. `plugin/zoo-theme/hooks/make-colors.js` and `make-colors.d.ts` come from the Claude Code mod documentation, unchanged, and neither license covers them.
