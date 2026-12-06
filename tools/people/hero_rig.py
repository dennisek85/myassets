"""The named people's skeleton and how clips are moved onto it. Shared by build_hero.py, hero_fingers.py and hero_clips.py.
Import only: it builds nothing. (Blender scripts run with -P do not see their own folder; each adds it to sys.path first.)

BONES      the body: (bone, the joint its tail sits on, parent), Mixamo names, made by build_hero.py
FINGERS    thumb and four fingers, three bones each ('4' is only the tip), added later by hero_fingers.py
M2M_BONE   our bone -> the Mesh2Motion bone that drives it (their rigs and their motion-capture files use the same names)
Retarget   copies how far every bone turned from its rest pose, in world space"""
import bpy
from mathutils import Matrix, Vector

BONES = [('Hips', 'Spine', None), ('Spine', 'Spine1', 'Hips'), ('Spine1', 'Spine2', 'Spine'), ('Spine2', 'Neck', 'Spine1'),
         ('Neck', 'Head', 'Spine2'), ('Head', 'HeadTop_End', 'Neck')]
for q_ in ('Left', 'Right'):
    BONES += [(q_ + 'Shoulder', q_ + 'Arm', 'Spine2'), (q_ + 'Arm', q_ + 'ForeArm', q_ + 'Shoulder'), (q_ + 'ForeArm', q_ + 'Hand', q_ + 'Arm'),
              (q_ + 'Hand', q_ + 'HandEnd', q_ + 'ForeArm'), (q_ + 'UpLeg', q_ + 'Leg', 'Hips'), (q_ + 'Leg', q_ + 'Foot', q_ + 'UpLeg'),
              (q_ + 'Foot', q_ + 'ToeBase', q_ + 'Leg'), (q_ + 'ToeBase', q_ + 'ToeEnd', q_ + 'Foot')]
# Thumb and fingers, three bones each (Mixamo names; '4' is only the tip). build_hero.py does not make them:
# hero_fingers.py adds them afterwards. A person without them simply has none.
FINGERS = []
for q_ in ('Left', 'Right'):
    for f_ in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'):
        FINGERS += [(q_ + 'Hand' + f_ + str(i_), q_ + 'Hand' + f_ + str(i_ + 1), q_ + ('Hand' + f_ + str(i_ - 1) if i_ > 1 else 'Hand'))
                    for i_ in (1, 2, 3)]
FINGER_NAMES = {n_ for n_, t_, p_ in FINGERS}

# Our bone -> Mesh2Motion's. Their clips are keyed on a control rig; these bones follow it and are what we read.
M2M_BONE = {"Hips": "pelvis", "Spine": "spine_01", "Spine1": "spine_02", "Spine2": "spine_03", "Neck": "neck_01", "Head": "head",
            "HeadTop_End": "head_leaf"}
for q_, x_ in (("Left", "l"), ("Right", "r")):
    M2M_BONE.update({q_ + "Shoulder": "clavicle_" + x_, q_ + "Arm": "upperarm_" + x_, q_ + "ForeArm": "lowerarm_" + x_,
                     q_ + "Hand": "hand_" + x_, q_ + "HandEnd": "middle_01_" + x_,   # lines the hand up too: a straight wrist
                     q_ + "UpLeg": "thigh_" + x_, q_ + "Leg": "calf_" + x_, q_ + "Foot": "foot_" + x_,
                     q_ + "ToeBase": "ball_" + x_})
    for f_ in ("Thumb", "Index", "Middle", "Ring", "Pinky"):                     # fingers (hero_fingers.py); 4 = the tip
        M2M_BONE.update({q_ + "Hand" + f_ + str(i_): "%s_%02d_%s" % (f_.lower(), i_, x_) for i_ in (1, 2, 3)})
        M2M_BONE[q_ + "Hand" + f_ + "4"] = "%s_04_leaf_%s" % (f_.lower(), x_)


