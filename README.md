# myassets

Reusable 3D models, textures, shaders, audio, UI graphics, and Blender/Python asset-pipeline scripts extracted from **SLASK / Syndicate Street** (Godot 4.7).

All Godot `.import` sidecars, `.godot/` caches, and `__pycache__/` folders have been stripped so the library can be dropped into any Godot 4, Blender, or other 3D project cleanly.

## Repository Overview

| Folder | Contents | Files | Approx. Size |
| --- | --- | ---: | ---: |
| `models/` | Game-ready `.glb` / `.gltf` 3D assets (`city`, `people`, `landmarks`, `vehicles`, `props`, `services`, `flat`, `tram`, etc.) | 649 | ~416 MB |
| `textures/` | Tiling world & surface PBR textures | 32 | ~41 MB |
| `ui/` | HUD, icons, and 2D UI graphics | 74 | ~2 MB |
| `audio/` | Sound effects & music (`cc0/`, `made/`, `music/`) | 79 | ~22 MB |
| `shaders/` | Godot `.gdshader` and `.gdshaderinc` shaders (`include/` for shared helpers) | 84 | ~0.1 MB |
| `tools/` | Blender & Python build/cleanup scripts (`city/`, `estate/`, `people/`, `props/`, `unfight.py`, etc.) | 67 | ~1.8 MB |

> **Note:** Raw un-decimated / high-res Tripo & Concept masters (`source_art/`, ~2 GB) are intentionally excluded from this Git repository to keep clone and push times fast.

## Model Breakdown (`models/`)

| Subfolder | Description | Files | Approx. Size |
| --- | --- | ---: | ---: |
| `city/` | Modular city blocks, facades, streets, and urban kit pieces | 375 | ~215 MB |
| `people/` | Character models & rigs | 95 | ~112 MB |
| `landmarks/` | Hero & landmark buildings | 8 | ~13 MB |
| `services/` | Service / utility buildings | 12 | ~5 MB |
| `flat/` | Apartment / interior pieces | 10 | ~4 MB |
| `vehicles/` | Cars and drivable/parked vehicles | 8 | ~3.5 MB |
| `props/` | Street clutter, containers, and small props | 14 | ~1.7 MB |
| `coca/`, `grow/`, `amph/`, `tram/` | Specialized props, plants, and tram assets | 45 | ~2.6 MB |
| *(root)* | Shared / standalone `.glb` assets | 82 | ~59 MB |

## Asset Conventions (Godot 4 / Blender)

- **Scale:** `1 unit = 1 meter`.
- **Origin:** XY centered at `(0, 0)`, lowest vertex resting on `Y = 0` (`Z = 0` in Blender).
- **Orientation:** Blender `-Y` exports to `+Z` in Godot (`+Y` up). Gameplay entities in Godot expect `-Z` (`Vector3.FORWARD`) as forward; rotate instantiated visual children `180°` on `Y` if needed.
- **Texel Budgets:**
  - World tiling surfaces: `2048x2048` max
  - Hero assets (vehicles, characters, multi-story buildings): `1024x1024` max
  - Props & clutter: `512x512` max
- **Draw Calls:** Static buildings/props are merged by material (`1` mesh with `<= 8` surfaces) with deduplicated materials and z-fighting cleaned via `tools/estate/unfight.py`.

## Usage

### In Godot 4
Copy only the specific subfolders or `.glb` / texture / shader files you need into your new project's `assets/` directory and let Godot generate fresh `.import` files on first open.

### In Blender
1. Open **Edit → Preferences → File Paths → Asset Libraries**.
2. Add this `myassets` folder (or a subfolder of `.blend` masters you add later) so you can browse and drag-and-drop assets via the **Asset Browser**.

## Licensing & Provenance

- `audio/cc0/`: CC0 public-domain audio.
- `audio/made/`, `audio/music/`, `models/`, `textures/`, `ui/`, `shaders/`, `tools/`: Original/project-created assets, AI-assisted/Tripo-derived models, or project-configured shaders from SLASK / Syndicate Street. Check individual asset origins before redistributing publicly.
