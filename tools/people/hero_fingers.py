"""Finger bones for a finished named person. Texture layout, paintings and every other bone stay exactly as they are.
    blender -b --factory-startup -P art_src/people/hero_fingers.py -- kim
then
    blender -b --factory-startup -P art_src/people/hero_clips.py -- kim        (the motion-capture clips, now with fingers)

1. Adds a thumb and four fingers to each hand of HeroRig in source_art/heroes/<name>.blend (three bones each, Mixamo names:
   LeftHandThumb1-3, LeftHandIndex1-3, LeftHandMiddle1-3, LeftHandRing1-3, LeftHandPinky1-3, the same for Right) and weights the hand
   to them. Running it again first takes the old finger bones out, so it can be tuned and rerun.
2. Writes assets/models/people/hero_<name>.glb again from the .blend (skeleton, skin, the script-made clips), keeping the mesh
   (positions, normals, texture layout, tangents) and the paintings of the model as it was (hero_layout.py / hero_apply.py results).
   The new weights are found by position. Motion-capture clips are left out: hero_clips.py puts them back.
Run after build_hero.py (which makes no fingers) and before hero_layout.py / hero_apply.py / hero_clips.py.

Where the joints are: measured by slicing the hand across its length (fingers show as separate loops from about 11 cm past the
wrist). Coordinates are (along the hand from the wrist, across towards the little finger, out of the back of the hand), in metres,
in the left hand's own frame; the right hand is the mirror. The four points of a finger are the heads of bones 1, 2, 3 and the tip."""
import json
import math
import os
import struct
import sys

import bpy
from mathutils import Vector, kdtree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hero_rig import FINGER_NAMES  # noqa: E402  (the skeleton, shared with build_hero.py and hero_clips.py)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
HEROES = os.path.join(ROOT, "source_art", "heroes")
PEOPLE = os.path.join(ROOT, "assets", "models", "people")

