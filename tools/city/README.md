# Version 1 city layout (generator)

`python art_src/city/layout_v1.py [--seed N] [--no-png]`. Plain Python 3 and Pillow. It runs in about 3 seconds, and the same seed always gives the same result.

This script turns sketch 3 (`docs/concept_art/version1_layout_sketch3.png`) into a concrete layout you can check. It is **not game data yet**. It writes:
- `art_src/city/layout_v1.json`: the layout, plus the check results under `checks` and `chunks`.
- `docs/concept_art/version1_layout_generated.png`: the top-down picture.

The decisions behind it are in `docs/decisions/2026-12-02-version1-city.md`.

## Coordinates
- Metres, in **game coordinates** seen from above: x points east, z points south.
- The map runs from (-100, -130) to (600, 470).
- **Today's block keeps its place around (0, 0)**, so its four chunk files, spawns and saves stay valid. The estate corner is x -100..100, z -130..140.
- `yaw` is Godot's rotation about Y, in degrees. A building's local -Z (forward) points at the street it fronts. The corner formula is the same as in `art_src/layout/draw_estate_map.py`.

## What the JSON holds
| Key | Contents |
|---|---|
| `streets` | Centre-line polylines with `width` (carriageway including parking lanes), `sidewalk`, `kerbs`, `parking` (`both`, `one_side` or `none`), `median`, `trees`. Roles: boulevard (wraps the estate), main, street, edge, the diagonal avenue `diag`, the harbour `quay_lane`, and the estate lanes. Today's four roads are copied unchanged from `district.json` (`today: true`). |
| `footpaths` | No cars. `path` (estate, park, square), `passage` (a 5 m gateway through a block to its courtyard), `alley` (6 m, through a split block). These are the chase shortcuts. |
| `blocks` | Each city block: polygon between street centres, `building_line` (inset by half the street width plus the sidewalk), `program` (`perimeter`, `split`, `park`, `square`, `green`), its plots and specials. |
| `plots` | About 290 city buildings. Each has `front` (two points on the building line), `polygon`, `center`, `yaw`, `frontage`, `depth`, `storeys` (5 to 8; 8 towers are 12 to 16), `type` 1..20, `corner`, and `ground_floor` (a special unit, a generic shop, or null). |
| `specials` | Every special place, once. `kind`: `existing` (from today's chunk data), `standalone` (its own footprint at its decided size), `ground_floor` (a unit in a city plot), `harbour`, `estate`, `area`. |
| `areas` | Parks, the square, allotments, parking lots (with `stalls`), the quay apron, water, and green slivers left by the avenue. |
| `estate` | Today's buildings (read from `data/rosengard/chunks/*.json`), the new estate buildings, 15 low slabs on the curved lanes, and what moved. |
| `harbour`, `checks`, `chunks` | The harbour band, the printed check numbers, and the chunk figures. |

## How it is built
1. **Street grid.** A street grid of 9 x 9 lines. Every crossing is moved 3 to 6 m to alternating sides, and long spans get a bend in the middle, so no street runs straight for more than about 95 m.
   - The boulevard and two other streets are smooth curves; one of them is an arc across the middle.
   - One street leans about 10 degrees (the angled street).
   - Grid cells inside the estate corner and the harbour get no streets.
2. **Diagonal avenue.** It runs from the south edge to the square's corner and bends a little at each crossing. The blocks it crosses are split along it.
3. **Block programs.** The square and the park are chosen, then the standalone special places, largest first. Each goes into the nearest block that fits, with its front on the building line nearest its point in the sketch.
4. **Split blocks and passages.** 6 blocks get an alley (split blocks); about 40% of the rest get a passage.
5. **Plots.** Each block side is walked and filled with plots 20 to 32 m wide and 13 to 16 m deep (the depth is the same for the whole block), until the side is full. Corners belong to one side.
6. **Towers and ground floors.**
   - 8 corner plots at least 120 m apart become towers.
   - Fronts, shops and places take the ground floor of the nearest plot to their point in the sketch.
   - About half the plots on wide streets, and 15% of the others, get a generic shop (pizzeria, kebab, grocery and so on).
7. **Types 1..20.** Assigned in a greedy pass: a plot never takes a type a touching neighbour already has (within 2 m), it prefers types not used within 45 m, and the least-used type wins. Result: 14 to 15 of each type, no two of the same type touching, and the nearest two of the same type are about 45 m apart.
8. **Estate.**
   - Today's buildings come from the chunk files. The police station is left out because it moves to the boulevard.
   - New: the youth club, weed M, tramadol store 1, Elefantparken and the allotments.
   - Five curved lanes link today's roads to the boulevard. Low slabs (3 to 5 storeys) are placed along those lanes wherever they fit.
9. **Harbour.** The harbour street on the city side, then a band of buildings, a quay lane, the quay apron and the water.
   - Fronting the street: Gittan's night warehouse, the car wash, the chop shop, amph L and the chemical foreman.
   - Fronting the quay lane: amph S and amph M.
   - The Kvist yard is across the harbour street, on the city side.

## Checks (seed 20261202)
- Overlaps: 0 for building/building, building/street (including sidewalks), building/footpath, area/building and area/street.
- Special places: 41 of 41 placed exactly once.
- Plots fronting a street: 290 of 290.
- Road network: one connected piece. Estate buildings all within 14 m of a lane or path.
- Longest straight street: 95 m.
- Walking at 4.70 m/s:

| Route | Distance | Time |
|---|---|---|
| Boiler house to Gittan's warehouse | 666 m | 142 s |
| Boiler house to the Kvist yard | 644 m | 137 s |
| Boiler house to the baths | 480 m | 102 s |
| Boiler house to the grow shop | 307 m | 65 s |
| West edge to east edge | 803 m | 171 s |
| North edge to south edge | 688 m | 146 s |
| Estate north-west corner to the south-east corner | 1,120 m | 238 s |

## How it becomes game data (proposal; built, see "Game data" below)
- **Chunk size.** Keep `ChunkStreamer.CHUNK_SIZE = 48`. Chunk index = `floor(x / 48), floor(z / 48)`. Today's block is chunks -1..0 by -1..0, as now.
- **Chunk count.** The map is chunks x -3..12 by z -3..9: **208 chunks**, of which 164 hold buildings. At most 5 building centres fall in one chunk.
- **Loading.** Keep load radius 2 (5 x 5 chunks, 240 x 240 m around each player; one screen shows about 48 x 44 m) and unload radius 3. The busiest 5 x 5 window holds about 64 buildings plus their props. That number goes to the stress test.
- **Buildings.** A plot becomes a `buildings` entry in the chunk that holds its centre:
  `{ "id": "p123", "kind": "city_block", "model": "res://assets/models/city/block_t07.glb", "pos": [cx, 0, cz], "yaw": yaw, "width": frontage, "depth": depth, "floors": storeys, "ground_floor": {...}, "syndicate_id": "" }`.
  Special places become their own kinds; `police_station` keeps its kind and moves out of `chunk_0_0`.
- **Roads.** `district.json` holds all roads globally today, and `RoadMeshBuilder` merges them into one mesh. At 700 x 600 m that mesh is never culled. Proposal: a converter cuts the street polylines at chunk borders into a per-chunk `roads` list, with junctions built in the chunk that holds the junction centre. The minimap gets the global list.
- **Props.** Street parking, trees, lamps, bus stops and litter get scattered per chunk from the street attributes (parking side, trees, median) and the areas (lots, quay).
- **The converter** (built): `art_src/city/to_chunks.py` writes a **new** district, `data/city_v1/`, next to today's `data/rosengard/` (which stays the default).

## Known limits of this pass
- A block side can lose up to about 14 m at a corner or the far end, where no whole plot fits. These read as gateways into the courtyards. A later pass could add filler or corner pieces.
- Courtyards are empty apart from parking lots. Bins, sheds and playgrounds come later as props.
- Sizes for the police station, the Kvist yard, the bus terminal, the supermarket, the petrol station, the football pitch and the harbour buildings are my guesses. Production buildings use the sizes from the decisions file.

## Open questions for the user
1. **Frontage and Tripo types.** Plots run from 14 to 44 m wide (mean about 25). Should the 20 types come in width classes (for example 7 narrow, 7 medium, 6 wide) so models are never stretched? Or should a model be stretched or repeated along the frontage?
2. **Towers.** Are the towers their own Tripo types (2 of the 20), or taller versions of the block types?
3. **Estate slabs.** Should the estate slabs be Tripo designs too (their own set), or come from the 20 city types?
4. **Police station.** It moves to a 30 x 20 m plot on the boulevard; today's building sits inside it. Is that OK, and what goes on its old spot at (13, 33)?
5. **Map edge.** Should edge streets run round the whole city? And what is beyond them: walls of buildings, water, a skyline backdrop?
6. **Ground floors.** The gym, clinic and estate agent are ground-floor units, and so is tramadol store 2. Should any of them be standalone buildings instead?
7. **Distances.** Walking across the map takes about 3 minutes running, and the estate to the harbour about 2.5 minutes. Does that feel right, or should the harbour sit closer (or the map be a bit smaller)?

## Game data: `data/city_v1/` (to_chunks.py)
`python art_src/city/to_chunks.py` (about 5 seconds, numpy) reads `layout_v1.json` and today's `data/rosengard/`, writes `data/city_v1/district.json` and 208 chunk files `data/city_v1/chunks/chunk_X_Z.json` (`n` for minus), and prints its own checks (`CITY_SUMMARY`). Never edit the output by hand: change the layout or the converter and run it again.

### Launching it
- Today's Rosengård stays the default. The city loads only when asked:
  - command line: `godot --path . -- --world=city_v1` (any `res://data/<name>/district.json` works the same way);
  - or the project setting `slask/world/district = "city_v1"` (not set in `project.godot`; add it locally to play the city from the editor).
- Every PC of a co-op game must start with the same district (the host does not send it yet).
- Checks: `godot --headless --path . --script res://tests/layout/check_layout.gd -- --world=city_v1`; for overlapping surfaces `godot --headless --path . res://tests/layout/dump_world.tscn -- FILE --world=city_v1 --all` then `python tests/layout/check_overlaps.py --world FILE` (`--all` builds every chunk, `--again` also prints the build times of a second, warm build per job kind).

### Format (today's, extended)
- **district.json**: today's keys (spawns, probes, outdoor stations, vehicles, HUD texts, benchmark stops are copied unchanged) plus
  - `stream_roads: true`: roads are built per chunk (below), not as one mesh;
  - `police_station: {pos, cell, desk, out}`: the moved station's cell, desk and door (`data/police.json` holds today's);
  - `warm_chunks`: chunks built once at start because their first build is slow (the police station);
  - `areas`: the square, the quay and the water (not drawn yet);
  - `roads`: every street as a centre line, with the layout's `sidewalk`, `parking`, `median`, `trees`, `role` (the road builder reads `width`, `kerbs`, `slush`, `center_dash`). Today's four roads are copied unchanged.