class Retarget:
    """Copies how far every bone turned from its rest pose, in world space; arms and legs first line up their directions."""

    def __init__(self, arm, src, bone_of):
        self.arm, self.src, self.of = arm, src, bone_of
        self.bones = [b for b in BONES + FINGERS if b[0] in arm.data.bones]
        self.parent = {n: p for n, t_, p in self.bones}
        self.T = {b.name: arm.matrix_world @ b.matrix_local for b in arm.data.bones}
        self.S = {b.name: src.matrix_world @ b.matrix_local for b in src.data.bones}
        self.hs = self.T['Hips'].translation.z / self.S[bone_of('Hips')].translation.z
        self.A = {}
        for n, t_, p in self.bones:
            q = self.T[n].to_quaternion(); s = bone_of(n); e = bone_of(t_)
            # 'Hand' is in every finger's name too: fingers line up with their own source bones the same way
            if s and e and e != s and any(k in n for k in ('Arm', 'Hand', 'Leg')) and 'Shoulder' not in n:
                d = (self.S[e].translation - self.S[s].translation).normalized()
                q = (q @ Vector((0, 1, 0))).rotation_difference(d) @ q
            self.A[n] = q

    def turn(self, n):
        s = self.of(n)
        if s:
            return (self.src.matrix_world @ self.src.pose.bones[s].matrix).to_quaternion() @ self.S[s].to_quaternion().inverted()
        if n in FINGER_NAMES:                            # no finger in the clip: the finger keeps its rest pose (relaxed) on the hand
            return self.turn(self.parent[n])
        a, b = self.turn('Spine'), self.turn('Spine2')   # Spine1 has no twin in the old skeleton
        return a.slerp(b, .5)

    def run(self, name, action, step=1):
        sc = bpy.context.scene
        self.src.animation_data_create(); self.src.animation_data.action = action
        if hasattr(self.src.animation_data, "action_slot") and action.slots:
            self.src.animation_data.action_slot = action.slots[0]
        f0, f1 = action.frame_range
        f0, f1 = int(round(f0)), int(round(f1))
        act = bpy.data.actions.new("H_" + name); self.arm.animation_data_create(); self.arm.animation_data.action = act
        last = {}; hips = self.of('Hips')
        for fr in range(f0, f1 + 1, step):
            sc.frame_set(fr); M = {}
            for n, t_, p in self.bones:
                q = self.turn(n) @ self.A[n]
                if p:
                    loc = M[p] @ (self.T[p].inverted() @ self.T[n].translation)
                else:
                    d = (self.src.matrix_world @ self.src.pose.bones[hips].matrix).translation - self.S[hips].translation
                    loc = self.T[n].translation + d * self.hs
                M[n] = Matrix.LocRotScale(loc, q, None)
                basis = ((self.T[p].inverted() @ self.T[n]).inverted() @ (M[p].inverted() @ M[n])) if p else self.T[n].inverted() @ M[n]
                bq = basis.to_quaternion()
                if n in last and last[n].dot(bq) < 0:
                    bq.negate()
                last[n] = bq
                pb = self.arm.pose.bones[n]; pb.rotation_mode = 'QUATERNION'
                pb.rotation_quaternion = bq; pb.keyframe_insert('rotation_quaternion', frame=fr - f0)
                if not p:
                    pb.location = basis.translation; pb.keyframe_insert('location', frame=fr - f0)
        act.use_fake_user = True
        self.arm.animation_data.action = None
        tr = self.arm.animation_data.nla_tracks.new(); tr.name = name
        tr.strips.new(name, 0, act); tr.mute = True


def new_objects(op):
    """Runs op (an import); returns the objects and actions it made."""
    before = set(bpy.data.objects); acts = set(bpy.data.actions)
    op()
    obs = [o for o in bpy.data.objects if o not in before]
    return obs, [a for a in bpy.data.actions if a not in acts]