JOINTS = {
    "kim": {
        "Thumb": [(.025, -.012, -.008), (.058, -.031, -.019), (.079, -.036, -.027), (.102, -.045, -.034)],
        "Index": [(.094, -.008, .011), (.117, -.009, .007), (.136, -.008, -.001), (.157, -.008, -.009)],
        "Middle": [(.096, .020, .016), (.121, .019, .013), (.141, .021, .006), (.165, .021, -.002)],
        "Ring": [(.095, .044, .014), (.119, .044, .010), (.136, .045, .004), (.153, .045, .001)],
        "Pinky": [(.092, .064, .010), (.107, .066, .004), (.117, .067, .000), (.129, .066, -.002)],
    },
    # 2 December 2026 (night): read off slices of each hand in the same frame (a slice tool redid Kim's numbers within 5 mm).
    # Knuckles 1.5 cm before the fingers part; joints at 36% and 67% of knuckle-to-tip; the thumb from where its loop shows.
    "zoran": {
        "Thumb": [(.032, -.020, -.025), (.075, -.051, -.059), (.090, -.054, -.063), (.120, -.066, -.071)],
        "Index": [(.096, -.032, -.020), (.127, -.035, -.028), (.152, -.037, -.038), (.180, -.040, -.049)],
        "Middle": [(.096, -.002, -.017), (.128, -.003, -.023), (.155, -.002, -.037), (.185, -.002, -.050)],
        "Ring": [(.096, .026, -.019), (.121, .029, -.022), (.142, .031, -.039), (.165, .031, -.052)],
        "Pinky": [(.096, .050, -.037), (.110, .052, -.042), (.122, .056, -.049), (.135, .059, -.056)],
    },
    "ek": {
        "Thumb": [(.028, -.017, -.015), (.065, -.044, -.037), (.080, -.050, -.044), (.110, -.065, -.054)],
        "Index": [(.088, -.022, -.016), (.112, -.022, -.016), (.133, -.021, -.028), (.155, -.018, -.033)],
        "Middle": [(.088, .000, -.011), (.114, -.001, -.009), (.136, .002, -.021), (.160, .004, -.029)],
        "Ring": [(.088, .023, -.017), (.111, .023, -.017), (.129, .027, -.025), (.150, .027, -.032)],
        "Pinky": [(.088, .043, -.021), (.103, .045, -.024), (.116, .046, -.029), (.130, .050, -.031)],
    },
    # Gunvor's fingers run well past the hand bone's tail (it ends at .12): short, rounded cartoon fingers
    "gunvor": {
        "Thumb": [(.032, -.023, -.014), (.075, -.058, -.033), (.085, -.062, -.039), (.110, -.072, -.051)],
        "Index": [(.140, -.034, .033), (.156, -.034, .031), (.170, -.035, .029), (.185, -.036, .030)],
        "Middle": [(.140, -.005, .036), (.160, -.006, .035), (.177, -.005, .034), (.195, -.001, .033)],
        "Ring": [(.140, .028, .040), (.156, .028, .040), (.170, .029, .039), (.185, .028, .039)],
        "Pinky": [(.140, .055, .042), (.151, .055, .042), (.160, .055, .042), (.170, .055, .042)],
    },
    # a glove: the fingers only part in the last centimetre, so they are spread evenly over the glove's width
    "officer": {
        "Thumb": [(.050, .018, .045), (.110, .039, .100), (.120, .042, .107), (.135, .045, .115)],
        "Index": [(.150, -.010, .040), (.175, -.007, .050), (.198, -.004, .060), (.225, -.003, .066)],
        "Middle": [(.150, .006, .045), (.177, .008, .055), (.200, .012, .066), (.228, .016, .075)],
        "Ring": [(.150, .020, .048), (.175, .024, .058), (.198, .030, .070), (.224, .034, .080)],
        "Pinky": [(.150, .032, .050), (.170, .036, .060), (.188, .040, .068), (.205, .044, .074)],
    },
    # v1 cast: gittan (hand slices, night 4 part 2: length 0.174 fingers part at None, knuckles 0.096, width 0.104, 16433 vertices)
    "gittan": {
        "Thumb": [(0.026, -0.074, 0.001), (0.061, -0.094, -0.009), (0.083, -0.099, -0.017), (0.108, -0.109, -0.024)],
        "Index": [(0.096, -0.064, -0.030), (0.123, -0.064, -0.031), (0.147, -0.064, -0.023), (0.167, -0.064, -0.036)],
        "Middle": [(0.096, -0.038, -0.021), (0.124, -0.038, -0.003), (0.148, -0.038, -0.017), (0.169, -0.038, -0.031)],
        "Ring": [(0.096, -0.012, 0.001), (0.124, -0.012, 0.002), (0.148, -0.012, -0.017), (0.169, -0.012, -0.030)],
        "Pinky": [(0.096, 0.014, 0.021), (0.123, 0.014, 0.004), (0.147, 0.014, -0.017), (0.167, 0.014, -0.029)],
    },
    # v1 cast: dino (hand slices, night 4 part 2: length 0.208 fingers part at 0.105, knuckles 0.090, width 0.161, 18804 vertices)
    "dino": {
        "Thumb": [(0.032, -0.040, -0.108), (0.073, -0.064, -0.118), (0.100, -0.071, -0.126), (0.129, -0.082, -0.133)],
        "Index": [(0.090, -0.024, 0.009), (0.126, -0.024, 0.005), (0.157, -0.024, 0.011), (0.186, -0.024, -0.005)],
        "Middle": [(0.090, 0.016, 0.040), (0.129, 0.016, 0.043), (0.162, 0.016, 0.018), (0.192, 0.016, -0.004)],
        "Ring": [(0.090, 0.057, -0.010), (0.132, 0.057, -0.012), (0.169, 0.057, -0.021), (0.203, 0.057, -0.087)],
        "Pinky": [(0.090, 0.097, -0.088), (0.132, 0.097, -0.083), (0.169, 0.097, -0.033), (0.203, 0.097, -0.083)],
    },
    # v1 cast: barber (hand slices, night 4 part 2: length 0.121 fingers part at 0.075, knuckles 0.060, width 0.115, 11244 vertices)
    "barber": {
        "Thumb": [(0.018, -0.041, 0.005), (0.043, -0.055, -0.005), (0.058, -0.059, -0.013), (0.075, -0.065, -0.020)],
        "Index": [(0.060, -0.029, 0.047), (0.080, -0.029, 0.043), (0.098, -0.029, 0.032), (0.111, -0.029, 0.027)],
        "Middle": [(0.060, -0.000, 0.048), (0.082, -0.000, 0.042), (0.101, -0.000, 0.029), (0.116, -0.000, 0.021)],
        "Ring": [(0.060, 0.028, 0.041), (0.077, 0.028, 0.034), (0.091, 0.028, 0.024), (0.102, 0.028, 0.018)],
        "Pinky": [(0.060, 0.057, 0.025), (0.075, 0.057, 0.022), (0.088, 0.057, 0.022), (0.096, 0.057, 0.018)],
    },
    # v1 cast: nadia (hand slices, night 4 part 2: length 0.192 fingers part at 0.06, knuckles 0.045, width 0.182, 15335 vertices)
    "nadia": {
        "Thumb": [(0.029, -0.072, -0.040), (0.067, -0.094, -0.050), (0.092, -0.100, -0.058), (0.119, -0.111, -0.065)],
        "Index": [(0.045, -0.053, -0.073), (0.070, -0.053, -0.075), (0.091, -0.053, -0.078), (0.108, -0.053, -0.083)],
        "Middle": [(0.045, -0.008, -0.003), (0.098, -0.008, -0.012), (0.143, -0.008, -0.080), (0.187, -0.008, -0.086)],
        "Ring": [(0.045, 0.038, -0.003), (0.098, 0.038, -0.009), (0.143, 0.038, -0.074), (0.187, 0.038, -0.081)],
        "Pinky": [(0.045, 0.083, -0.020), (0.098, 0.083, -0.019), (0.143, 0.083, -0.080), (0.187, 0.083, -0.086)],
    },
    # v1 cast: kenta (hand slices, night 4 part 2: length 0.208 fingers part at 0.13, knuckles 0.115, width 0.152, 17511 vertices)
    "kenta": {
        "Thumb": [(0.032, -0.044, -0.033), (0.073, -0.068, -0.043), (0.100, -0.074, -0.051), (0.129, -0.085, -0.058)],
        "Index": [(0.115, -0.028, -0.010), (0.148, -0.028, -0.024), (0.177, -0.028, -0.087), (0.203, -0.028, -0.087)],
        "Middle": [(0.115, 0.010, 0.001), (0.148, 0.010, -0.011), (0.177, 0.010, -0.085), (0.203, 0.010, -0.081)],
        "Ring": [(0.115, 0.047, 0.003), (0.148, 0.047, -0.014), (0.177, 0.047, -0.077), (0.203, 0.047, -0.076)],
        "Pinky": [(0.115, 0.085, -0.013), (0.148, 0.085, -0.032), (0.177, 0.085, -0.076), (0.203, 0.085, -0.076)],
    },
    # v1 cast: phone_clerk (hand slices, night 4 part 2: length 0.123 fingers part at None, knuckles 0.068, width 0.070, 11503 vertices)
    "phone_clerk": {
        "Thumb": [(0.019, -0.027, -0.033), (0.043, -0.041, -0.043), (0.059, -0.045, -0.051), (0.076, -0.051, -0.058)],
        "Index": [(0.068, -0.020, 0.003), (0.085, -0.020, -0.007), (0.100, -0.020, -0.017), (0.112, -0.020, -0.022)],
        "Middle": [(0.068, -0.002, -0.013), (0.087, -0.002, -0.002), (0.104, -0.002, -0.019), (0.116, -0.002, -0.024)],
        "Ring": [(0.068, 0.015, -0.008), (0.088, 0.015, -0.010), (0.105, 0.015, -0.020), (0.118, 0.015, -0.026)],
        "Pinky": [(0.068, 0.033, -0.013), (0.077, 0.033, -0.014), (0.085, 0.033, -0.016), (0.088, 0.033, -0.020)],
    },
    # v1 cast: kvist_tommy (hand slices, night 4 part 2: length 0.113 fingers part at None, knuckles 0.062, width 0.104, 11389 vertices)
    "kvist_tommy": {
        "Thumb": [(0.017, -0.036, 0.009), (0.040, -0.049, -0.001), (0.054, -0.052, -0.009), (0.070, -0.058, -0.016)],
        "Index": [(0.062, -0.025, -0.000), (0.079, -0.025, 0.004), (0.094, -0.025, -0.008), (0.104, -0.025, -0.017)],
        "Middle": [(0.062, 0.001, 0.022), (0.080, 0.001, 0.007), (0.096, 0.001, -0.003), (0.107, 0.001, -0.013)],
        "Ring": [(0.062, 0.027, 0.032), (0.080, 0.027, 0.009), (0.096, 0.027, -0.002), (0.108, 0.027, -0.014)],
        "Pinky": [(0.062, 0.054, 0.029), (0.077, 0.054, 0.011), (0.090, 0.054, 0.002), (0.099, 0.054, -0.003)],
    },
    # v1 cast: coach (hand slices, night 4 part 2: length 0.134 fingers part at None, knuckles 0.074, width 0.095, 12331 vertices)
    "coach": {
        "Thumb": [(0.020, -0.025, 0.013), (0.047, -0.040, 0.003), (0.064, -0.044, -0.005), (0.083, -0.052, -0.012)],
        "Index": [(0.074, -0.015, 0.013), (0.094, -0.015, 0.025), (0.112, -0.015, 0.012), (0.126, -0.015, 0.002)],
        "Middle": [(0.074, 0.008, 0.041), (0.095, 0.008, 0.031), (0.114, 0.008, 0.016), (0.129, 0.008, 0.005)],
        "Ring": [(0.074, 0.032, 0.041), (0.095, 0.032, 0.026), (0.113, 0.032, 0.015), (0.128, 0.032, 0.005)],
        "Pinky": [(0.074, 0.056, 0.033), (0.092, 0.056, 0.023), (0.108, 0.056, 0.015), (0.120, 0.056, 0.007)],
    },
    # v1 cast: estate_agent (hand slices, night 4 part 2: length 0.146 fingers part at None, knuckles 0.080, width 0.106, 12587 vertices)
    "estate_agent": {
        "Thumb": [(0.022, -0.057, -0.022), (0.051, -0.073, -0.032), (0.070, -0.078, -0.040), (0.090, -0.086, -0.047)],
        "Index": [(0.080, -0.046, 0.019), (0.099, -0.046, 0.010), (0.114, -0.046, -0.000), (0.126, -0.046, -0.005)],
        "Middle": [(0.080, -0.019, 0.024), (0.104, -0.019, 0.018), (0.124, -0.019, 0.002), (0.141, -0.019, -0.009)],
        "Ring": [(0.080, 0.007, 0.019), (0.100, 0.007, 0.010), (0.118, 0.007, -0.002), (0.131, 0.007, -0.012)],
        "Pinky": [(0.080, 0.034, -0.002), (0.098, 0.034, -0.008), (0.114, 0.034, -0.008), (0.125, 0.034, -0.016)],
    },
    # v1 cast: jessan (hand slices, night 4 part 2: length 0.113 fingers part at None, knuckles 0.062, width 0.170, 11192 vertices)
    "jessan": {
        "Thumb": [(0.017, -0.094, -0.029), (0.040, -0.107, -0.039), (0.054, -0.110, -0.047), (0.070, -0.117, -0.054)],
        "Index": [(0.062, -0.075, -0.009), (0.081, -0.075, -0.010), (0.096, -0.075, -0.010), (0.108, -0.075, -0.010)],
        "Middle": [(0.062, -0.032, -0.010), (0.076, -0.032, -0.011), (0.089, -0.032, -0.011), (0.097, -0.032, -0.011)],
        "Ring": [(0.062, 0.010, -0.011), (0.072, 0.010, -0.011), (0.080, 0.010, -0.012), (0.083, 0.010, -0.012)],
        "Pinky": [(0.062, 0.053, -0.009), (0.069, 0.053, -0.010), (0.074, 0.053, -0.013), (0.075, 0.053, -0.014)],
    },
    # v1 cast: hardware_clerk (hand slices, night 4 part 2: length 0.138 fingers part at 0.095, knuckles 0.080, width 0.122, 10617 vertices)
    "hardware_clerk": {
        "Thumb": [(0.021, -0.041, -0.022), (0.048, -0.056, -0.032), (0.066, -0.061, -0.040), (0.085, -0.068, -0.047)],
        "Index": [(0.080, -0.028, -0.003), (0.098, -0.028, -0.012), (0.114, -0.028, -0.026), (0.126, -0.028, -0.032)],
        "Middle": [(0.080, 0.003, 0.003), (0.101, 0.003, -0.006), (0.119, 0.003, -0.025), (0.133, 0.003, -0.033)],
        "Ring": [(0.080, 0.033, 0.004), (0.099, 0.033, -0.008), (0.115, 0.033, -0.023), (0.127, 0.033, -0.030)],
        "Pinky": [(0.080, 0.064, -0.002), (0.096, 0.064, -0.013), (0.110, 0.064, -0.024), (0.120, 0.064, -0.028)],
    },
    # v1 cast: kvist (hand slices, night 4 part 2: length 0.095 fingers part at None, knuckles 0.052, width 0.153, 8426 vertices)
    "kvist": {
        "Thumb": [(0.014, -0.070, -0.064), (0.033, -0.081, -0.074), (0.046, -0.084, -0.082), (0.059, -0.089, -0.089)],
        "Index": [(0.052, -0.053, -0.052), (0.068, -0.053, -0.052), (0.081, -0.053, -0.052), (0.090, -0.053, -0.078)],
        "Middle": [(0.052, -0.014, -0.039), (0.068, -0.014, -0.039), (0.081, -0.014, -0.051), (0.090, -0.014, -0.060)],
        "Ring": [(0.052, 0.024, -0.037), (0.067, 0.024, -0.038), (0.079, 0.024, -0.044), (0.088, 0.024, -0.052)],
        "Pinky": [(0.052, 0.063, -0.044), (0.064, 0.063, -0.048), (0.074, 0.063, -0.052), (0.080, 0.063, -0.061)],
    },
    # v1 cast: chop_owner (hand slices, night 4 part 2: length 0.147 fingers part at None, knuckles 0.081, width 0.119, 12250 vertices)
    "chop_owner": {
        "Thumb": [(0.022, -0.048, -0.014), (0.052, -0.065, -0.024), (0.070, -0.069, -0.032), (0.091, -0.077, -0.039)],
        "Index": [(0.081, -0.036, -0.017), (0.102, -0.036, -0.036), (0.121, -0.036, -0.054), (0.136, -0.036, -0.057)],
        "Middle": [(0.081, -0.006, -0.007), (0.105, -0.006, -0.026), (0.125, -0.006, -0.051), (0.142, -0.006, -0.055)],
        "Ring": [(0.081, 0.023, 0.001), (0.104, 0.023, -0.007), (0.125, 0.023, -0.045), (0.141, 0.023, -0.056)],
        "Pinky": [(0.081, 0.053, 0.006), (0.103, 0.053, -0.010), (0.122, 0.053, -0.037), (0.137, 0.053, -0.050)],
    },
    # v1 cast: grow_owner (hand slices, night 4 part 2: length 0.007 fingers part at None, knuckles 0.004, width 0.081, 748 vertices)
    "grow_owner": {
        "Thumb": [(0.019, -0.023, 0.000), (0.044, -0.037, -0.010), (0.060, -0.041, -0.018), (0.078, -0.048, -0.025)],
        "Index": [(0.069, -0.011, 0.018), (0.088, -0.011, -0.004), (0.104, -0.011, -0.018), (0.117, -0.011, -0.024)],
        "Middle": [(0.069, 0.016, 0.025), (0.089, 0.016, -0.000), (0.107, 0.016, -0.014), (0.120, 0.016, -0.022)],
        "Ring": [(0.069, 0.044, 0.030), (0.090, 0.044, 0.010), (0.107, 0.044, -0.013), (0.121, 0.044, -0.023)],
        "Pinky": [(0.069, 0.071, 0.020), (0.084, 0.071, 0.012), (0.097, 0.071, 0.005), (0.106, 0.071, -0.002)],
    },
    # v1 cast: supermarket (hand slices, night 4 part 2: length 0.120 fingers part at None, knuckles 0.066, width 0.133, 11555 vertices) (hands differ: each its own)
    "supermarket": {
        "rigid": ("Left", "Right"),   # both hands hold a tool (night 4 part 3: the fingers crushed the labeller)
        "Left": {
            "Thumb": [(0.018, -0.041, -0.008), (0.042, -0.055, -0.018), (0.057, -0.058, -0.026), (0.074, -0.065, -0.033)],
            "Index": [(0.066, -0.027, 0.026), (0.078, -0.027, 0.029), (0.089, -0.027, 0.044), (0.095, -0.027, 0.045)],
            "Middle": [(0.066, 0.007, 0.019), (0.084, 0.007, 0.019), (0.100, 0.007, 0.013), (0.112, 0.007, 0.027)],
            "Ring": [(0.066, 0.040, 0.019), (0.085, 0.040, 0.012), (0.102, 0.040, 0.008), (0.115, 0.040, 0.020)],
            "Pinky": [(0.066, 0.073, 0.012), (0.081, 0.073, 0.011), (0.093, 0.073, 0.008), (0.101, 0.073, 0.006)],
        },
        "Right": {
            "Thumb": [(0.015, -0.033, 0.031), (0.035, -0.044, 0.021), (0.048, -0.047, 0.013), (0.062, -0.053, 0.006)],
            "Index": [(0.055, -0.023, 0.058), (0.069, -0.023, 0.063), (0.082, -0.023, 0.066), (0.090, -0.023, 0.069)],
            "Middle": [(0.055, -0.000, 0.041), (0.071, -0.000, 0.054), (0.085, -0.000, 0.060), (0.095, -0.000, 0.071)],
            "Ring": [(0.055, 0.022, 0.036), (0.070, 0.022, 0.051), (0.083, 0.022, 0.069), (0.091, 0.022, 0.071)],
            "Pinky": [(0.055, 0.045, 0.051), (0.066, 0.045, 0.069), (0.075, 0.045, 0.070), (0.080, 0.045, 0.071)],
        },
    },
    # v1 cast: foreman (hand slices, night 4 part 2: length 0.142 fingers part at 0.09, knuckles 0.075, width 0.124, 9018 vertices) (hands differ: each its own)
    "foreman": {
        "Left": {
            "Thumb": [(0.022, -0.019, -0.001), (0.050, -0.035, -0.011), (0.068, -0.039, -0.019), (0.088, -0.047, -0.026)],
            "Index": [(0.075, -0.006, 0.021), (0.099, -0.006, 0.010), (0.120, -0.006, -0.004), (0.137, -0.006, -0.012)],
            "Middle": [(0.075, 0.026, 0.028), (0.098, 0.026, 0.015), (0.117, 0.026, -0.003), (0.133, 0.026, -0.014)],
            "Ring": [(0.075, 0.057, 0.025), (0.097, 0.057, 0.006), (0.115, 0.057, -0.005), (0.130, 0.057, -0.014)],
            "Pinky": [(0.075, 0.088, 0.019), (0.091, 0.088, 0.010), (0.104, 0.088, -0.001), (0.113, 0.088, -0.008)],
        },
        "Right": {
            "Thumb": [(0.027, -0.025, -0.029), (0.062, -0.045, -0.039), (0.084, -0.051, -0.047), (0.109, -0.060, -0.054)],
            "Index": [(0.115, -0.013, -0.014), (0.137, -0.013, -0.024), (0.156, -0.013, -0.034), (0.171, -0.013, -0.040)],
            "Middle": [(0.115, 0.018, -0.004), (0.137, 0.018, -0.018), (0.155, 0.018, -0.033), (0.170, 0.018, -0.044)],
            "Ring": [(0.115, 0.049, -0.002), (0.136, 0.049, -0.021), (0.155, 0.049, -0.038), (0.169, 0.049, -0.045)],
            "Pinky": [(0.115, 0.081, -0.009), (0.130, 0.081, -0.018), (0.143, 0.081, -0.031), (0.152, 0.081, -0.033)],
        },
    },
    # v1 cast: pawnbroker (hand slices, night 4 part 2: length 0.134 fingers part at 0.115, knuckles 0.100, width 0.097, 11732 vertices) (hands differ: each its own)
    "pawnbroker": {
        "Left": {
            "Thumb": [(0.020, -0.038, -0.041), (0.047, -0.054, -0.051), (0.064, -0.058, -0.059), (0.083, -0.065, -0.066)],
            "Index": [(0.100, -0.028, -0.047), (0.110, -0.028, -0.051), (0.119, -0.028, -0.054), (0.123, -0.028, -0.058)],
            "Middle": [(0.100, -0.004, -0.028), (0.112, -0.004, -0.041), (0.122, -0.004, -0.046), (0.128, -0.004, -0.046)],
            "Ring": [(0.100, 0.020, -0.022), (0.112, 0.020, -0.039), (0.123, 0.020, -0.045), (0.129, 0.020, -0.048)],
            "Pinky": [(0.100, 0.044, -0.021), (0.110, 0.044, -0.026), (0.118, 0.044, -0.034), (0.121, 0.044, -0.037)],
        },
        "Right": {
            "Thumb": [(0.019, -0.034, -0.032), (0.045, -0.048, -0.042), (0.061, -0.052, -0.050), (0.079, -0.059, -0.057)],
            "Index": [(0.070, -0.020, -0.025), (0.090, -0.020, -0.036), (0.108, -0.020, -0.051), (0.121, -0.020, -0.058)],
            "Middle": [(0.070, 0.012, -0.010), (0.091, 0.012, -0.025), (0.109, 0.012, -0.046), (0.123, 0.012, -0.053)],
            "Ring": [(0.070, 0.043, -0.005), (0.091, 0.043, -0.023), (0.109, 0.043, -0.045), (0.123, 0.043, -0.053)],
            "Pinky": [(0.070, 0.075, -0.012), (0.086, 0.075, -0.027), (0.100, 0.075, -0.036), (0.110, 0.075, -0.041)],
        },
    },
    # v1 cast: petrol_clerk (hand slices, night 4 part 2: length 0.116 fingers part at 0.1, knuckles 0.085, width 0.065, 9652 vertices)
    "petrol_clerk": {
        "rigid": ("Right",),   # the right hand holds the coffee cup (night 4 part 3)
        "Left": {
            "Thumb": [(0.018, -0.033, -0.029), (0.041, -0.047, -0.039), (0.056, -0.050, -0.047), (0.072, -0.056, -0.054)],
            "Index": [(0.085, -0.027, -0.009), (0.093, -0.027, -0.012), (0.099, -0.027, -0.016), (0.101, -0.027, -0.017)],
            "Middle": [(0.085, -0.011, -0.004), (0.096, -0.011, -0.012), (0.106, -0.011, -0.017), (0.111, -0.011, -0.020)],
            "Ring": [(0.085, 0.006, -0.000), (0.096, 0.006, -0.011), (0.105, 0.006, -0.016), (0.110, 0.006, -0.019)],
            "Pinky": [(0.085, 0.022, -0.009), (0.094, 0.022, -0.016), (0.101, 0.022, -0.020), (0.104, 0.022, -0.022)],
        },
        "Right": {
            "Thumb": [(0.018, -0.033, -0.029), (0.041, -0.047, -0.039), (0.056, -0.050, -0.047), (0.072, -0.056, -0.054)],
            "Index": [(0.085, -0.027, -0.009), (0.093, -0.027, -0.012), (0.099, -0.027, -0.016), (0.101, -0.027, -0.017)],
            "Middle": [(0.085, -0.011, -0.004), (0.096, -0.011, -0.012), (0.106, -0.011, -0.017), (0.111, -0.011, -0.020)],
            "Ring": [(0.085, 0.006, -0.000), (0.096, 0.006, -0.011), (0.105, 0.006, -0.016), (0.110, 0.006, -0.019)],
            "Pinky": [(0.085, 0.022, -0.009), (0.094, 0.022, -0.016), (0.101, 0.022, -0.020), (0.104, 0.022, -0.022)],
        },
    },
}
NAME = sys.argv[sys.argv.index("--") + 1]
J = JOINTS[NAME]


