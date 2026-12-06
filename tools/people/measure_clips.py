"""How fast is a motion capture clip, and which one needs the least change to fit the game?

    blender --background --factory-startup --python art_src/people/measure_clips.py -- [folder] [--hero kim]

Reads every .fbx in the folder (default source_art/kim_pilot/mixamo) and changes nothing.
Two speeds, both scaled to the hero's leg length:
  travel   distance the hips cover / time. Close to 0 when the clip was downloaded "In Place".
  foot     how fast a planted foot moves back under the hips. Works for both kinds.
If they differ much in a clip that travels, its feet slide or the foot contacts were misread: look at it.
turn   how far the hips turn, degrees; plus is left.
rate = game speed / clip speed: 1.00 fits as it is, 0.80 to 1.20 by playback speed alone, 0.70 to 1.40 with longer or
shorter steps too.
"""
import glob
import math
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LEG = {"kim": 0.93 - 0.085, "zoran": 0.81 - 0.085}   # hip joint to ankle, metres (build_hero.py)
GAME = {"jog": 5.4, "run": 8.4}                      # syndicate_player.gd WALK_SPEED and SPRINT_SPEED
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
hero = args[args.index("--hero") + 1] if "--hero" in args else "kim"
free = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] != "--hero")]
folder = free[0] if free else os.path.join(ROOT, "source_art", "kim_pilot", "mixamo")


def measure(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    act = arm.animation_data.action
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    f0, f1 = (int(round(v)) for v in act.frame_range)
    bone = {b.name.split(":")[-1]: b.name for b in arm.pose.bones}
    need = ("Hips", "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "RightFoot", "RightToeBase")
    missing = [n for n in need if n not in bone]
    if missing:
        raise RuntimeError("no bone " + ", ".join(missing))

    def rest(n):
        return arm.matrix_world @ arm.data.bones[bone[n]].head_local
    leg = (rest("LeftUpLeg") - rest("LeftLeg")).length + (rest("LeftLeg") - rest("LeftFoot")).length
    k = LEG[hero] / leg

    # Which way the hips face: from the right hip joint to the left one, turned a quarter
    def yaw():
        d = arm.matrix_world @ arm.pose.bones[bone["LeftUpLeg"]].head - arm.matrix_world @ arm.pose.bones[bone["RightUpLeg"]].head
        return math.degrees(math.atan2(d.y, d.x))
    turned, last = 0.0, None
    track = {n: [] for n in ("Hips", "LeftToeBase", "RightToeBase")}
    for fr in range(f0, f1 + 1):
        sc.frame_set(fr)
        a = yaw()
        if last is not None:
            turned += (a - last + 180.0) % 360.0 - 180.0
        last = a
        for n, pts in track.items():
            pts.append(arm.matrix_world @ arm.pose.bones[bone[n]].head)
    hips = track["Hips"]
    secs = (f1 - f0) / fps
    path_vec = hips[-1] - hips[0]
    path_vec.z = 0.0
    travel = path_vec.length / secs

    # A planted foot is near its lowest point. Frames around touch-down and push-off are left out by the tight limit.
    low = min(p.z for n in ("LeftToeBase", "RightToeBase") for p in track[n])
    plant, starts = [], 0
    for n in ("LeftToeBase", "RightToeBase"):
        down = [p.z - low < 0.04 * leg for p in track[n]]
        starts += sum(1 for i in range(1, len(down)) if down[i] and not down[i - 1]) + (1 if down[0] and not down[-1] else 0)
        for i in range(1, len(down)):
            if down[i] and down[i - 1]:
                v = ((track[n][i] - hips[i]) - (track[n][i - 1] - hips[i - 1])) * fps
                v.z = 0.0
                plant.append(v.length)
    plant.sort()
    foot = plant[len(plant) // 2] if plant else 0.0
    return {"secs": secs, "travel": travel * k, "foot": foot * k, "steps": starts / secs, "turn": turned, "fps": fps}


def verdict(rate):
    if 0.8 <= rate <= 1.2:
        return "good"
    return "with step change" if 0.7 <= rate <= 1.4 else "too far"


rows = []
for path in sorted(glob.glob(os.path.join(folder, "*.fbx"))):
    name = os.path.splitext(os.path.basename(path))[0]
    try:
        rows.append((name, measure(path)))
    except Exception as e:                      # one bad file must not hide the others
        print("SKIPPED", name, e)
print("\nRESULT  hero %s, game speeds %s" % (hero, GAME))
print("RESULT  %-28s %5s %4s %7s %6s %7s %6s | %s" % ("clip", "secs", "fps", "travel", "foot", "steps/s", "turn", "fit"))
for name, r in sorted(rows, key=lambda x: max(x[1]["travel"], x[1]["foot"])):
    speed = r["travel"] if r["travel"] > 0.3 else r["foot"]
    fit = "stands still" if speed < 0.3 else "  ".join("%s x%.2f %s" % (g, v / speed, verdict(v / speed)) for g, v in GAME.items())
    if r["travel"] > 0.3 and r["foot"] and not 0.75 < r["foot"] / r["travel"] < 1.33:
        fit += "  CHECK FEET"
    print("RESULT  %-28s %5.2f %4.0f %7.2f %6.2f %7.2f %6.0f | %s" % (name, r["secs"], r["fps"], r["travel"], r["foot"], r["steps"], r["turn"], fit))