- **Roads cut per chunk**: the street centre lines stay in one list (junctions are found from all of them), and the game cuts what it builds at the chunk borders: `RoadMeshBuilder.plan_network` (once at load, about 70 ms) says which pieces of road and which junctions each chunk builds; a chunk builds its asphalt and kerbs in one step and its slush ridges in steps of about 20 m. No road mesh is larger than a chunk.
  - The converter cuts streets where they cross or share a bend point (so the builder makes a junction there), drops pieces shorter than 1 m, moves an end that meets a street onto that street's rounded centre line, and moves an estate lane that joins close to another street's end onto that end (two junctions that close overlap).
- **Chunks**: `buildings`, `props`, `grass_patches`, `ground_cutouts` as today, plus `footpaths` (the layout's paths, passages and alleys, cut at chunk borders) and `parking` (lots with stalls and polygon). Neither is drawn yet: the ground is paved everywhere; grass leaves the paths open.
- **Buildings**:
  - plots: `{"id": "p123", "kind": "city_block", "model": "res://assets/models/city/block_tNN.glb", "type": NN, "pos", "yaw", "width", "depth", "floors", "frontage", "ground_floor", "tower", "corner", "block", "tint", "balconies": false, "syndicate_id": ""}`. `width` and `depth` are the layout's minus 0.2 m (touching plots would share walls and overlap by slivers);
  - estate slabs: `kind: city_block` without `model`, `look: "estate_slab"`;
  - special places (standalone, harbour, the new estate places): `kind: city_special`, `model: res://assets/models/city/<id>.glb`, `label`, `category`;
  - today's buildings and props: copied unchanged (same ids and positions: Vesuvio, the boiler house, Block 4 and its laundry, the kiosk, the slabs), **except the police station**: same id, building and station (`police_desk`), moved to (129.5, -91) on the boulevard plot, door to the boulevard; its old spot at (13, 33) is left open.
- **Props**: today's, plus sodium lamps every 32 m along the new streets (both sides on the boulevard, main streets and the avenue, facing the road), and bare trees on tree-lined streets. Grass on the parks, the allotments and the pitch, minus paths, roads and buildings.

### Real and placeholder
| Thing | State |
|---|---|
| Street layout, kerbs, junctions, slush | real (script-built like today's) |
| City blocks | **placeholder box** of the plot (footprint x storeys, a tint per type, walls only, the ground storey a separate mesh for cutaways) until `assets/models/city/block_tNN.glb` exists; then the model, fitted to the footprint along the street and in depth, keeping its own height (taste call). Switches by itself at the next start: no converter run needed. The model's street front must face Godot -Z (Blender +Y) |
| Special places | placeholder boxes until `assets/models/city/<id>.glb` exists (same rule) |
| Estate slabs | placeholder boxes (open question 3) |
| Today's block, the police station | real, today's builders |
| Footpaths, parking lots, square, quay, water, boulevard median | data only, not drawn (ground is paving; water is walkable) |
| Ground-floor shops, signs, windows | not drawn |
| Lamps and trees | real props |

### Checks (seed 20261202)
- `to_chunks.py`: 332 buildings (290 plots, 15 estate slabs, 18 special places, 9 of today's), 0 overlaps, every building and all 15 stations reachable on foot from the spawn (1 m grid; buildings and water block), 121 road pieces, 337 lamps, 29 trees.
- `check_layout.gd --world=city_v1`: 0 failures (332 buildings, 436 props). `check_overlaps.py` on all 208 chunks: 0.
- Chunks: 208 (x -3..12, z -3..9), 164 with buildings, at most 5 per chunk. Load radius 2, unload 3 (unchanged).
- Build steps (headless, second build, while Blender was baking): means ground 0.1 ms, roads 3.0, slush 1.7, building 0.15, prop 0.1 ms; a handful of the ~3,000 steps went over 8 ms, a different one each run (noise of a busy PC). The first police station build is about 40 ms, hence `warm_chunks`. The real numbers come from the stress test.
- Two layout changes for clean junctions (taste calls): the avenue is 11 m wide instead of 14 (sidewalks wider to keep the building line), and its north end meets the main street 26 m short of the square's corner, bent to about 64 degrees.

## Update, night of 2-3 December (part 2, city helper)
- The host now sends its district to everyone (`NetworkManager._rpc_load_world(world_name)`, `scripts/world/district.gd`); a guest without that district leaves with a message. Late joiners and rejoiners get it too.
- The police station is read from the district (`PoliceRules.station()`); the old swap in `rosengard_world.gd` is gone.
- Walk map: `data/city_v1/walk.json`, baked by `tests/tools/bake_walk.tscn -- --world=city_v1` (about 6 s); officers and neighbours walk the whole city; every order spot, the police door and every economy station is reachable.
- Footpaths, passages, alleys, parking, the square and the quay are drawn (`scripts/world/ground_overlays.gd`); the water is cut out, has quay walls and blocks people and cars.
- Traffic (`scripts/world/traffic.gd`, `scripts/vehicles/`, `data/city_v1/traffic.json`), parked cars, mopeds and bikes to steal (`data/city_v1/parked.json`), the economy's 22 stations (`scripts/world/economy_places.gd`, positions in `data/economy.json` as `pos_city_v1`).
- Check: `tests/layout/check_city.tscn -- --world=city_v1` (in the full `run_all.py`).
- Still placeholder: city buildings are boxes until the baked models are imported; the bicycle is built from boxes; no horn or alarm sound yet.

## Update, night of 3 December (night plan 4, city-models helper): the baked models in the city
- **Types by width** (`layout_v1.py`, `fit_models`, run last with its own random stream so streets, plots, estate and harbour stay as they were): every plot gets a block type whose model fits it, X scale 0.8-1.25 and Z scale 0.8-1.25 (`MODEL_SIZE` holds the 20 model sizes, measured by `glb_facts.py`). Towers take only the tower models (10, 11, 12) and the tower models only stand on towers; the corner models (6, 7, 8) only on true corners (a touching plot turned 45-135 degrees; the old `corner` flag was true for 260 of 290 plots and now holds the true-corner flag); no two touching plots share a type; the least-used type wins, then the one nearest scale 1.
  - Six narrow plots (14-16 m) merged with their neighbour on the same side: 290 plots became 284.
  - Tower plots widened to 22 m and deepened to 18 m where the block allows (6 of 8); p063 is 20 x 16.5, p214 22 x 15.9, p004 22 x 14.5.
  - Seven plots fit no type and take the closest: six lone narrow plots on short sides or bends (14.0-14.7 m, no neighbour to merge) take type 8 at X 0.78-0.82; tower p004 takes type 11 at Z 0.75.
  - Result: 15-18 of each block type, 12 of the two widest (9 and 16), 2-3 of each tower type; nearest two of the same type 27 m apart; 0 touching twins.
- **Fitting** (`BuildingAssembler._build_city_block`): `fit` (blocks, most places) scales X to the plot frontage and Z to its depth within 0.75-1.3 (`FIT_SCALE`), never Y; the street front stays on the plot's front when the depth cannot be reached. `place` keeps a model at `model_scale` on all three axes, its front on the footprint's front, centred, with a collider of its own size (the Kvist yard, weed M, tram lockup, car wash, amph L, and the chop shop = `warehouse_wc` at 0.8). The special places map to their models in `to_chunks.py` (`SPECIAL_MODELS`).
- **Shopfronts**: the ten ground-floor places with a module (`SHOPFRONTS`) get `front_module` on their plot: the `shop_*.glb`, its back plane 3 cm in front of the block's ground-storey wall. The wall is measured per model by `glb_facts.py` (`front_hit_p25_z`: rays at 1.2-2.8 m across the middle of the front; the walls stand 1.5-4.5 m behind the models' bounding boxes because of balconies and snow aprons). Collider 1 m deep. The clinic (33 m plot, 22 m model) and tramadol store 2 (27 m plot, 7.5 m model) stay ground-floor units with the estate-agent front and the pawn front. The gym's plot (16.1 x 13.3) fits `gym.glb` (16 x 13.8), so the gym stands there as its own building instead of a block.
- **The quay**: `quay.glb` stands in the water against the quay wall, its fender edge to the open water, its deck (5.25 m above the model's base) 6 cm above the paving; no collider (the water's edge stops people). The water now runs to the end of the last chunk (x 624), so no paving shows beyond it.
- `glb_facts.py` writes `model_facts.json` (sizes, walls, triangles of every city model); `to_chunks.py` reads it and prints `CITY station spot ...`: the spot 1.2 m in front of each shopfront for `data/economy.json` (`pos_city_v1`).
- Checks: `layout_v1.py` 0 overlaps, 284/284 plots on a street; `to_chunks.py` 0 failures, 15/15 stations reachable; `check_layout --world=city_v1` 0; `check_overlaps` on all 208 chunks 0; walk map re-baked (`bake_walk --check` 0); `check_city` 0.
- Look and load: `tests/tools/stress_city.tscn -- --world=city_v1 [--look]`; pictures in `docs/lookdev/city_v1/`, numbers in `docs/STRESS_TEST.md` ("City v1").
