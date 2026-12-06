"""Adds motion capture clips to a finished named person. Mesh, skeleton, paintings and the other animations stay byte for byte.
    blender --background --factory-startup --python art_src/people/hero_clips.py -- kim
    (add --keep to leave the model alone and only write source_art/heroes/<name>_clips.glb)
Run it again after a rebuild (build_hero.py, then hero_fingers.py).
Fingers: the clips move them when the person has finger bones (hero_fingers.py); script-made clips keep them at rest.
Needs source_art/heroes/<name>.blend and source_art/mesh2motion (not in git). Every clip is Mesh2Motion (CC0) since 2 December
2026 and stored at FPS (60); the Mixamo branch ("file", source_art/kim_pilot/mixamo) is kept for a last-resort single clip.
Every clip runs on the spot; loops start when the left foot lands, so the game can change loop in step.
It prints the speed of each clip: those numbers belong in SyndicatePlayer.GAITS.
It writes each clip's length, and for attacks the moment of the blow, to data/clips.json (CombatRules reads them; never by hand)."""
import json
import math
import os
import struct
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hero_rig import FINGER_NAMES, M2M_BONE, Retarget, new_objects  # noqa: E402  (shared with build_hero.py and hero_fingers.py)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
HEROES = os.path.join(ROOT, "source_art", "heroes")
MIX = os.path.join(ROOT, "source_art", "kim_pilot", "mixamo")
M2M = os.path.join(ROOT, "source_art", "mesh2motion", "rigs", "human")    # Mesh2Motion (CC0), not in git
M2M_MOCAP = os.path.join(ROOT, "source_art", "mesh2motion", "motion-capture", "animations", "human")
CLIP_FACTS = os.path.join(ROOT, "data", "clips.json")
FPS = 60                                                                # every clip is stored at this rate (user, 2 Dec 2026)
# file = Mixamo FBX, or m2m = Mesh2Motion clip (fps = its rate, 24 unless given); close = a loop that is not made as one eases its
# last seconds into its first frame;
# straight = the hips keep facing forwards; stride = steps this much longer; cut = first and last moment, seconds of the source;
# sway = a single clip keeps the hips' shift of weight (the feet would slide without it);
# attack = its blow is measured (hand or foot furthest out) and written to data/clips.json as "hit"
# All from Mesh2Motion (CC0) since 2 December 2026 (user: one source, 60 fps); the Mixamo clips are in git history.
# idle-subtle over idle-a: a narrower, calmer stance (idle-a stands wide and crouched, like a fighter); it is not made as a loop,
# so its last 0.4 s are eased into its first frame (close)
WALK = {"mc_idle-loop": {"m2m": "idles/idle-subtle", "close": 0.4},
        "mc_walk-loop": {"m2m": "locomotion/walk"}}
RUN = {"mc_run-loop": {"m2m": "locomotion/jog"}}
MOVE = {"mc_sprint-loop": {"m2m": "locomotion/sprint"},
        "mc_stop": {"made": "stop", "run": "mc_run-loop", "idle": "mc_idle-loop"},   # Mesh2Motion has no stop: made from the run
        # turning on the spot (their motion capture, recorded at 60 frames a second); the hips end turned, the game turns the body
        "mc_turn_left_90": {"m2m": "mocap/turn-left-90", "fps": 60},
        "mc_turn_right_90": {"m2m": "mocap/turn-right-90", "fps": 60},
        "mc_turn_left_180": {"m2m": "mocap/turn-left-180", "fps": 60},
        "mc_turn_right_180": {"m2m": "mocap/turn-right-180", "fps": 60}}
