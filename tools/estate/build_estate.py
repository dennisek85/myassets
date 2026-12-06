"""Builds one .glb per estate block from the district JSON. Run after changing a block's size or floors:
blender -b --factory-startup -P art_src/estate/build_estate.py [-- building_id ...]"""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from estate_kit import Block
from worn_kit import WornBlock
from worn_estate import WornEstate

# Bay patterns, left to right seen from outside: W window, w small window, B balcony, S stairs.
DESIGN = {
    "centrum_slab_8f": {"own": "q3", "plain": 0.5, "front": "WBSBWBSBW", "back": "WwWWwWWwWWw"},
    "point_block_14f": {"own": "roof_sign", "plain": 0.82, "front": "WBSBW", "back": "WBwwBW", "sides": "WwwwwW", "render": (0.70, 0.72, 0.70), "balcony": (0.92, 0.95, 0.98)},
    "west_slab_4f": {"own": "burnt", "plain": 0.4, "front": "WBSBW", "back": "WwwWwW", "render": (0.85, 0.70, 0.46), "balcony": (1.05, 0.93, 0.74)},
    "south_slab_3f": {"own": "star_roof", "plain": 0.4, "front": "WBwBwBW", "back": "wWSWwWSWw", "render": (0.60, 0.68, 0.62), "balcony": (0.90, 0.98, 0.92)},
    # worn: run-down and lived in (worn_kit.py). fate: (front, left edge of the bay, storey) -> what happened to the window
    "block4_slab_4f": {"worn": True, "front": [("W", 4.0), ("S", 2.5), ("B", 4.2), ("w", 2.3)], "back": [("w", 2.2), ("W", 4.3), ("W", 4.3), ("w", 2.2)],
                       "fate": {(True, 4.2, 3): "burnt", (True, 4.2, 2): "board", (True, 4.2, 1): "tv", (True, -6.5, 3): "grow", (True, -6.5, 2): "lit", (True, -6.5, 1): "sheet"}},
}
only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for path in glob.glob(os.path.join(HERE, "..", "..", "data", "rosengard", "chunks", "*.json")):
    for spec in json.load(open(path, encoding="utf8"))["buildings"]:
        bid = spec["id"]
        if bid in DESIGN and (not only or bid in only):
            look = dict(DESIGN[bid])
            (WornBlock if look.pop("worn", False) else WornEstate)(spec).build(**look).export(bid)