def hand_joints(sd):
    """A person whose hands differ (one holds something, or is turned) has "Left" and "Right" tables; else one, mirrored."""
    return J[sd] if sd in J else {f: pts for f, pts in J.items() if f != "rigid"}


# A hand that holds something for good (Göran's price labeller, Malin's cup) keeps its finger bones but no finger weights:
# the clips' finger poses would crush what it holds.
RIGID = J.get("rigid", ())
bpy.ops.wm.open_mainfile(filepath=os.path.join(HEROES, NAME + ".blend"))
sc = bpy.context.scene
arm = bpy.data.objects["HeroRig"]
body = next(o for o in arm.children if o.type == 'MESH')


def only(*obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]


def mirror(v, sd):
    return Vector((-v.x, v.y, v.z)) if sd == "Right" else v.copy()


def frame(sd):
    """Wrist, and the hand's axes (along, across, out of the back), all in the left hand's mirror space."""
    b = arm.data.bones[sd + "Hand"]
    w0, w1 = mirror(b.head_local, sd), mirror(b.tail_local, sd)
    ax = (w1 - w0).normalized()
    side = Vector((0, 1, 0))
    side = (side - ax * side.dot(ax)).normalized()
    return w0, ax, side, ax.cross(side)


def sm(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- bones
bpy.context.view_layer.objects.active = arm
for pb in arm.pose.bones:
    pb.matrix_basis.identity()
before = {b.name: (b.head_local.copy(), b.tail_local.copy(), b.matrix_local.copy()) for b in arm.data.bones if b.name not in FINGER_NAMES}
only(arm)
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.data.edit_bones
for n in FINGER_NAMES:
    if n in eb:
        eb.remove(eb[n])
for sd in ("Left", "Right"):
    w0, ax, side, out = frame(sd)
    for f, pts in hand_joints(sd).items():
        P = [mirror(w0 + ax * t + side * s + out * o, sd) for t, s, o in pts]
        for i in (1, 2, 3):
            b = eb.new(sd + "Hand" + f + str(i))
            b.head, b.tail = P[i - 1], P[i]
            b.parent = eb[sd + "Hand" + (f + str(i - 1) if i > 1 else "")]
            b.use_connect = False
            b.use_deform = True
            b.align_roll(mirror(out, sd))          # local Z out of the back of the hand: curling is a turn about local X
bpy.ops.object.mode_set(mode='OBJECT')
for b in arm.data.bones:
    if b.name in before:
        h, t, m = before[b.name]
        assert (b.head_local - h).length < 1e-6 and (b.tail_local - t).length < 1e-6, "rest moved: " + b.name
        assert max(abs(x - y) for r1, r2 in zip(b.matrix_local, m) for x, y in zip(r1, r2)) < 1e-6, "rest turned: " + b.name
print("FINGERS bones", len(FINGER_NAMES), "others unchanged", len(before))

# ---------------------------------------------------------------- weights
# The hands' weights from before any finger bones are kept on the body ("hand_weights"), and a rerun starts from exactly them:
# giving the finger weights back to the hand loses a little each time (only four bones per vertex are kept), so reruns drifted.
gi = {g.name: g for g in body.vertex_groups}
saved = body.get("hand_weights")
if saved is None:
    for n in FINGER_NAMES:                 # made before this record existed: give the finger weights back to the hand once
        if n in gi:
            g = gi[n]
            sd = "Left" if n.startswith("Left") else "Right"
            for v in body.data.vertices:
                for q in v.groups:
                    if q.group == g.index:
                        gi[sd + "Hand"].add([v.index], q.weight, 'ADD')
            body.vertex_groups.remove(g)
    gi = {g.name: g for g in body.vertex_groups}
    hands = {gi["LeftHand"].index, gi["RightHand"].index}
    body["hand_weights"] = {str(v.index): {body.vertex_groups[q.group].name: q.weight for q in v.groups}
                            for v in body.data.vertices if any(q.group in hands and q.weight > 0 for q in v.groups)}
    saved = body["hand_weights"]
else:
    for n in FINGER_NAMES:
        if n in gi:
            body.vertex_groups.remove(gi[n])
    gi = {g.name: g for g in body.vertex_groups}
    for k, W in saved.items():
        for g in body.vertex_groups:
            g.remove([int(k)])
        for n, w in W.items():
            gi[n].add([int(k)], w, 'REPLACE')
print("FINGERS hand weights from before the fingers: %d vertices" % len(saved))
gi = {g.name: g for g in body.vertex_groups}
for n in sorted(FINGER_NAMES):
    gi[n] = body.vertex_groups.new(name=n)
names = {g.index: g.name for g in body.vertex_groups}


def seg(p, a, b):
    d = b - a
    k = max(0.0, min(1.0, (p - a).dot(d) / d.length_squared))
    return (p - (a + d * k)).length, k


count = {}
for sd in ("Left", "Right"):
    w0, ax, side, out = frame(sd)
    chains = {f: [w0 + ax * t + side * s + out * o for t, s, o in pts] for f, pts in hand_joints(sd).items()}
    hand = sd + "Hand"
    n_v = 0
    if sd in RIGID:
        count[sd] = 0
        continue
    for v in body.data.vertices:
        W = {names[q.group]: q.weight for q in v.groups if q.weight > 0}
        H = W.get(hand, 0.0)
        if H <= 0 or (v.co.x > 0) != (sd == "Left"):
            continue
        p = mirror(v.co, sd)
        dist, along = {}, {}
        for f, P in chains.items():
            best = (1e9, 0.0)
            for i in range(3):
                d, k = seg(p, P[i], P[i + 1])
                if d < best[0]:
                    best = (d, i + k)
            dist[f] = best[0]
            u = (p - P[0]).dot((P[1] - P[0]).normalized())      # before the knuckle: negative
            along[f] = best[1] if u >= 0 else u
        inv = {f: 1.0 / (d + .002) ** 4 for f, d in dist.items()}
        tot = sum(inv.values())
        share = {}
        for f in chains:
            m = inv[f] / tot
            u = along[f]
            if f == "Thumb":
                reach = sm(-.012, .006, u) * (1 - sm(.022, .032, dist[f]))   # the ball of the thumb moves a little with it
            else:
                reach = sm(-.010, .006, u)                                  # the knuckles: half hand, half finger
            if m * reach < .01:
                continue
            seglen = [(chains[f][i + 1] - chains[f][i]).length for i in range(3)]
            # along the finger: bone 1, 2, 3 with a soft change over 4 mm at each joint
            ws = [1.0, 0.0, 0.0]
            if u > 0:
                at = sum(seglen[:int(min(u, 2.999))]) + seglen[int(min(u, 2.999))] * (u - int(min(u, 2.999)))
                j1, j2 = seglen[0], seglen[0] + seglen[1]
                a1, a2 = sm(j1 - .002, j1 + .002, at), sm(j2 - .002, j2 + .002, at)
                ws = [1 - a1, a1 - a2, a2]
            for i, wb in enumerate(ws):
                if wb > 0:
                    share[sd + "Hand" + f + str(i + 1)] = share.get(sd + "Hand" + f + str(i + 1), 0.0) + m * reach * wb
        if not share:
            continue
        fsum = sum(share.values())
        W[hand] = H * (1 - fsum)
        for n, w in share.items():
            W[n] = H * w
        top = sorted(W.items(), key=lambda x: -x[1])[:4]
        top = [(n, w) for n, w in top if w >= .01]
        s = sum(w for n, w in top)
        for g in body.vertex_groups:
            g.remove([v.index])
        for n, w in top:
            gi[n].add([v.index], w / s, 'REPLACE')
        n_v += 1
    count[sd] = n_v
print("FINGERS weighted vertices", count)
for n in sorted(FINGER_NAMES):
    k = sum(1 for v in body.data.vertices for q in v.groups if q.group == gi[n].index and q.weight > .5)
    print("  %-22s %3d vertices over half" % (n, k))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HEROES, NAME + ".blend"))