FISTS = {
    # the clip holds its guard for 0.2 s before the hit: start just before it, so dropping into the guard and the punch are one move
    "mc_punch_jab": {"m2m": "combat/unarmed/punch-jab", "sway": True, "cut": (3 / 30, 32 / 30), "attack": True},
    "mc_punch_cross": {"m2m": "combat/unarmed/punch-cross", "sway": True, "attack": True},
    # no hook: Mesh2Motion's melee-hook (+ -rec) is a diving lunge that puts the body almost flat on the ground, not a punch
}
# hand poses: only the fingers of one hand, one frame held (for holding things over any other clip, e.g. on UpperBodyLayer)
HANDS = {
    "mc_hand_fist_l": {"m2m": "combat/unarmed/punch-jab", "pose": 8 / 30, "only": "LeftHand"},       # the jab's hit
    "mc_hand_fist_r": {"m2m": "combat/unarmed/punch-cross", "pose": 10 / 30, "only": "RightHand"},   # the cross's hit
}
# The bandy stick (Mesh2Motion's one-handed sword set). Their single strikes end on two frames that only ease back to the first
# (they are made to loop in their viewer): those are cut off, and the strike runs on into its own recovery ("then", "-rec"),
# which the combo clip shows is how they belong together. c has no -rec of its own: it ends in the guard.
BANDY = {
    "mc_bandy_a": {"m2m": "combat/melee/sword-regular-a", "cut": (0, 9 / 24), "then": ("combat/melee/sword-regular-a-rec", 21 / 24),
                   "sway": True, "attack": "RightHand"},
    "mc_bandy_b": {"m2m": "combat/melee/sword-regular-b", "cut": (0, 12 / 24), "then": ("combat/melee/sword-regular-b-rec", 22 / 24),
                   "sway": True, "attack": "RightHand"},
    "mc_bandy_c": {"m2m": "combat/melee/sword-regular-c", "sway": True, "attack": "RightHand"},
    "mc_bandy_idle-loop": {"m2m": "combat/melee/one-hand-weapon-idle"},
    "mc_bandy_draw": {"m2m": "combat/melee/weapon-draw", "sway": True},
}
# The pistol. aim-up / neutral / down are single poses (still: held, the whole body); "shot" = the frame before the recoil kicks
# the hand back, written to data/clips.json as "hit". idle_aim is what CombatRules.AIM_CLIPS holds while aiming (at its start).
PISTOL = {
    "mc_pistol_idle-loop": {"m2m": "combat/ranged/pistol-idle"},
    "mc_pistol_idle_aim-loop": {"m2m": "combat/ranged/pistol-idle-aim"},
    "mc_pistol_aim_up": {"m2m": "combat/ranged/pistol-aim-up", "still": True},
    "mc_pistol_aim_neutral": {"m2m": "combat/ranged/pistol-aim-neutral", "still": True},
    "mc_pistol_aim_down": {"m2m": "combat/ranged/pistol-aim-down", "still": True},
    "mc_pistol_shoot": {"m2m": "combat/ranged/pistol-shoot", "sway": True, "shot": True},
    "mc_pistol_walk-loop": {"m2m": "combat/ranged/pistol-walk"},
    "mc_pistol_reload": {"m2m": "combat/ranged/pistol-reload", "sway": True},
}
# the people behind the counters (version 1 cast): stand, walk, and talk with their hands
TALK = {"mc_talk-loop": {"m2m": "idles/idle-talking"}}
HITS = {"mc_hit_head": {"m2m": "combat/reactions/hit-head", "sway": True},
        "mc_hit_chest": {"m2m": "combat/reactions/hit-chest", "sway": True}}
# road step 34: getting up after a knock-down (laytoidle) and helping a friend up (one arm, motion capture)
REACT = {"mc_get_up": {"m2m": "combat/reactions/laytoidle"},
         "mc_help_up": {"m2m": "mocap/help-one-arm", "fps": 60, "sway": True}}
# road step 35: into a car seat (sitting down, the game slides the body from the door into the seat), out of it, a door
CARS = {"mc_sit_enter": {"m2m": "idles/sitting-enter"}, "mc_sit_exit": {"m2m": "idles/sitting-exit"},
        "mc_open_door": {"m2m": "activities/open-door", "sway": True}}
