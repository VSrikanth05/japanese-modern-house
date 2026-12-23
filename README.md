# Japanese Modern House

A walkable Kyoto-contemporary house inside a village-style walled compound: architecture and grounds built with Blender Python, furniture generated with Tripo MCP.

**[Walk through it in your browser](https://vsrikanth05.github.io/japanese-modern-house/)** (desktop or phone, about 18 MB to load)

![Zen courtyard with a red maple and the lit house behind](renders/01_exterior_hero.png)

| | |
| --- | --- |
| ![Living room](renders/02_living_and_courtyard.png) | ![Pool garden](renders/07_pool_garden.png) |
| ![Village gate](renders/06_village_gate.png) | ![Campfire circle](renders/08_campfire.png) |

![Floor plan from above with the roof hidden](renders/05_topdown_cutaway.png)

Built by Claude Opus 5.6 in Claude Code, using Blender 5.2, Tripo and three.js.

## Walk in the browser

Open https://vsrikanth05.github.io/japanese-modern-house/, or run it locally from this folder in PowerShell:

```powershell
Start-Process http://localhost:8123/walkthrough.html; python -m http.server 8123 --bind 127.0.0.1 -d exports
```

Click to enter. `WASD` or arrows walk, mouse looks, `Shift` walks faster, `1` to `9` jump between places, `Esc` frees the cursor.
On a phone, drag on the left half to walk and on the right half to look.
`Ctrl+C` in the terminal stops the server.

## Walk in Blender

1. Open `japanese_modern_house.blend` (Blender 5.2). It opens in Material Preview, looking through `Walk_Start_Camera`. That mode is fast enough to walk in; for the golden-hour lighting switch the viewport to Rendered (`Z`, then 8), which runs at about 3 fps on integrated graphics.
2. With the mouse over the viewport press `Shift` + `` ` `` (or View > Navigation > Walk Navigation).
3. `WASD` moves, mouse looks, `Tab` toggles gravity, scroll wheel changes speed, `Shift` runs, left click confirms, `Esc` cancels.

Set a comfortable speed under Preferences > Navigation > Walk (about 2 m/s, view height 1.65 m).
Blender's walk mode has gravity but no wall collision. The browser tour has both.
Frames 1 to 10 on the timeline jump between the bookmarked cameras.

## Rebuild

`scripts\build_all.ps1` regenerates everything from the scripts and `assets/tripo`. It overwrites `japanese_modern_house.blend`, so save hand edits under another name first.

| Script | Does |
| --- | --- |
| `make_textures.py` | Synthesises the architectural PBR textures |
| `build_architecture.py` | Shell, roof, engawa, garden |
| `build_grounds.py` | Compound wall, entrance gate, pool garden, campfire circle |
| `assemble_interiors.py` | Scales, grounds and places the Tripo assets, plus styling |
| `setup_lighting_and_walk.py` | Sun, sky, 2700 K lamps, cameras, viewport |
| `check_walkable.py` | Tests that every room is reachable along a 0.9 m wide path |
| `export_web.py`, `web/` | Light bake, GLB and browser tour |
| `render_qa.py` | Verification renders |

`tripo_project_manifest.json` lists every Tripo task ID, prompt and file.