# ---------------------------------------------------------------- the model: skeleton and skin from the .blend, mesh and paintings kept
tmp = os.path.join(HEROES, NAME + "_fingers.glb")
only(body, arm)
bpy.ops.export_scene.gltf(filepath=tmp, export_format='GLB', use_selection=True, export_yup=True, export_animations=True,
                          export_animation_mode='NLA_TRACKS', export_tangents=True, export_optimize_animation_size=True)


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    at = 28 + n
    return j, [b[at + v.get("byteOffset", 0):at + v.get("byteOffset", 0) + v["byteLength"]] for v in j["bufferViews"]]


def array(j, data, i, kind):
    a = j["accessors"][i]
    assert not a.get("byteOffset") and "byteStride" not in j["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    fmt = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[a["componentType"]]
    raw = struct.unpack("<%d%s" % (a["count"] * width, fmt), data[a["bufferView"]])
    return [raw[k * width:(k + 1) * width] for k in range(a["count"])]


dst = os.path.join(PEOPLE, "hero_%s.glb" % NAME)
old, old_d = read(dst)
new, new_d = read(tmp)
same = lambda key: json.dumps(old[key], sort_keys=True) == json.dumps(new[key], sort_keys=True)
assert same("materials") and same("textures") and same("samplers"), "material differs from the model's"
# One body, one material: the mesh and paintings below are carried over for that one primitive. A second one (hair, eyes) would
# silently take the fresh export's layout, so stop instead.
for j_, what in ((old, "the model"), (new, "the .blend export")):
    n_p = sum(len(m["primitives"]) for m in j_["meshes"])
    assert n_p == 1, "%s has %d primitives; hero_fingers.py only carries one over (teach it to copy each)" % (what, n_p)
po, pn = old["meshes"][0]["primitives"][0], new["meshes"][0]["primitives"][0]
assert set(po["attributes"]) == set(pn["attributes"])
# weights by position: every vertex of the kept mesh takes the weights of the .blend vertex in the same place
npos = array(new, new_d, pn["attributes"]["POSITION"], "f")
nj = array(new, new_d, pn["attributes"]["JOINTS_0"], "")
nw = array(new, new_d, pn["attributes"]["WEIGHTS_0"], "f")
kd = kdtree.KDTree(len(npos))
for i, p in enumerate(npos):
    kd.insert(p, i)
kd.balance()
far, J0, W0 = 0.0, [], []
for p in array(old, old_d, po["attributes"]["POSITION"], "f"):
    co, i, d = kd.find(p)
    far = max(far, d)
    J0.append(nj[i]); W0.append(nw[i])
assert far < 1e-4, "kept mesh and .blend mesh do not line up (%.6f m)" % far
jn_old = [old["nodes"][k]["name"] for k in old["skins"][0]["joints"]]
jn_new = [new["nodes"][k]["name"] for k in new["skins"][0]["joints"]]
changed = 0
for a, b, c, d in zip(array(old, old_d, po["attributes"]["JOINTS_0"], ""), array(old, old_d, po["attributes"]["WEIGHTS_0"], "f"), J0, W0):
    wa = {jn_old[x]: y for x, y in zip(a, b) if y > 0}
    wb = {jn_new[x]: y for x, y in zip(c, d) if y > 0}
    if not any("Hand" in n for n in wa) and max(abs(wa.get(n, 0) - wb.get(n, 0)) for n in set(wa) | set(wb)) > .01:
        changed += 1
assert changed == 0, "%d vertices away from the hands changed weight" % changed
print("FINGERS weights matched by position, furthest %.7f m" % far)
jt = new["accessors"][pn["attributes"]["JOINTS_0"]]["componentType"]
new_d = list(new_d)
for key in ["indices"] + [k for k in po["attributes"] if k not in ("JOINTS_0", "WEIGHTS_0")]:
    a_o = old["accessors"][po[key] if key == "indices" else po["attributes"][key]]
    i_n = pn[key] if key == "indices" else pn["attributes"][key]
    a_n = new["accessors"][i_n]
    assert sum(x.get("bufferView") == a_n["bufferView"] for x in new["accessors"]) == 1
    new_d[a_n["bufferView"]] = old_d[a_o["bufferView"]]
    keep_view = a_n["bufferView"]
    a_n.clear(); a_n.update(a_o); a_n["bufferView"] = keep_view
for key, rows, fmt in (("JOINTS_0", J0, {5121: "B", 5123: "H"}[jt]), ("WEIGHTS_0", W0, "f")):
    a_n = new["accessors"][pn["attributes"][key]]
    new_d[a_n["bufferView"]] = struct.pack("<%d%s" % (len(rows) * 4, fmt), *[x for r in rows for x in r])
    a_n["count"] = len(rows)
# the paintings
pics = {im["name"]: old_d[im["bufferView"]] for im in old["images"]}
for im in new["images"]:
    new_d[im["bufferView"]] = pics[im["name"]]
# Clips without finger motion would carry 30 tracks that only hold the rest pose: they go (Godot keeps the rest without them)
fingers = {k for k, nd in enumerate(new["nodes"]) if nd["name"] in FINGER_NAMES}
dropped = 0
for a in new["animations"]:
    keep = []
    for ch in a["channels"]:
        nd = new["nodes"][ch["target"]["node"]]
        if ch["target"]["node"] in fingers:
            rest = nd.get(ch["target"]["path"])
            rest = rest or {"rotation": [0, 0, 0, 1], "translation": [0, 0, 0], "scale": [1, 1, 1]}[ch["target"]["path"]]
            vals = array(new, new_d, a["samplers"][ch["sampler"]]["output"], "f")
            if all(min(max(abs(x - y) for x, y in zip(v, rest)), max(abs(x + y) for x, y in zip(v, rest))) < 1e-4 for v in vals):
                dropped += 1
                continue
        keep.append(ch)
    used = sorted({ch["sampler"] for ch in keep})
    re = {o: i for i, o in enumerate(used)}
    a["samplers"] = [a["samplers"][o] for o in used]
    for ch in keep:
        ch["sampler"] = re[ch["sampler"]]
    a["channels"] = keep
print("FINGERS dropped %d finger tracks that only hold the rest pose" % dropped)
usedacc = {s_[x] for a in new["animations"] for s_ in a["samplers"] for x in ("input", "output")}
usedacc |= {s_["inverseBindMatrices"] for s_ in new["skins"]}
prims = [p for m in new["meshes"] for p in m["primitives"]]
for p in prims:
    usedacc |= set(p["attributes"].values()) | {p["indices"]}
an = {o: i for i, o in enumerate(sorted(usedacc))}
acc = [new["accessors"][o] for o in sorted(usedacc)]
views = sorted({a["bufferView"] for a in acc} | {im["bufferView"] for im in new["images"]})
vn = {o: i for i, o in enumerate(views)}
for x in acc + new["images"]:
    x["bufferView"] = vn[x["bufferView"]]
for a in new["animations"]:
    for s_ in a["samplers"]:
        s_["input"], s_["output"] = an[s_["input"]], an[s_["output"]]
for p in prims:
    p["indices"] = an[p["indices"]]
    p["attributes"] = {x: an[y] for x, y in p["attributes"].items()}
for s_ in new["skins"]:
    s_["inverseBindMatrices"] = an[s_["inverseBindMatrices"]]
new["accessors"] = acc
new["bufferViews"] = [new["bufferViews"][o] for o in views]
new_d = [new_d[o] for o in views]
out = bytearray()
for v, d in zip(new["bufferViews"], new_d):
    out += b"\0" * (-len(out) % 4)
    v["byteOffset"], v["byteLength"] = len(out), len(d)
    out += d
out += b"\0" * (-len(out) % 4)
new["buffers"][0]["byteLength"] = len(out)
t = json.dumps(new, separators=(",", ":")).encode()
t += b" " * (-len(t) % 4)
with open(dst, "wb") as f:
    f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(t) + len(out)) + struct.pack("<I4s", len(t), b"JSON") + t
            + struct.pack("<I4s", len(out), b"BIN\0") + bytes(out))
os.remove(tmp)
print("FINGERS wrote", dst, os.path.getsize(dst), "joints", len(new["skins"][0]["joints"]), "animations", len(new["animations"]),
      "triangles", new["accessors"][pn["indices"]]["count"] // 3)