# not hit-knockback: it is a fall onto the back (feet 0.46 m under the floor once on the spot); it belongs with knocked down (step 5)
CLIPS = {
    "kim": {**WALK, **RUN, **MOVE, **FISTS, **HANDS, **BANDY, **PISTOL, **HITS, **REACT, **CARS},
    "zoran": {**WALK, **RUN, **MOVE, **FISTS, **HANDS, **BANDY, **PISTOL, **HITS, **REACT, **CARS},
    # people who walk the estate (night of 2 December 2026)
    "gunvor": {**WALK, **HANDS},
    "ek": {**WALK, **HANDS},
    "officer": {**WALK, **RUN, **HITS, **HANDS, **PISTOL, **REACT},
    "petrol_clerk": {**WALK, **HANDS, **TALK},
    "pawnbroker": {**WALK, **HANDS, **TALK},
    "foreman": {**WALK, **HANDS, **TALK},
    "supermarket": {**WALK, **HANDS, **TALK},
    "chop_owner": {**WALK, **HANDS, **TALK},
    "kvist": {**WALK, **HANDS, **TALK},
    "hardware_clerk": {**WALK, **HANDS, **TALK},
    "jessan": {**WALK, **HANDS, **TALK},
    "estate_agent": {**WALK, **HANDS, **TALK},
    "grow_owner": {**WALK, **HANDS, **TALK},
    "coach": {**WALK, **HANDS, **TALK},
    "kvist_tommy": {**WALK, **HANDS, **TALK},
    "phone_clerk": {**WALK, **HANDS, **TALK},
    "kenta": {**WALK, **HANDS, **TALK},
    "nadia": {**WALK, **HANDS, **TALK},
    "barber": {**WALK, **HANDS, **TALK},
    "dino": {**WALK, **HANDS, **TALK},
    "gittan": {**WALK, **HANDS, **TALK},
}
NAME = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.open_mainfile(filepath=os.path.join(HEROES, NAME + ".blend"))
sc = bpy.context.scene
sc.render.fps = FPS
arm = bpy.data.objects["HeroRig"]
if arm.animation_data is None:
    arm.animation_data_create()
for t in list(arm.animation_data.nla_tracks):
    arm.animation_data.nla_tracks.remove(t)
arm.animation_data.action = None

def head(n):
    return arm.matrix_world @ arm.pose.bones[n].head


def sample(act):
    """Per frame: location and rotation of every bone in its own axes."""
    arm.animation_data.action = act
    if act.slots:
        arm.animation_data.action_slot = act.slots[0]
    out = []
    for f in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
        sc.frame_set(f)
        out.append({b.name: (b.location.copy(), b.rotation_quaternion.copy()) for b in arm.pose.bones})
    arm.animation_data.action = None
    return out


def pose(fr):
    for b in arm.pose.bones:
        b.rotation_mode = 'QUATERNION'
        b.location, b.rotation_quaternion = fr[b.name]
    bpy.context.view_layer.update()


def on_the_spot(frames, loop):
    """Takes the travel out. A loop keeps its own sway; a single clip keeps none, the game moves the person."""
    rest = arm.data.bones["Hips"].matrix_local.to_3x3()
    n = len(frames) - 1
    p = [rest @ f["Hips"][0] for f in frames]
    way = p[-1] - p[0]
    flat = [Vector((q.x - way.x * i / n, q.y - way.y * i / n, 0)) for i, q in enumerate(p)]
    mean = sum(flat[:-1], Vector((0, 0, 0))) / n
    for i, f in enumerate(frames):
        if loop:
            q = flat[i] - mean
            q.z = p[i].z - way.z * i / n
        else:
            q = Vector((0, 0, p[i].z))
        f["Hips"] = (rest.transposed() @ q, f["Hips"][1])


def straight(frames):
    """Takes the turn of the hips out, so the clip ends facing the way it began."""
    for f in frames:
        pose(f)
        hips = arm.pose.bones["Hips"]
        d = head("LeftUpLeg") - head("RightUpLeg")
        back = Matrix.Rotation(-math.atan2(d.y, d.x), 4, 'Z')
        hips.matrix = back @ hips.matrix
        bpy.context.view_layer.update()
        f["Hips"] = (hips.location.copy(), hips.rotation_quaternion.copy())


def from_left_contact(frames):
    """Left foot furthest in front (-Y) = frame 0."""
    best, at = 1e9, 0
    for i, f in enumerate(frames[:-1]):
        pose(f)
        y = head("LeftFoot").y
        if y < best:
            best, at = y, i
    body = frames[:-1]
    body = body[at:] + body[:at]
    return body + [body[0]]


