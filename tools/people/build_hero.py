"""Named people (Kim, Zoran): a generated model becomes a game model.
blender -b --factory-startup -P art_src/people/build_hero.py -- kim        (or zoran)

Reads  source_art/heroes/<name>.glb (about 1 M triangles, not in git) and, for Kim, source_art/kim_pilot/mixamo/*.fbx.
Writes assets/models/people/hero_<name>.glb: 8,000 triangles, one surface, 1K albedo / ORM / normal, a skeleton with
Mixamo bone names, and the animations of people_anims.glb moved onto it (Mixamo clips replace some of them).

Blender space: faces -y, z up, metres, feet on z = 0."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hero_rig import BONES, Retarget, new_objects  # noqa: E402  (shared with hero_fingers.py and hero_clips.py)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "source_art", "heroes")
MIX = os.path.join(ROOT, "source_art", "kim_pilot", "mixamo")
OUT = os.path.join(ROOT, "assets", "models", "people")
TRIS, HEAD_TRIS, HAND_TRIS = 8000, 2100, 800

# joints: left side only, the right is mirrored. (x, z); y comes from the mesh unless given.
HEROES = {
    "kim": {
        "height": 1.80, "head_z": 1.52, "head_x": .16, "hand_x": .455,
        "spine": {"Hips": .98, "Spine": 1.07, "Spine1": 1.19, "Spine2": 1.31, "Neck": 1.49, "Head": 1.58}, "spine_y": .02,
        "shoulder": (.185, 1.42), "elbow_x": .355, "wrist_x": .470, "hand_len": .17,
        "hip": (.095, .93), "knee_z": .50,
        "skirt": {"z": (.50, 1.02), "leg_r": .098, "leg_x": (.14, .095), "share": .62},
        "clips": None, "mixamo": {"walk-loop": "Standard Walk"},
    },
    "zoran": {
        "height": 1.70, "head_z": 1.38, "head_x": .19, "hand_x": .50,
        "spine": {"Hips": .87, "Spine": .95, "Spine1": 1.06, "Spine2": 1.17, "Neck": 1.36, "Head": 1.44}, "spine_y": .05,
        "shoulder": (.225, 1.29), "elbow_x": .385, "wrist_x": .505, "hand_len": .15,
        "hip": (.115, .81), "knee_z": .43,
        "skirt": {"z": (.66, .95), "leg_r": .145, "leg_x": (.15, .13), "share": .35},
        "clips": ["idle-loop", "idle_cold-loop", "look_around-loop", "lean_wall-loop", "arms_crossed-loop", "talk-loop", "argue-loop",
                  "smoke-loop", "walk_old-loop", "walk-loop", "sit_chair-loop", "sit_bench-loop", "hand_over", "receive", "nod", "shake_head",
                  "shrug", "point", "wave", "drink", "eat_pizza-loop"],
        "mixamo": {},
    },
    # Night of 2 December 2026, from Tripo (docs/NIGHT_PLAN_3_2026-12-02.md); joints read off .tools/night3/measure_hero.py
    "gunvor": {
        "height": 1.58, "head_z": 1.20, "head_x": .20, "hand_x": .50,
        "spine": {"Hips": .62, "Spine": .72, "Spine1": .84, "Spine2": .96, "Neck": 1.15, "Head": 1.22}, "spine_y": .0,
        "shoulder": (.18, 1.08), "elbow_x": .33, "wrist_x": .50, "hand_len": .12,
        "hip": (.09, .60), "knee_z": .27,
        "skirt": {"z": (.33, .66), "leg_r": .08, "leg_x": (.10, .09), "share": .6},
        "clips": None, "mixamo": {"walk-loop": "Standard Walk"},
    },
    "officer": {
        "height": 1.82, "head_z": 1.55, "head_x": .13, "hand_x": .62,
        "spine": {"Hips": .98, "Spine": 1.07, "Spine1": 1.20, "Spine2": 1.33, "Neck": 1.52, "Head": 1.60}, "spine_y": .01,
        "shoulder": (.20, 1.44), "elbow_x": .40, "wrist_x": .62, "hand_len": .17,
        "hip": (.10, .95), "knee_z": .50,
        "skirt": {"z": (.0, .001), "leg_r": .1, "leg_x": (.1, .1), "share": 0.0},
        "clips": None, "mixamo": {"walk-loop": "Standard Walk"},
    },
    "ek": {
        "height": 1.70, "head_z": 1.48, "head_x": .14, "hand_x": .44,
        "spine": {"Hips": .90, "Spine": .99, "Spine1": 1.10, "Spine2": 1.22, "Neck": 1.42, "Head": 1.50}, "spine_y": -.03,
        "shoulder": (.17, 1.40), "elbow_x": .29, "wrist_x": .44, "hand_len": .14,
        "hip": (.09, .88), "knee_z": .48,
        "skirt": {"z": (.62, .95), "leg_r": .09, "leg_x": (.13, .10), "share": .35},
        "clips": None, "mixamo": {"walk-loop": "Standard Walk"},
    },
    "gittan": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.66, "head_z": 1.428, "head_x": 0.22, "hand_x": 9.0,
        "spine": {"Hips": 0.905, "Spine": 0.988, "Spine1": 1.099, "Spine2": 1.208, "Neck": 1.4, "Head": 1.483}, "spine_y": -0.019,
        "shoulder": (0.18, 1.27), "elbow_x": 0.3, "wrist_x": 0.37, "hand_len": 0.13, "elbow": (0.3, 1.0), "wrist": (0.37, 0.79),
        "hip": (0.088, 0.858), "knee_z": 0.461,
        "skirt": {"z": (0.411, 0.935), "leg_r": 0.083, "leg_x": (0.128, 0.088), "share": 0.5},
        "hand_c": (0.391, 0.728), "hand_r": 0.098,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "dino": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.8, "head_z": 1.615, "head_x": 0.15, "hand_x": 9.0,
        "spine": {"Hips": 0.981, "Spine": 1.071, "Spine1": 1.192, "Spine2": 1.31, "Neck": 1.584, "Head": 1.674}, "spine_y": 0.015,
        "shoulder": (0.19, 1.44), "elbow_x": 0.25, "wrist_x": 0.27, "hand_len": 0.13, "elbow": (0.25, 1.15), "wrist": (0.27, 0.88),
        "hip": (0.095, 0.931), "knee_z": 0.5,
        "skirt": {"z": (0.0, 0.001), "leg_r": 0.1, "leg_x": (0.1, 0.1), "share": 0.0},
        "hand_c": (0.275, 0.815), "hand_r": 0.098,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "barber": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.76, "head_z": 1.558, "head_x": 0.19, "hand_x": 9.0,
        "spine": {"Hips": 0.959, "Spine": 1.047, "Spine1": 1.165, "Spine2": 1.281, "Neck": 1.528, "Head": 1.616}, "spine_y": 0.008,
        "shoulder": (0.2, 1.42), "elbow_x": 0.33, "wrist_x": 0.47, "hand_len": 0.12, "elbow": (0.33, 1.17), "wrist": (0.47, 0.93),
        "hip": (0.093, 0.91), "knee_z": 0.489,
        "skirt": {"z": (0.499, 0.989), "leg_r": 0.088, "leg_x": (0.133, 0.093), "share": 0.5},
        "hand_c": (0.5, 0.878), "hand_r": 0.09,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "nadia": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.65, "head_z": 1.56, "head_x": 0.13, "hand_x": 9.0,
        "spine": {"Hips": 0.899, "Spine": 0.982, "Spine1": 1.092, "Spine2": 1.201, "Neck": 1.532, "Head": 1.614}, "spine_y": 0.052,
        "shoulder": (0.16, 1.35), "elbow_x": 0.22, "wrist_x": 0.27, "hand_len": 0.12, "elbow": (0.22, 1.08), "wrist": (0.27, 0.88),
        "hip": (0.087, 0.853), "knee_z": 0.459,
        "skirt": {"z": (0.409, 0.929), "leg_r": 0.082, "leg_x": (0.127, 0.087), "share": 0.5},
        "hand_c": (0.285, 0.822), "hand_r": 0.09,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "kenta": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.75, "head_z": 1.46, "head_x": 0.23, "hand_x": 9.0,   # was 1.59 (eye level): the face below it was reduced as body and blurred (night 4 part 3)
        "spine": {"Hips": 0.954, "Spine": 1.041, "Spine1": 1.159, "Spine2": 1.274, "Neck": 1.56, "Head": 1.647}, "spine_y": -0.004,
        "shoulder": (0.2, 1.42), "elbow_x": 0.31, "wrist_x": 0.37, "hand_len": 0.13, "elbow": (0.31, 1.1), "wrist": (0.37, 0.84),
        "hip": (0.093, 0.905), "knee_z": 0.487,
        "skirt": {"z": (0.0, 0.001), "leg_r": 0.1, "leg_x": (0.1, 0.1), "share": 0.0},
        "hand_c": (0.385, 0.777), "hand_r": 0.098,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "phone_clerk": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.78, "head_z": 1.609, "head_x": 0.16, "hand_x": 9.0,
        "spine": {"Hips": 0.97, "Spine": 1.059, "Spine1": 1.178, "Spine2": 1.296, "Neck": 1.578, "Head": 1.667}, "spine_y": 0.019,
        "shoulder": (0.18, 1.43), "elbow_x": 0.29, "wrist_x": 0.43, "hand_len": 0.13, "elbow": (0.29, 1.12), "wrist": (0.43, 0.9),
        "hip": (0.094, 0.92), "knee_z": 0.495,
        "skirt": {"z": (0.705, 1.0), "leg_r": 0.089, "leg_x": (0.134, 0.094), "share": 0.5},
        "hand_c": (0.465, 0.845), "hand_r": 0.098,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "kvist_tommy": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.8, "head_z": 1.615, "head_x": 0.15, "hand_x": 9.0,
        "spine": {"Hips": 0.981, "Spine": 1.071, "Spine1": 1.192, "Spine2": 1.31, "Neck": 1.584, "Head": 1.674}, "spine_y": 0.013,
        "shoulder": (0.2, 1.45), "elbow_x": 0.31, "wrist_x": 0.33, "hand_len": 0.13, "elbow": (0.31, 1.13), "wrist": (0.33, 0.88),
        "hip": (0.095, 0.931), "knee_z": 0.5,
        "skirt": {"z": (0.73, 1.011), "leg_r": 0.09, "leg_x": (0.135, 0.095), "share": 0.5},
        "hand_c": (0.335, 0.815), "hand_r": 0.098,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "coach": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.72, "head_z": 1.526, "head_x": 0.13, "hand_x": 9.0,
        "spine": {"Hips": 0.937, "Spine": 1.023, "Spine1": 1.139, "Spine2": 1.252, "Neck": 1.497, "Head": 1.583}, "spine_y": -0.027,
        "shoulder": (0.18, 1.38), "elbow_x": 0.29, "wrist_x": 0.32, "hand_len": 0.12, "elbow": (0.29, 1.08), "wrist": (0.32, 0.86),
        "hip": (0.091, 0.889), "knee_z": 0.478,
        "skirt": {"z": (0.708, 0.967), "leg_r": 0.086, "leg_x": (0.131, 0.091), "share": 0.5},
        "hand_c": (0.328, 0.801), "hand_r": 0.09,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "grow_owner": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.78, "head_z": 1.549, "head_x": 0.24, "hand_x": 9.0,
        "spine": {"Hips": 0.97, "Spine": 1.059, "Spine1": 1.178, "Spine2": 1.296, "Neck": 1.518, "Head": 1.607}, "spine_y": 0.01,
        "shoulder": (0.18, 1.42), "elbow_x": 0.369, "wrist_x": 0.498, "hand_len": 0.13, "elbow": (0.369, 1.153), "wrist": (0.498, 0.921),
        "hip": (0.094, 0.92), "knee_z": 0.495,
        "skirt": {"z": (0.565, 1.0), "leg_r": 0.089, "leg_x": (0.134, 0.094), "share": 0.5},
        "hand_c": (0.53, 0.864), "hand_r": 0.098,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "estate_agent": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.84, "head_z": 1.661, "head_x": 0.23, "hand_x": 9.0,
        "spine": {"Hips": 1.003, "Spine": 1.095, "Spine1": 1.218, "Spine2": 1.34, "Neck": 1.63, "Head": 1.722}, "spine_y": 0.026,
        "shoulder": (0.2, 1.5), "elbow_x": 0.276, "wrist_x": 0.393, "hand_len": 0.13, "elbow": (0.276, 1.221), "wrist": (0.393, 1.014),
        "hip": (0.098, 0.951), "knee_z": 0.512,
        "skirt": {"z": (0.652, 1.033), "leg_r": 0.092, "leg_x": (0.138, 0.098), "share": 0.5},
        "hand_c": (0.425, 0.957), "hand_r": 0.098,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "jessan": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.68, "head_z": 1.484, "head_x": 0.13, "hand_x": 9.0,
        "spine": {"Hips": 0.916, "Spine": 1.0, "Spine1": 1.112, "Spine2": 1.223, "Neck": 1.455, "Head": 1.539}, "spine_y": 0.043,
        "shoulder": (0.17, 1.36), "elbow_x": 0.337, "wrist_x": 0.507, "hand_len": 0.11, "elbow": (0.337, 1.131), "wrist": (0.507, 0.979),
        "hip": (0.089, 0.869), "knee_z": 0.467,
        "skirt": {"z": (0.687, 0.946), "leg_r": 0.084, "leg_x": (0.129, 0.089), "share": 0.5},
        "hand_c": (0.548, 0.942), "hand_r": 0.083,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "hardware_clerk": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.8, "head_z": 1.605, "head_x": 0.18, "hand_x": 9.0,
        "spine": {"Hips": 0.981, "Spine": 1.071, "Spine1": 1.192, "Spine2": 1.31, "Neck": 1.574, "Head": 1.664}, "spine_y": 0.012,
        "shoulder": (0.2, 1.45), "elbow_x": 0.401, "wrist_x": 0.582, "hand_len": 0.14, "elbow": (0.401, 1.222), "wrist": (0.582, 1.05),
        "hip": (0.095, 0.931), "knee_z": 0.5,
        "skirt": {"z": (0.49, 1.011), "leg_r": 0.09, "leg_x": (0.135, 0.095), "share": 0.5},
        "hand_c": (0.633, 1.002), "hand_r": 0.105,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "kvist": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.9, "head_z": 1.672, "head_x": 0.17, "hand_x": 9.0,
        "spine": {"Hips": 1.036, "Spine": 1.131, "Spine1": 1.258, "Spine2": 1.383, "Neck": 1.64, "Head": 1.735}, "spine_y": 0.014,
        "shoulder": (0.26, 1.5), "elbow_x": 0.45, "wrist_x": 0.47, "hand_len": 0.15, "elbow": (0.45, 1.18), "wrist": (0.47, 0.92),
        "hip": (0.101, 0.982), "knee_z": 0.528,
        "skirt": {"z": (0.528, 1.066), "leg_r": 0.095, "leg_x": (0.141, 0.101), "share": 0.5},
        "hand_c": (0.476, 0.845), "hand_r": 0.112,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "chop_owner": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.82, "head_z": 1.601, "head_x": 0.14, "hand_x": 9.0,
        "spine": {"Hips": 0.992, "Spine": 1.083, "Spine1": 1.205, "Spine2": 1.325, "Neck": 1.57, "Head": 1.661}, "spine_y": -0.009,
        "shoulder": (0.22, 1.47), "elbow_x": 0.349, "wrist_x": 0.446, "hand_len": 0.14, "elbow": (0.349, 1.189), "wrist": (0.446, 0.955),
        "hip": (0.096, 0.941), "knee_z": 0.506,
        "skirt": {"z": (0.726, 1.022), "leg_r": 0.091, "leg_x": (0.136, 0.096), "share": 0.5},
        "hand_c": (0.473, 0.89), "hand_r": 0.105,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "supermarket": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.8, "head_z": 1.565, "head_x": 0.18, "hand_x": 9.0,
        "spine": {"Hips": 0.981, "Spine": 1.071, "Spine1": 1.192, "Spine2": 1.31, "Neck": 1.534, "Head": 1.624}, "spine_y": 0.04,
        "shoulder": (0.28, 1.36), "elbow_x": 0.46, "wrist_x": 0.67, "hand_len": 0.12, "elbow": (0.46, 1.235), "wrist": (0.67, 1.132),
        "hip": (0.095, 0.931), "knee_z": 0.5,
        "skirt": {"z": (0.54, 1.011), "leg_r": 0.09, "leg_x": (0.135, 0.095), "share": 0.5},
        "hand_c": (0.724, 1.106), "hand_r": 0.09,
        "hand_c_r": (0.76, 1.25), "hand_r_r": 0.14,   # the right hand and the whole price labeller above it
        "torso_x": 0.33,   # arms near level: past the vest's edge everything is arm (the forearms tore in idle, night 4)
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "foreman": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.82, "head_z": 1.656, "head_x": 0.15, "hand_x": 9.0,
        "spine": {"Hips": 0.992, "Spine": 1.083, "Spine1": 1.205, "Spine2": 1.325, "Neck": 1.625, "Head": 1.716}, "spine_y": 0.008,
        "shoulder": (0.22, 1.44), "elbow_x": 0.433, "wrist_x": 0.613, "hand_len": 0.14, "elbow": (0.433, 1.214), "wrist": (0.613, 1.035),
        "hip": (0.096, 0.941), "knee_z": 0.506,
        "skirt": {"z": (0.746, 1.022), "leg_r": 0.091, "leg_x": (0.136, 0.096), "share": 0.5},
        "hand_c": (0.663, 0.986), "hand_r": 0.105,
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "pawnbroker": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.76, "head_z": 1.568, "head_x": 0.17, "hand_x": 9.0,
        "spine": {"Hips": 0.959, "Spine": 1.047, "Spine1": 1.165, "Spine2": 1.281, "Neck": 1.538, "Head": 1.626}, "spine_y": 0.005,
        "shoulder": (0.24, 1.42), "elbow_x": 0.442, "wrist_x": 0.607, "hand_len": 0.13, "elbow": (0.442, 1.228), "wrist": (0.607, 1.073),
        "hip": (0.093, 0.91), "knee_z": 0.489,
        "skirt": {"z": (0.559, 0.989), "leg_r": 0.088, "leg_x": (0.133, 0.093), "share": 0.5},
        "hand_c": (0.654, 1.028), "hand_r": 0.12,   # was 0.098: a right-thumb vertex outside it was weighted to the hips (a blade, night 4)
        "torso_x": 0.34, "elbow_blend": 0.06,   # the thick suede sleeves folded into flaps at the elbow: arm weights by position
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
    "petrol_clerk": {   # version 1 cast (night 4 part 2); joints read off the original, arms by eye
        "height": 1.67, "head_z": 1.506, "head_x": 0.13, "hand_x": 9.0,
        "spine": {"Hips": 0.91, "Spine": 0.994, "Spine1": 1.106, "Spine2": 1.216, "Neck": 1.478, "Head": 1.561}, "spine_y": -0.005,
        "shoulder": (0.18, 1.37), "elbow_x": 0.384, "wrist_x": 0.579, "hand_len": 0.11, "elbow": (0.384, 1.214), "wrist": (0.579, 1.137),
        "hip": (0.089, 0.863), "knee_z": 0.464,
        "skirt": {"z": (0.584, 0.94), "leg_r": 0.083, "leg_x": (0.129, 0.089), "share": 0.5},
        "hand_c": (0.63, 1.117), "hand_r": 0.083,
        # the right arm holds the cup up, 13 cm higher at the wrist: its own joints (mirrored ones tore it, night 4)
        "elbow_r": (0.37, 1.23), "wrist_r": (0.553, 1.254), "hand_c_r": (0.615, 1.28), "hand_r_r": 0.10,
        "torso_x": 0.23, "elbow_blend": 0.05,   # arms near level: both sleeves stayed behind as wings (night 4 part 3)
        "clips": ["idle-loop", "talk-loop", "argue-loop", "arms_crossed-loop", "look_around-loop", "nod", "shake_head", "shrug", "point", "wave", "hand_over", "receive", "walk-loop"], "mixamo": {},
    },
}
NAME = sys.argv[sys.argv.index("--") + 1]
C = HEROES[NAME]
sc = None


def only(*obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]


def mode(m):
    bpy.ops.object.mode_set(mode=m)


def sm(a, b, x):
    t = max(0, min(1, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def is_head(c):
    return c.z > C["head_z"] and abs(c.x) < C["head_x"]


def side(key, sg):
    """A joint value for one side: "<key>_r" for the right side when the right arm differs (Malin's cup), else the left's."""
    return C[key + "_r"] if sg < 0 and key + "_r" in C else C[key]


def is_hand(c):
    if "hand_c" in C:                      # arms hanging down: the hand is a ball round its middle (the thigh is just as far out)
        sg = 1 if c.x >= 0 else -1
        hc = side("hand_c", sg)
        return math.hypot(abs(c.x) - hc[0], c.z - hc[1]) < side("hand_r", sg)
    return abs(c.x) > C["hand_x"] and c.z < C["shoulder"][1] - .25


# ---------------------------------------------------------------- mesh
def load_high():
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, NAME + ".glb"))
    hi = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    mw = hi.matrix_world.copy(); hi.parent = None; hi.matrix_world = mw
    for o in list(bpy.data.objects):
        if o != hi:
            bpy.data.objects.remove(o)
    only(hi)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = hi.data
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]
    turn = Matrix.Rotation(-math.pi / 2, 4, 'Z') if max(xs) - min(xs) < max(ys) - min(ys) else Matrix.Identity(4)   # Tripo faces +x
    me.transform(turn)
    zs = [v.co.z for v in me.vertices]
    s = C["height"] / (max(zs) - min(zs))
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]
    off = Vector((-(max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2, -min(zs)))
    me.transform(Matrix.Scale(s, 4) @ Matrix.Translation(off))
    me.update()
    return hi


def region(ob, f, target):
    """Reduces the faces where f is true to about target; everything else is locked."""
    n = sum(f(p.center) for p in ob.data.polygons); tot = len(ob.data.polygons)
    if n <= target:
        return
    ob.vertex_groups.clear(); vg = ob.vertex_groups.new(name="keep")
    vg.add([v.index for v in ob.data.vertices if not f(v.co)], 1.0, 'REPLACE')
    only(ob)
    m = ob.modifiers.new("d", 'DECIMATE'); m.vertex_group = "keep"; m.invert_vertex_group = True; m.vertex_group_factor = 1.0
    m.use_collapse_triangulate = True; m.ratio = (tot - n + target) / tot
    bpy.ops.object.modifier_apply(modifier="d")


def make_low(hi):
    lo = hi.copy(); lo.data = hi.data.copy(); lo.name = "Body"; sc.collection.objects.link(lo)
    bm = bmesh.new(); bm.from_mesh(lo.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(lo.data); bm.free()
    only(lo)
    m = lo.modifiers.new("d", 'DECIMATE'); m.ratio = 25000 / len(lo.data.polygons); m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")
    region(lo, is_head, HEAD_TRIS)
    region(lo, is_hand, HAND_TRIS)
    rest = sum(is_head(p.center) or is_hand(p.center) for p in lo.data.polygons)
    region(lo, lambda c: not is_head(c) and not is_hand(c), TRIS - rest)
    lo.vertex_groups.clear()
    for p in lo.data.polygons:
        p.use_smooth = True
    print("LOW", len(lo.data.polygons), "head", sum(is_head(p.center) for p in lo.data.polygons), "hands", sum(is_hand(p.center) for p in lo.data.polygons))
    return lo


def unwrap(lo):
    while lo.data.uv_layers:
        lo.data.uv_layers.remove(lo.data.uv_layers[0])
    lo.data.uv_layers.new(name="UVMap")
    heads = [is_head(p.center) and math.hypot(p.center.x, p.center.y) < .2 for p in lo.data.polygons]
    for flag in (True, False):
        for p, hh in zip(lo.data.polygons, heads):
            p.select = hh == flag
        mode('EDIT'); bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0, area_weight=.3); mode('OBJECT')
    mode('EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale(); mode('OBJECT')
    u = lo.data.uv_layers[0].data
    for p, hh in zip(lo.data.polygons, heads):
        if hh:
            for li in p.loop_indices:
                u[li].uv = u[li].uv * 2.0
    mode('EDIT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(margin=.004, rotate=True); mode('OBJECT')


def bake(hi, lo):
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.cycles.device = 'CPU'
    hm = hi.data.materials[0]; hn = hm.node_tree.nodes
    bs = next(n for n in hn if n.type == 'BSDF_PRINCIPLED'); out = next(n for n in hn if n.type == 'OUTPUT_MATERIAL')
    mat = bpy.data.materials.new("Hero_" + NAME); mat.use_nodes = True; nt = mat.node_tree
    lo.data.materials.clear(); lo.data.materials.append(mat)
    im = {}
    for k, cs in (("albedo", "sRGB"), ("rough", "Non-Color"), ("normal", "Non-Color")):
        im[k] = bpy.data.images.new("hero_%s_%s" % (NAME, k), 2048, 2048); im[k].colorspace_settings.name = cs
    tex = nt.nodes.new('ShaderNodeTexImage')

    def run(k, typ):
        tex.image = im[k]; nt.nodes.active = tex
        only(hi, lo)
        bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=.012, max_ray_distance=.03, margin=12)

    def emit(sock):
        e = hn.new('ShaderNodeEmission')
        if bs.inputs[sock].is_linked:
            hm.node_tree.links.new(bs.inputs[sock].links[0].from_socket, e.inputs[0])
        hm.node_tree.links.new(e.outputs[0], out.inputs[0])

    emit('Base Color'); run("albedo", 'EMIT')
    emit('Roughness'); run("rough", 'EMIT')
    hm.node_tree.links.new(bs.outputs[0], out.inputs[0]); run("normal", 'NORMAL')
    for i in im.values():
        i.scale(1024, 1024); i.pack()
    L = nt.links; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tex.image = im["albedo"]; L.new(tex.outputs[0], b.inputs['Base Color'])
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = im["rough"]
    sep = nt.nodes.new('ShaderNodeSeparateColor'); L.new(t.outputs[0], sep.inputs[0]); L.new(sep.outputs[1], b.inputs['Roughness'])
    b.inputs['Metallic'].default_value = 0
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = im["normal"]
    nm = nt.nodes.new('ShaderNodeNormalMap'); L.new(t.outputs[0], nm.inputs['Color']); L.new(nm.outputs[0], b.inputs['Normal'])
    bpy.data.objects.remove(hi)


# ---------------------------------------------------------------- skeleton
# BONES (and FINGERS, which hero_fingers.py adds later) are in hero_rig.py


def make_rig(lo):
    pts = [v.co.copy() for v in lo.data.vertices]

    def cen(f):
        p = [v for v in pts if f(v)]
        return sum(p, Vector()) / len(p)

    y0 = C["spine_y"]
    J = {n: (0, y0, z) for n, z in C["spine"].items()}
    J['HeadTop_End'] = (0, y0, C["height"])
    sx, sz = C["shoulder"]
    def at(xz, sg):
        """A joint given as (x, z) on the left side; y is the middle of the mesh there (arms that hang down)."""
        x, z = xz[0] * sg, xz[1]
        near = [v.y for v in pts if abs(v.x - x) < .025 and abs(v.z - z) < .025]
        near.sort()
        return Vector((x, near[len(near) // 2] if near else y0, z))

    for sd, sg in (('Left', 1), ('Right', -1)):
        if "elbow" in C:                   # measured as points: an arm that hangs down cannot be found by its x alone
            e, w = at(side("elbow", sg), sg), at(side("wrist", sg), sg)
            if "hand_c" in C:              # the wrist's depth from the hand itself (a wide cuff or a coat beside it pulls it back)
                hc, hr = side("hand_c", sg), side("hand_r", sg)
                hy = [v.y for v in pts if math.hypot(v.x * sg - hc[0], v.z - hc[1]) < hr * .6]
                if hy:
                    w.y = (min(hy) + max(hy)) / 2
        else:
            e = cen(lambda v: abs(v.x * sg - C["elbow_x"]) < .02 and sz - .6 < v.z < sz)
            w = cen(lambda v: abs(v.x * sg - C["wrist_x"]) < .02 and sz - .6 < v.z < sz)
        a = cen(lambda v: v.x * sg > 0 and abs(v.z - .12) < .03)
        k = cen(lambda v: v.x * sg > 0 and abs(v.z - (C["knee_z"] - .03)) < .03)
        J[sd + 'Shoulder'] = (sg * .04, y0, sz + .03); J[sd + 'Arm'] = (sg * sx, y0, sz)
        J[sd + 'ForeArm'] = tuple(e); J[sd + 'Hand'] = tuple(w); J[sd + 'HandEnd'] = tuple(w + (w - e).normalized() * C["hand_len"])
        J[sd + 'UpLeg'] = (sg * C["hip"][0], y0, C["hip"][1]); J[sd + 'Leg'] = (k.x, k.y - .01, C["knee_z"]); J[sd + 'Foot'] = (a.x, a.y + .01, .09)
        J[sd + 'ToeBase'] = (a.x + sg * .01, a.y - .11, .03); J[sd + 'ToeEnd'] = (a.x + sg * .015, a.y - .18, .03)
    ad = bpy.data.armatures.new("HeroRig"); arm = bpy.data.objects.new("HeroRig", ad); sc.collection.objects.link(arm)
    only(arm); mode('EDIT')
    for n, t_, p in BONES:
        b = ad.edit_bones.new(n); b.head = J[n]; b.tail = J[t_]
        if p:
            b.parent = ad.edit_bones[p]
    mode('OBJECT')
    only(lo, arm)
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    print("unweighted", sum(1 for v in lo.data.vertices if not v.groups), {k: tuple(round(c, 2) for c in v) for k, v in J.items() if k.startswith('Left')})
    fix_weights(lo, J)
    return arm


def fix_weights(lo, J):
    """Heat weights bleed between the sleeve and the coat beside it, and tie coat skirts to the shins."""
    names = {x.index: x.name for x in lo.vertex_groups}
    sx, sz = C["shoulder"]
    slopes = {sg: (abs(J[sd + 'Hand'][0]) - sx) / (sz - J[sd + 'Hand'][2]) for sd, sg in (('Left', 1), ('Right', -1))}

    def line(z, x=1.0):
        """How far out the sleeve's inner edge is at height z, on the side of x (each arm its own when they differ)."""
        return sx + (sz - z) * slopes[1 if x >= 0 else -1]

    def put(v, W):
        for x in lo.vertex_groups:
            x.remove([v.index])
        for n, w in W.items():
            if w > .003:
                lo.vertex_groups[n].add([v.index], w, 'REPLACE')

    for v in lo.data.vertices:
        z = v.co.z
        if z >= sz - .06 or ("hand_c" in C and is_hand(v.co)):   # the hand below the wrist is never torso (a thumb was)
            continue
        k = max(0, min(1, (line(z, v.co.x) - abs(v.co.x) - .105) / .035)) * max(0, min(1, (sz - .06 - z) / .10))   # 1 = torso, 0 = sleeve
        W = {names[q.group]: q.weight for q in v.groups}
        arms = {n: w for n, w in W.items() if any(x in n for x in ('Arm', 'Hand', 'Shoulder'))}
        if "torso_x" in C:                 # arms held out (Göran): below the shoulder-wrist line is air, not torso, past the body's edge
            k *= max(0, min(1, (C["torso_x"] - abs(v.co.x)) / .04))
            if abs(v.co.x) > C["torso_x"] + .04 and z > C["hip"][1]:
                # out there it is all arm, and heat weights split a short fat arm badly at the elbow (the forearm's skin
                # stayed with the upper arm in talk): weights by where the point lies along shoulder, elbow, wrist
                sd = 'Left' if v.co.x > 0 else 'Right'
                S, E, Wr = Vector(J[sd + 'Arm']), Vector(J[sd + 'ForeArm']), Vector(J[sd + 'Hand'])
                eb = C.get("elbow_blend", .035)
                fore = sm(-eb, eb, (v.co - E).dot((E - S).normalized()))
                hand = sm(-.02, .02, (v.co - Wr).dot((Wr - E).normalized()))
                put(v, {sd + 'Arm': 1 - fore, sd + 'ForeArm': fore * (1 - hand), sd + 'Hand': fore * hand})
                continue
        if k <= 0 or not arms:
            continue
        freed = 0
        for n, w in arms.items():
            W[n] = w * (1 - k); freed += w * k
        rest = {n: w for n, w in W.items() if n not in arms}
        tot = sum(rest.values())
        if tot < .05:
            n = 'Spine1' if z > C["spine"]["Spine1"] - .05 else ('Spine' if z > C["spine"]["Spine"] - .05 else 'Hips')
            W[n] = W.get(n, 0) + freed
        else:
            for n, w in rest.items():
                W[n] = w + freed * w / tot
        put(v, W)
    S = C["skirt"]; z0, z1 = S["z"]; n_skirt = 0
    for v in lo.data.vertices:
        z = v.co.z
        if not (z0 < z < z1) or abs(v.co.x) > min(.40, line(z, v.co.x) - .115):
            continue
        sg = 1 if v.co.x > 0 else -1
        t = (z - z0) / (z1 - z0)
        lx = S["leg_x"][0] + (S["leg_x"][1] - S["leg_x"][0]) * t
        if math.hypot(v.co.x - sg * lx, v.co.y - C["spine_y"]) < S["leg_r"] and z < z1 - .12:
            continue   # trouser leg
        n_skirt += 1
        th = S["share"] * (1 - sm(z0 + .05, z1 - .02, z)); side = sm(-.10, .10, v.co.x)
        put(v, {'Hips': 1 - th, 'LeftUpLeg': th * side, 'RightUpLeg': th * (1 - side)})
    print("skirt verts", n_skirt)


# ---------------------------------------------------------------- animation
OLD = {'Hips': 'hips', 'Spine': 'spine', 'Spine2': 'chest', 'Neck': 'neck', 'Head': 'head'}
for a_, b_ in (('Left', 'L'), ('Right', 'R')):
    OLD.update({a_ + 'Shoulder': 'clav.' + b_, a_ + 'Arm': 'arm.' + b_, a_ + 'ForeArm': 'fore.' + b_, a_ + 'Hand': 'hand.' + b_,
                a_ + 'HandEnd': 'fingers.' + b_, a_ + 'UpLeg': 'thigh.' + b_, a_ + 'Leg': 'shin.' + b_, a_ + 'Foot': 'foot.' + b_, a_ + 'ToeBase': 'foot.' + b_})


def add_animations(arm):
    sc.render.fps = 30
    obs, acts = new_objects(lambda: bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, "people_anims.glb")))
    src = [o for o in obs if o.type == 'ARMATURE'][0]
    if src.animation_data:
        for t in list(src.animation_data.nla_tracks):
            src.animation_data.nla_tracks.remove(t)
    rt = Retarget(arm, src, OLD.get)
    done = []
    for a in acts:
        name = a.name
        for end in ("_People", "_Armature", "_" + src.name):
            name = name.removesuffix(end)
        if name in C["mixamo"] or (C["clips"] is not None and name not in C["clips"]):
            continue
        rt.run(name, a); done.append(name)
    for o in obs:
        bpy.data.objects.remove(o)
    for name, fn in C["mixamo"].items():
        obs, acts = new_objects(lambda: bpy.ops.import_scene.fbx(filepath=os.path.join(MIX, fn + ".fbx")))
        src = [o for o in obs if o.type == 'ARMATURE'][0]
        have = {b.name for b in src.data.bones}
        Retarget(arm, src, lambda n: ('mixamorig:' + n) if 'mixamorig:' + n in have else None).run(name, src.animation_data.action)
        done.append(name)
        for o in obs:
            bpy.data.objects.remove(o)
    print("CLIPS", len(done), done)
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
hi = load_high()
lo = make_low(hi)
unwrap(lo)
bake(hi, lo)
arm = make_rig(lo)
add_animations(arm)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SRC, NAME + ".blend"))
only(lo, arm)
path = os.path.join(OUT, "hero_%s.glb" % NAME)
bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_animations=True,
                          export_animation_mode='NLA_TRACKS', export_tangents=True, export_optimize_animation_size=True)
print("DONE", path, os.path.getsize(path))