def longer_steps(frames, k):
    """Every ankle swings k times as far forwards and back; the legs are solved again and the foot keeps its tilt."""
    sunk, need = 0.0, []
    toes = []
    for f in frames[:-1]:
        pose(f)
        toes.append({s: head(s + "ToeBase").z for s in ("Left", "Right")})
    ground = min(min(t.values()) for t in toes)
    for i, f in enumerate(frames[:-1]):
        pose(f)
        low = 0.0
        for s in ("Left", "Right"):
            if toes[i][s] < ground + .05:                                # only a foot that stands can pull the body down
                a, h, kn, y = head(s + "Foot"), head(s + "UpLeg"), head(s + "Leg"), head("Hips").y
                reach = ((kn - h).length + (a - kn).length) * 0.995
                flat = math.hypot(a.x - h.x, y + (a.y - y) * k - h.y)
                low = max(low, (h.z - a.z) - math.sqrt(max(reach * reach - flat * flat, 0.0)))
        need.append(min(max(low, 0.0), 0.10))
    n = len(need)
    soft = [sum(need[(i + o) % n] for o in (-2, -1, 0, 1, 2)) / 5 for i in range(n)]   # no jerk up or down
    for i, f in enumerate(frames[:-1]):
        pose(f)
        low = soft[i]
        hips = arm.pose.bones["Hips"]
        want, tilt, knee = {}, {}, {}
        for s in ("Left", "Right"):
            a, h, kn = head(s + "Foot"), head(s + "UpLeg"), head(s + "Leg")
            want[s] = Vector((a.x, hips.head.y + (a.y - hips.head.y) * k, a.z))
            tilt[s] = arm.pose.bones[s + "Foot"].matrix.to_quaternion()
            d = (a - h).normalized()
            knee[s] = (kn - h) - d * (kn - h).dot(d)
        sunk = max(sunk, low)
        m = hips.matrix.copy()
        m.translation.z -= low
        hips.matrix = m
        bpy.context.view_layer.update()
        for s in ("Left", "Right"):
            up, lo, ft = (arm.pose.bones[s + x] for x in ("UpLeg", "Leg", "Foot"))
            h = up.head.copy()
            a, b = (lo.head - up.head).length, (ft.head - lo.head).length
            d = want[s] - h
            L = min(d.length, (a + b) * 0.998)
            d.normalize()
            along = (a * a - b * b + L * L) / (2 * L)
            out = knee[s] - d * knee[s].dot(d)
            kn = h + d * along + out.normalized() * math.sqrt(max(a * a - along * along, 0.0))
            for bone, child, frm, to in ((up, lo, h, kn), (lo, ft, kn, h + d * L)):
                cur = (child.head - bone.head).normalized()
                q = cur.rotation_difference((to - frm).normalized()) @ bone.matrix.to_quaternion()
                bone.matrix = Matrix.LocRotScale(bone.head.copy(), q, None)
                bpy.context.view_layer.update()
            ft.matrix = Matrix.LocRotScale(ft.head.copy(), tilt[s], None)
            bpy.context.view_layer.update()
        for b in arm.pose.bones:
            f[b.name] = (b.location.copy() if b.name == "Hips" else Vector((0, 0, 0)), b.rotation_quaternion.copy())
    frames[-1] = frames[0]
    print("CLIP   longer steps: hips sink at most %.3f m" % sunk)


def speed(frames):
    P = []
    for f in frames:
        pose(f)
        P.append([head(s + "ToeBase") for s in ("Left", "Right")])
    low = min(p[i].z for p in P for i in (0, 1))
    v = sorted((b[i].y - a[i].y) * FPS for a, b in zip(P, P[1:]) for i in (0, 1) if a[i].z < low + .03 and b[i].z < low + .03)
    return (v[len(v) // 2] if v else 0.0), low


def blow(frames, limb_only=None):
    """The frame of the blow: the hand or foot furthest out across the ground, a hand from the chest, a foot from the hips.
    limb_only (a bone name, e.g. "RightHand" for a weapon) leaves the other hand and the feet out."""
    best, at, limb = -1.0, 0, ""
    for i, f in enumerate(frames):
        pose(f)
        for s in ("Left", "Right"):
            for end, base in ((s + "Hand", "Spine2"), (s + "ToeBase", "Hips")):
                if limb_only and end != limb_only:
                    continue
                p, c = arm.matrix_world @ arm.pose.bones[end].tail, head(base)
                d = math.hypot(p.x - c.x, p.y - c.y)
                if d > best:
                    best, at, limb = d, i, end
    return at, best, limb


def recoil(frames):
    """The frame of a shot: the one before the right hand is thrown back (+Y, towards the body) the most."""
    ys = []
    for f in frames:
        pose(f)
        ys.append((arm.matrix_world @ arm.pose.bones["RightHand"].tail).y)
    at = max(range(1, len(ys)), key=lambda i: ys[i] - ys[i - 1])
    return at - 1, ys[at] - ys[at - 1]


def turned(frames):
    """How far the hips turn over the clip (degrees, plus = left), and when the turn starts and ends (seconds)."""
    yaw = []
    for f in frames:
        pose(f)
        d = head("LeftUpLeg") - head("RightUpLeg")
        yaw.append(math.degrees(math.atan2(d.y, d.x)))
    for i in range(1, len(yaw)):
        yaw[i] = yaw[i - 1] + (yaw[i] - yaw[i - 1] + 180) % 360 - 180
    total = yaw[-1] - yaw[0]
    start = next(i for i, y in enumerate(yaw) if abs(y - yaw[0]) > 3) if abs(total) > 3 else 0
    end = next(i for i, y in enumerate(yaw) if abs(y - yaw[-1]) < 3)
    return total, start / FPS, end / FPS


def lerp_pose(a, b, t):
    return {k: (a[k][0].lerp(b[k][0], t), a[k][1].slerp(b[k][1], t)) for k in a}


def make_stop(run, idle, length=0.85, brake=0.55, lean=math.radians(9)):
    """Mesh2Motion has no stop. The run's last step slows to a halt (its feet keep pace with the body braking: the planted foot
    moves back ever slower), the body settles into the idle's first frame, and the chest leans back while the feet brake."""
    n = len(run) - 1                                                     # one run cycle; run[n] is run[0]

    def run_at(u):
        u %= n
        i = int(u)
        return lerp_pose(run[i], run[i + 1], u - i)

    def sm(a, b, x):
        t = max(0.0, min(1.0, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)

    def lowest():
        return min(head(x + "ToeBase").z for x in ("Left", "Right"))
    pose(idle[0])
    idle_low = lowest()
    run_low = 1e9
    for f in run[:-1]:
        pose(f)
        run_low = min(run_low, lowest())
    out, off = [], []
    N = round(length * FPS)
    for i in range(N + 1):
        t = i / FPS
        u = (t - t * t / (2 * brake) if t < brake else brake / 2) * FPS    # run frames played: speed falls evenly to 0
        w = sm(0.15, length - 0.1, t)
        f = lerp_pose(run_at(u), idle[0], w)
        pose(f)
        a = lean * sm(0.0, 0.3, t) * (1 - sm(0.35, length, t))
        for bn, part in (("Spine", .55), ("Spine1", .45), ("Neck", -.5)):   # chest back, head kept nearly level
            pb = arm.pose.bones[bn]
            h = pb.head.copy()
            pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(-a * part, 4, 'X') @ Matrix.Translation(-h) @ pb.matrix
            bpy.context.view_layer.update()
        out.append({b.name: (b.location.copy(), b.rotation_quaternion.copy()) for b in arm.pose.bones})
        off.append(lowest() - (run_low + (idle_low - run_low) * w))      # braking feet stay on the ground: no flight
    rest = arm.data.bones["Hips"].matrix_local.to_3x3().transposed()
    for i, f in enumerate(out):
        o = sum(off[max(0, min(N, i + k))] for k in (-2, -1, 0, 1, 2)) / 5 * (1 - sm(length - 0.15, length, i / FPS))
        f["Hips"] = (f["Hips"][0] - rest @ Vector((0, 0, o)), f["Hips"][1])
    print("CLIP   stop made from the run: %.2f s, brakes in %.2f s, leans back %.0f deg, hips moved at most %.3f m to the ground"
          % (length, brake, math.degrees(lean), max(abs(x) for x in off)))
    return out


def store(name, frames):
    act = bpy.data.actions.new("C_" + name)
    arm.animation_data.action = act
    last = {}
    for i, f in enumerate(frames):
        for b in arm.pose.bones:
            q = f[b.name][1].copy()
            if b.name in last and last[b.name].dot(q) < 0:
                q.negate()
            last[b.name] = q
            b.rotation_quaternion = q
            b.keyframe_insert('rotation_quaternion', frame=i)
        hb = arm.pose.bones["Hips"]
        hb.location = f["Hips"][0]
        hb.keyframe_insert('location', frame=i)
    act.use_fake_user = True
    arm.animation_data.action = None
    t = arm.animation_data.nla_tracks.new()
    t.name = name
    t.strips.new(name, 0, act)
    t.mute = True


def load_m2m(clip, fps=24):
    """Brings in the Mesh2Motion skeleton with its clip, stretched from its own rate (fps) to FPS.
    "mocap/<name>" are their motion-capture files (motion-capture/animations/human), the rest their hand-made rigs/human clips."""
    folder, file = clip.rsplit("/", 1)
    folder = M2M_MOCAP if folder == "mocap" else os.path.join(M2M, folder)

    def append():
        with bpy.data.libraries.load(os.path.join(folder, "animation-human-%s.blend" % file), link=False) as (src, dst):
            dst.objects = ["Armature"]
        sc.collection.objects.link(dst.objects[0])
    obs, acts = new_objects(append)
    s = [o for o in obs if o.type == 'ARMATURE'][0]
    act = s.animation_data.action
    k = sc.render.fps / fps
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for p in fc.keyframe_points:
                        p.co.x, p.handle_left.x, p.handle_right.x = p.co.x * k, p.handle_left.x * k, p.handle_right.x * k
                    fc.update()
    if act.use_frame_range:
        act.frame_start, act.frame_end = act.frame_start * k, act.frame_end * k
    return obs, acts, s


def m2m_frames(clip, fps):
    obs, acts, s = load_m2m(clip, fps)
    Retarget(arm, s, M2M_BONE.get).run("tmp", s.animation_data.action)
    for a in acts:
        bpy.data.actions.remove(a)
    for o in obs:
        bpy.data.objects.remove(o)
    arm.animation_data.nla_tracks.remove(arm.animation_data.nla_tracks["tmp"])
    act = bpy.data.actions["H_tmp"]
    frames = sample(act)
    bpy.data.actions.remove(act)
    return frames


only = {}                                                                # hand pose clip -> the hand whose fingers it keeps
facts = {}                                                               # clip -> length and blow, for data/clips.json
made = {}                                                                # finished frames, for clips made from others
for name, c in CLIPS[NAME].items():
    if "made" in c:
        frames = make_stop(made[c["run"]], made[c["idle"]])
        v, low = speed(frames)
        print("CLIP %-16s %3d frames %.2f s  %.2f m/s  lowest toe %.3f" % (name, len(frames) - 1, (len(frames) - 1) / FPS, v, low))
        facts[name] = {"length": round((len(frames) - 1) / FPS, 3)}
        store(name, frames)
        continue
    if "m2m" in c:
        frames = m2m_frames(c["m2m"], c.get("fps", 24))
    else:
        obs, acts = new_objects(lambda: bpy.ops.import_scene.fbx(filepath=os.path.join(MIX, c["file"] + ".fbx")))
        s = [o for o in obs if o.type == 'ARMATURE'][0]
        have = {b.name for b in s.data.bones}

        def mixamo(n, have=have):
            if n.endswith("HandEnd"):                    # lines the hand up with the middle finger: a straight wrist (as for Mesh2Motion)
                n = n[:-3] + "Middle1"
            return ('mixamorig:' + n) if 'mixamorig:' + n in have else None
        Retarget(arm, s, mixamo).run("tmp", s.animation_data.action)
        for o in obs:
            bpy.data.objects.remove(o)
        arm.animation_data.nla_tracks.remove(arm.animation_data.nla_tracks["tmp"])
        act = bpy.data.actions["H_tmp"]
        frames = sample(act)
        bpy.data.actions.remove(act)
    if "then" in c:                                                      # the strike runs on into its recovery clip
        more = m2m_frames(c["then"][0], 24)
        frames = frames[round(c["cut"][0] * FPS):round(c["cut"][1] * FPS) + 1] + more[:round(c["then"][1] * FPS) + 1]
        print("CLIP %-16s %s, then %s up to %.2f s" % (name, c["m2m"], c["then"][0], c["then"][1]))
        c = {k: v for k, v in c.items() if k != "cut"}
    if c.get("still"):                                                   # a single pose of the whole body
        frames = [frames[0], frames[0]]
    if "pose" in c:
        at = round(c["pose"] * FPS)
        frames = [frames[at], frames[at]]
        only[name] = c["only"]
        print("CLIP %-16s hand pose, frame %d of the source, %s fingers only" % (name, at, c["only"]))
        store(name, frames)
        facts[name] = {"length": round(1 / FPS, 3)}
        continue
    if "cut" in c:
        frames = frames[round(c["cut"][0] * FPS):round(c["cut"][1] * FPS) + 1]
    loop = name.endswith("-loop")
    if "close" in c:
        m = round(c["close"] * FPS)
        n = len(frames) - 1
        gap = max(frames[n][b][1].rotation_difference(frames[0][b][1]).angle for b in frames[0])
        for i in range(n - m, n + 1):
            t = (i - (n - m)) / m
            frames[i] = lerp_pose(frames[i], frames[0], t * t * (3 - 2 * t))
        print("CLIP %-16s closed into a loop over its last %.2f s (ends were %.0f deg apart at most)" % (name, c["close"], math.degrees(gap)))
    on_the_spot(frames, loop or "sway" in c)
    if loop and "idle" not in name:
        frames = from_left_contact(frames)
    if "straight" in c:
        straight(frames)
    if "stride" in c:
        longer_steps(frames, c["stride"])
    v, low = speed(frames)
    if low > .027:                                                       # floats: put it on the ground
        rest = arm.data.bones["Hips"].matrix_local.to_3x3()
        for f in frames if not loop else frames[:-1]:
            f["Hips"] = (f["Hips"][0] - rest.transposed() @ Vector((0, 0, low - .027)), f["Hips"][1])
    print("CLIP %-16s %3d frames %.2f s  %.2f m/s  lowest toe %.3f" % (name, len(frames) - 1, (len(frames) - 1) / FPS, v, low))
    facts[name] = {"length": round((len(frames) - 1) / FPS, 3)}
    if c.get("attack"):
        at, reach, limb = blow(frames, c["attack"] if isinstance(c["attack"], str) else None)
        facts[name]["hit"] = round(at / FPS, 3)
        print("CLIP %-16s blow at frame %d = %.3f s (%s %.2f m out)" % (name, at, at / FPS, limb, reach))
    if c.get("shot"):
        at, kick = recoil(frames)
        facts[name]["hit"] = round(at / FPS, 3)
        print("CLIP %-16s shot at frame %d = %.3f s (hand thrown back %.3f m in a frame)" % (name, at, at / FPS, kick))
    if "turn" in name:
        print("CLIP %-16s turns %.0f deg, from %.2f s to %.2f s" % ((name,) + turned(frames)))
    store(name, frames)
    made[name] = frames
for b in arm.pose.bones:
    b.location = (0, 0, 0)
    b.rotation_quaternion = (1, 0, 0, 0)

tmp = os.path.join(HEROES, NAME + "_clips.glb")
bpy.ops.object.select_all(action='DESELECT')
for o in [arm] + [o for o in arm.children if o.type == 'MESH']:
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=tmp, export_format='GLB', use_selection=True, export_yup=True, export_animations=True,
                          export_animation_mode='NLA_TRACKS', export_optimize_animation_size=True)


# ---------------------------------------------------------------- into the finished model
def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    at = 28 + n
    return j, [b[at + v.get("byteOffset", 0):at + v.get("byteOffset", 0) + v["byteLength"]] for v in j["bufferViews"]]


def merge(dst, src):
    j, data = read(dst)
    k, more = read(src)
    for a in k["animations"]:                    # hand poses: the exporter samples every bone; keep the fingers of that hand only
        if a["name"] in only:
            keep = [ch for ch in a["channels"] if k["nodes"][ch["target"]["node"]]["name"] in FINGER_NAMES
                    and k["nodes"][ch["target"]["node"]]["name"].startswith(only[a["name"]])]
            assert keep, "%s: the model has no %s finger bones; run hero_fingers.py first" % (a["name"], only[a["name"]])
            used = sorted({ch["sampler"] for ch in keep})
            a["samplers"] = [a["samplers"][o] for o in used]
            for ch in keep:
                ch["sampler"] = used.index(ch["sampler"])
            a["channels"] = keep
    fresh = {a["name"] for a in k["animations"]}
    node = {n["name"]: i for i, n in enumerate(j["nodes"])}
    for n in k["nodes"]:
        if n["name"] in node and "mesh" not in n:
            m = j["nodes"][node[n["name"]]]
            for key in ("translation", "rotation", "scale"):
                d = max((abs(x - y) for x, y in zip(m.get(key) or [], n.get(key) or [])), default=0.0)
                assert (key in m) == (key in n) and d < 1e-4, "rest pose differs: %s %s" % (n["name"], key)
    # Clips of an earlier run go, with the data only they use: every "mc_" clip is this script's, so one taken out of CLIPS goes too
    j["animations"] = [a for a in j["animations"] if a["name"] not in fresh and not a["name"].startswith("mc_")]
    moved = {}
    for a in k["animations"]:
        for s in a["samplers"]:
            for key in ("input", "output"):
                i = s[key]
                if i not in moved:
                    acc = dict(k["accessors"][i])
                    v = dict(k["bufferViews"][acc["bufferView"]])
                    v.pop("byteOffset", None)
                    assert "byteStride" not in v and not acc.get("byteOffset")
                    data.append(more[acc["bufferView"]])
                    j["bufferViews"].append(v)
                    acc["bufferView"] = len(j["bufferViews"]) - 1
                    j["accessors"].append(acc)
                    moved[i] = len(j["accessors"]) - 1
                s[key] = moved[i]
        for ch in a["channels"]:
            ch["target"]["node"] = node[k["nodes"][ch["target"]["node"]]["name"]]
        j["animations"].append(a)

    used = {s[x] for a in j["animations"] for s in a["samplers"] for x in ("input", "output")}
    used |= {s["inverseBindMatrices"] for s in j["skins"]}
    prims = [p for m in j["meshes"] for p in m["primitives"]]
    for p in prims:
        assert "targets" not in p
        used |= set(p["attributes"].values()) | {p["indices"]}
    an = {o: i for i, o in enumerate(sorted(used))}
    acc = [j["accessors"][o] for o in sorted(used)]
    views = sorted({a["bufferView"] for a in acc} | {im["bufferView"] for im in j["images"]})
    vn = {o: i for i, o in enumerate(views)}
    for x in acc + j["images"]:
        x["bufferView"] = vn[x["bufferView"]]
    for a in j["animations"]:
        for s in a["samplers"]:
            s["input"], s["output"] = an[s["input"]], an[s["output"]]
    for p in prims:
        p["indices"] = an[p["indices"]]
        p["attributes"] = {x: an[y] for x, y in p["attributes"].items()}
    for s in j["skins"]:
        s["inverseBindMatrices"] = an[s["inverseBindMatrices"]]
    j["accessors"] = acc
    j["bufferViews"] = [j["bufferViews"][o] for o in views]
    out = bytearray()
    for v, o in zip(j["bufferViews"], views):
        out += b"\0" * (-len(out) % 4)
        v["buffer"], v["byteOffset"], v["byteLength"] = 0, len(out), len(data[o])
        out += data[o]
    out += b"\0" * (-len(out) % 4)
    j["buffers"][0]["byteLength"] = len(out)
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    with open(dst, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(t) + len(out)) + struct.pack("<I4s", len(t), b"JSON") + t
                + struct.pack("<I4s", len(out), b"BIN\0") + bytes(out))
    print("MERGED", os.path.basename(dst), os.path.getsize(dst), "animations", len(j["animations"]))


def write_facts():
    """data/clips.json: this person's clips replace the ones written last time; other people and "_about" stay."""
    with open(CLIP_FACTS, encoding="utf-8") as f:
        d = json.load(f)
    for clip, old in d.get(NAME, {}).items():                           # "speed" is measured elsewhere (clip_speeds.gd): keep it
        if clip in facts and "speed" in old and "speed" not in facts[clip]:
            facts[clip]["speed"] = old["speed"]
    d[NAME] = facts
    rows = []
    for key, val in d.items():
        if key == "_about":
            rows.append("\t%s: %s" % (json.dumps(key), json.dumps(val, ensure_ascii=False)))
        else:
            clips = ",\n".join("\t\t%s: %s" % (json.dumps(n), json.dumps(v)) for n, v in val.items())
            rows.append("\t%s: {\n%s\n\t}" % (json.dumps(key), clips))
    with open(CLIP_FACTS, "w", encoding="utf-8", newline="\n") as f:
        f.write("{\n" + ",\n".join(rows) + "\n}\n")
    print("FACTS", NAME, json.dumps(facts))


if "--keep" not in sys.argv:
    merge(os.path.join(ROOT, "assets", "models", "people", "hero_%s.glb" % NAME), tmp)
    write_facts()
