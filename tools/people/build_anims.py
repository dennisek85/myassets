"""All people animations, made from code with leg and arm IK. Exports assets/models/people/people_anims.glb.
blender -b --factory-startup -P art_src/people/build_anims.py

Every animation is in place, facing +z. Seats and vehicles, measured from the ground below the rider:
chair seat 0.45; car seat 0.30 with the wheel at (0, 0.72, 0.43); bicycle saddle (0, 0.95, -0.20), cranks (0, 0.29, 0.10)
radius 0.17, grips (+-0.26, 1.06, 0.44); e-scooter deck 0.13, grips (+-0.20, 1.08, 0.36); moped saddle (0, 0.76, -0.22),
floor 0.26, grips (+-0.30, 0.98, 0.40)."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Quaternion, Vector
import people_kit as K

V = Vector
pi, sin, cos, rad = math.pi, math.sin, math.cos, math.radians
REST = {n: V(h) for n, (h, t, p) in K.JOINTS.items()}
TAIL = {n: V(t) for n, (h, t, p) in K.JOINTS.items()}
PAR = {n: p for n, (h, t, p) in K.JOINTS.items()}
ORDER = list(K.JOINTS)
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
I3 = Matrix.Identity(3)


def R(pitch=0, yaw=0, roll=0):
    """Degrees. pitch + leans forward, yaw + turns left, roll + lifts the left side."""
    return Matrix.Rotation(rad(yaw), 3, 'Y') @ Matrix.Rotation(rad(pitch), 3, 'X') @ Matrix.Rotation(rad(roll), 3, 'Z')


def frame(d, pole):
    y = d.normalized()
    z = pole - y * pole.dot(y)
    z = z.normalized() if z.length > 1e-6 else V((0, 0, 1))
    x = y.cross(z)
    return Matrix((x, y, z)).transposed()


def sg(s):
    return 1 if s == "L" else -1


class Pose:
    def __init__(self):
        self.hip, self.e, self.foot, self.hand, self.armfk = V((0, 0, 0)), {}, {}, {}, {}
        self.wrist, self.curl = {}, {"L": 25, "R": 25}
        self.stand()

    def stand(self, w=0.10):
        for s in "LR":
            self.foot[s] = (V((sg(s) * w, 0.085, -0.015)), 0, sg(s) * 6, V((sg(s) * 0.12, 0, 1)))
            self.arm(s)

    def rot(self, bone, pitch=0, yaw=0, roll=0):
        self.e[bone] = R(pitch, yaw, roll)
        return self

    def feet(self, s, x, y, z, pitch=0, yaw=None, knee=None):
        """Ankle position; y = 0.085 stands flat on the ground."""
        self.foot[s] = (V((x, y, z)), pitch, sg(s) * 6 if yaw is None else yaw, V(knee) if knee else V((sg(s) * 0.12, 0, 1)))
        return self

    def arm(self, s, swing=0, out=8, elbow=14, twist=0):
        """Swing + forward, out = away from the body, elbow = bend, twist + turns the hand inwards."""
        self.armfk[s] = (swing, out, elbow, twist)
        self.hand.pop(s, None)
        return self

    def reach(self, s, x, y, z, pole=None, fingers=None, thumb=None):
        """Wrist goes to a point. fingers, thumb: directions for the hand."""
        self.hand[s] = (V((x, y, z)), V(pole) if pole else V((sg(s) * 0.5, -0.8, -0.5)), V(fingers) if fingers else None, V(thumb) if thumb else None)
        return self

    def grip(self, *pairs):
        for s, c in pairs:
            self.curl[s] = c
        return self

    def solve(self):
        D, P = {}, {}
        for b in ORDER:
            par = PAR[b]
            if par is None:
                D[b], P[b] = I3.copy(), REST[b].copy()
                continue
            if b.split(".")[0] in ("thigh", "shin", "foot", "arm", "fore", "hand", "fingers"):
                continue
            P[b] = P[par] + D[par] @ (REST[b] - REST[par])
            if b == "hips":
                P[b] = P[b] + self.hip
            D[b] = D[par] @ self.e.get(b, I3)
        for s in "LR":
            self.two(D, P, "thigh." + s, "shin." + s, "foot." + s, self.foot[s][0], self.foot[s][3], V((0, 0, 1)))
            D["foot." + s] = R(self.foot[s][1], self.foot[s][2], 0)
            u, f, h = "arm." + s, "fore." + s, "hand." + s
            P[u] = P["clav." + s] + D["clav." + s] @ (REST[u] - REST["clav." + s])
            k = sg(s)
            if s in self.hand:
                tgt, pole, fi, th = self.hand[s]
                self.two(D, P, u, f, h, tgt, pole, V((0, 0, -1)))
                if fi is not None:
                    D[h] = frame(fi, th) @ frame(TAIL[h] - REST[h], V((0, 0, 1))).transposed()
                else:
                    D[h] = D[f] @ self.wrist.get(s, I3)
            else:
                sw, out, el, tw = self.armfk[s]
                D[u] = D["clav." + s] @ R(-sw) @ Matrix.Rotation(rad(k * (out - 28)), 3, 'Z')
                d = (TAIL[u] - REST[u]).normalized()
                D[u] = D[u] @ Matrix.Rotation(rad(-k * tw), 3, d)
                D[f] = D[u] @ Matrix.Rotation(rad(el), 3, d.cross(V((0, 0, 1))).normalized())
                P[f] = P[u] + D[u] @ (REST[f] - REST[u])
                P[h] = P[f] + D[f] @ (REST[h] - REST[f])
                D[h] = D[f] @ self.wrist.get(s, I3)
            b = "fingers." + s
            P[b] = P[h] + D[h] @ (REST[b] - REST[h])
            D[b] = D[h] @ Matrix.Rotation(rad(-k * self.curl[s]), 3, 'Z')
        return D

    def two(self, D, P, up, lo, end, tgt, pole, rpole):
        A = P[PAR[up]] + D[PAR[up]] @ (REST[up] - REST[PAR[up]])
        P[up] = A
        a, b = (REST[lo] - REST[up]).length, (REST[end] - REST[lo]).length
        v = tgt - A
        d = min(max(v.length, 0.08), a + b - 0.0015)
        n = v.normalized()
        ca = max(-1, min(1, (a * a + d * d - b * b) / (2 * a * d)))
        pr = pole - n * pole.dot(n)
        pr = pr.normalized() if pr.length > 1e-5 else V((0, 0, 1))
        knee = A + n * a * ca + pr * a * math.sqrt(max(0, 1 - ca * ca))
        e = A + n * d
        D[up] = frame(knee - A, pr) @ frame(REST[lo] - REST[up], rpole).transposed()
        D[lo] = frame(e - knee, pr) @ frame(REST[end] - REST[lo], rpole).transposed()
        P[lo], P[end] = knee, e


def wave(t, k=1, ph=0.0):
    return sin(2 * pi * (t * k + ph))


def ease(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


def bump(t, a, b, c, d):
    """0 before a, 1 from b to c, 0 after d."""
    return ease((t - a) / (b - a)) * (1 - ease((t - c) / (d - c)))


def mix(a, b, k):
    return a + (b - a) * k


A = {}


def anim(name, seconds, loop=True):
    def deco(fn):
        A[name] = (seconds, loop, fn)
        return fn
    return deco


def cold(p, t, k=1.0):
    """Shoulders up, small breathing."""
    b = wave(t) * 0.8 * k
    p.rot("spine", 2 + b * 0.5).rot("chest", 4 + b).rot("neck", 4).rot("head", -5 - b * 0.5)
    p.rot("clav.L", 0, 0, 5 + b * 0.8).rot("clav.R", 0, 0, -5 - b * 0.8)
    return p


# ---------------------------------------------------------------------------- standing
@anim("idle", 3.2)
def _(t):
    p = cold(Pose(), t)
    p.hip = V((0.012 * wave(t), -0.014 - 0.004 * wave(t, 2), 0))
    p.rot("hips", 0, 0, 1.2 * wave(t))
    p.rot("head", -4, 6 * wave(t, 1, 0.2))
    p.arm("L", 2 + 1.5 * wave(t), 5, 20).arm("R", 1 - 1.5 * wave(t), 5, 22)
    return p


@anim("idle_cold", 2.4)
def _(t):
    """Hands in the pockets, shifting weight."""
    p = cold(Pose(), t, 1.5)
    w = wave(t)
    p.hip = V((0.030 * w, -0.02 - 0.010 * abs(w), 0))
    p.rot("hips", 0, 0, 3 * w).rot("spine", 4, 0, -2 * w)
    p.rot("clav.L", 0, 0, 10).rot("clav.R", 0, 0, -10).rot("head", 4, 5 * wave(t, 1, 0.25))
    for s in "LR":
        lift = max(0, (-w if s == "L" else w) - 0.3) * 0.05
        p.feet(s, sg(s) * 0.095, 0.085 + lift, -0.015, lift * 250)
        p.reach(s, sg(s) * 0.185 + 0.02 * w, 0.93, 0.10, (sg(s) * 0.9, -0.1, -0.6), (-sg(s) * 0.35, -0.9, 0.35), (0, 0.3, 1))
    return p


@anim("wait_phone", 4.0)
def _(t):
    p = cold(Pose(), t)
    p.hip = V((0.02, -0.015, 0))
    p.rot("neck", 14).rot("head", 14, 2 * wave(t))
    p.reach("R", -0.06 + 0.004 * wave(t, 3), 1.20, 0.30, (-0.7, -0.8, -0.1), (0.35, 0.65, 0.6), (0.7, 0.2, -0.5)).grip(("R", 65))
    p.reach("L", 0.185, 0.93, 0.10, (0.9, -0.1, -0.6), (-0.35, -0.9, 0.35), (0, 0.3, 1))
    return p


@anim("phone_call", 3.6)
def _(t):
    p = cold(Pose(), t)
    p.rot("head", 2, 8 * wave(t), -8)
    p.reach("R", -0.125, 1.56, 0.03, (-0.8, -0.5, -0.2), (0.1, 0.95, 0.1), (0.2, 0.0, 1)).grip(("R", 70))
    p.arm("L", 25 + 14 * wave(t, 2), 14, 55 + 18 * wave(t, 2, 0.1))
    return p


@anim("smoke", 5.0)
def _(t):
    p = cold(Pose(), t)
    k = bump(t, 0.1, 0.25, 0.4, 0.55)
    p.reach("R", mix(-0.24, -0.05, k), mix(1.02, 1.50, k), mix(0.16, 0.13, k), (-0.8, -0.6, -0.1), (0.4, mix(0.1, 0.7, k), 0.6), (0.3, 0.6, -0.3)).grip(("R", 30))
    p.rot("head", mix(-2, 2, k) - 10 * bump(t, 0.55, 0.62, 0.7, 0.85))
    p.arm("L", -6, 12, 30)
    return p


@anim("talk", 3.6)
def _(t):
    p = cold(Pose(), t)
    p.rot("head", -4 + 3 * wave(t, 3), 5 * wave(t), 3 * wave(t, 2)).rot("chest", 3, 4 * wave(t))
    p.arm("R", 24 + 12 * wave(t, 2), 14, 78 + 18 * wave(t, 2, 0.15), 10).arm("L", 10 + 6 * wave(t, 1, 0.3), 12, 44 + 14 * wave(t, 1, 0.4))
    return p


@anim("argue", 2.4)
def _(t):
    p = cold(Pose(), t)
    p.rot("spine", 8).rot("chest", 6, 8 * wave(t)).rot("head", -8 + 5 * wave(t, 4), 8 * wave(t, 2))
    p.arm("R", 50 + 22 * wave(t, 2), 22, 80 + 22 * wave(t, 2, 0.2)).arm("L", 44 + 22 * wave(t, 2, 0.4), 24, 82 + 20 * wave(t, 2, 0.6))
    p.feet("L", 0.12, 0.085, 0.10).feet("R", -0.12, 0.085, -0.12)
    return p


@anim("look_around", 4.0)
def _(t):
    p = cold(Pose(), t)
    y = 52 * wave(t)
    p.rot("chest", 4, y * 0.3).rot("neck", 4, y * 0.3).rot("head", -4, y * 0.5)
    return p


@anim("lean_wall", 4.0)
def _(t):
    """Back against a wall at z = -0.18."""
    p = cold(Pose(), t)
    p.hip = V((0, -0.04, -0.06))
    p.rot("hips", -6).rot("spine", -2).rot("head", 6, 10 * wave(t))
    p.feet("L", 0.10, 0.085, 0.14).feet("R", -0.09, 0.32, -0.14, 55, None, (-0.1, 0, 1))
    for s in "LR":
        p.reach(s, sg(s) * 0.185, 0.90, 0.06, (sg(s) * 0.9, -0.1, -0.6), (-sg(s) * 0.35, -0.9, 0.35), (0, 0.3, 1))
    return p


@anim("arms_crossed", 3.6)
def _(t):
    p = cold(Pose(), t)
    p.reach("L", -0.10, 1.17, 0.20, (0.9, -0.6, 0.1), (-0.8, 0.1, -0.1), (0, 1, 0.3)).reach("R", 0.10, 1.21, 0.17, (-0.9, -0.6, 0.1), (0.8, -0.1, -0.1), (0, 1, 0.3))
    p.hip = V((0.02 * wave(t), -0.012, 0))
    return p


# ---------------------------------------------------------------------------- moving
def gait(t, period, speed, duty, hipy, lift, lean, arm_sw, elbow, bob, twist=8, width=0.08, toe=0.0):
    p = Pose()
    half = speed * period * duty / 2
    for s in "LR":
        u = (t + (0.0 if s == "L" else 0.5)) % 1.0
        if u < duty:
            q = u / duty
            z = half * (1 - 2 * q)
            y = 0.085 + 0.05 * max(0, q - 0.72) / 0.28
            pitch = mix(-14, 0, min(1, q / 0.2)) if speed < 3 else mix(-4, 0, min(1, q / 0.2))
            pitch += 34 * max(0, q - 0.65) / 0.35
        else:
            q = (u - duty) / (1 - duty)
            z = -half + 2 * half * ease(q) - 0.10 * sin(pi * q) * (speed > 3)
            y = 0.085 + 0.05 * (1 - q) + lift * sin(pi * min(1, q * 1.05)) ** 0.9
            pitch = mix(34, -14 if speed < 3 else -4, ease(q)) + 30 * sin(pi * q) * (speed > 3)
        p.feet(s, sg(s) * width, y, z - 0.015 + toe, pitch, sg(s) * 4)
    ph = 2 * pi * t
    p.hip = V((0.012 * sin(ph), hipy - 0.96 + bob * -cos(2 * ph), 0))
    p.rot("hips", lean * 0.3, -twist * cos(ph), 2.5 * sin(ph)).rot("spine", lean * 0.35, twist * 0.7 * cos(ph), -1.5 * sin(ph))
    p.rot("chest", lean * 0.35, twist * 0.9 * cos(ph)).rot("neck", -lean * 0.3).rot("head", -lean * 0.5, -twist * 0.4 * cos(ph))
    for s in "LR":
        c = cos(ph) * (-1 if s == "L" else 1)
        p.arm(s, arm_sw * c + elbow * 0.12, 10 if speed < 3 else 14, elbow + elbow * 0.25 * c, 12)
    return p


@anim("walk", 1.06)
def _(t):
    return gait(t, 1.06, 1.45, 0.60, 0.935, 0.055, 4, 24, 20, 0.014)


@anim("walk_cold", 1.06)
def _(t):
    p = gait(t, 1.06, 1.45, 0.60, 0.93, 0.05, 8, 0, 20, 0.012)
    p.rot("clav.L", 0, 0, 10).rot("clav.R", 0, 0, -10).rot("head", 6)
    for s in "LR":
        p.reach(s, sg(s) * 0.185, 0.93, 0.10, (sg(s) * 0.9, -0.1, -0.6), (-sg(s) * 0.35, -0.9, 0.35), (0, 0.3, 1))
    return p


@anim("walk_old", 1.3)
def _(t):
    p = gait(t, 1.3, 0.7, 0.66, 0.915, 0.03, 16, 12, 30, 0.008, 5)
    return p


@anim("walk_tired", 1.2)
def _(t):
    p = gait(t, 1.2, 1.1, 0.64, 0.925, 0.04, 12, 12, 14, 0.012)
    p.rot("head", 18).rot("neck", 10)
    return p


@anim("jog", 0.66)
def _(t):
    return gait(t, 0.66, 5.4, 0.24, 0.905, 0.17, 12, 38, 80, 0.028, 10)


@anim("run", 0.52)
def _(t):
    return gait(t, 0.52, 8.4, 0.19, 0.885, 0.27, 20, 56, 92, 0.032, 13)


@anim("run_panic", 0.48)
def _(t):
    p = gait(t, 0.48, 7.5, 0.2, 0.885, 0.24, 14, 0, 90, 0.03, 10)
    for s in "LR":
        c = wave(t, 1, 0 if s == "L" else 0.5)
        p.arm(s, 75 + 25 * c, 40, 70 + 20 * c)
    p.rot("head", -14, 25 * wave(t))
    return p


@anim("sneak", 1.2)
def _(t):
    p = gait(t, 1.2, 1.3, 0.58, 0.72, 0.07, 34, 14, 70, 0.012, 8, 0.12)
    p.rot("head", -24, 14 * wave(t)).rot("neck", -8)
    return p


@anim("crouch_idle", 3.0)
def _(t):
    p = Pose()
    p.hip = V((0, -0.34 + 0.006 * wave(t), -0.04))
    p.rot("hips", 16).rot("spine", 10).rot("chest", 8).rot("neck", -10).rot("head", -14, 20 * wave(t))
    p.feet("L", 0.12, 0.085, 0.12).feet("R", -0.13, 0.13, -0.22, 28)
    p.arm("L", 40, 14, 70).arm("R", 30, 14, 80)
    return p


@anim("strafe_left", 0.8)
def _(t):
    p = cold(Pose(), t)
    for s in "LR":
        u = (t + (0.0 if s == "L" else 0.5)) % 1
        x = mix(0.20, -0.12, u / 0.6) if u < 0.6 else mix(-0.12, 0.20, ease((u - 0.6) / 0.4))
        y = 0.085 + (0.07 * sin(pi * (u - 0.6) / 0.4) if u > 0.6 else 0)
        p.feet(s, x + sg(s) * 0.09, y, 0.0)
    p.hip = V((0, -0.05 + 0.01 * wave(t, 2), 0))
    p.arm("L", 20, 16, 50).arm("R", 20, 16, 50)
    return p


@anim("strafe_right", 0.8)
def _(t):
    return A["strafe_left"][2](1 - t)


@anim("jump", 0.8, False)
def _(t):
    p = Pose()
    c = bump(t, 0, 0.15, 0.2, 0.32) + bump(t, 0.68, 0.78, 0.84, 1.0)
    up = bump(t, 0.25, 0.4, 0.55, 0.75)
    p.hip = V((0, -0.16 * c, 0))
    p.rot("spine", 16 * c - 4 * up).rot("chest", 8 * c)
    for s in "LR":
        p.feet(s, sg(s) * 0.11, 0.085 + 0.14 * up, 0.05 * up * sg(s), 35 * up)
        p.arm(s, -40 * c + 70 * up, 14 + 20 * up, 30 + 40 * up)
    return p


@anim("climb_low", 1.2, False)
def _(t):
    """Vault over something about a metre high."""
    p = Pose()
    k = bump(t, 0.05, 0.35, 0.6, 0.95)
    p.hip = V((0, 0.25 * k, 0))
    p.rot("hips", 30 * k, 0, 12 * k).rot("chest", 15 * k)
    for s in "LR":
        p.reach(s, sg(s) * 0.22, mix(0.85, 1.0, k), mix(0.1, 0.42, k), (sg(s), 0, -0.5))
        q = bump(t, 0.2 + 0.1 * (s == "R"), 0.45, 0.65, 0.95)
        p.feet(s, sg(s) * 0.12, 0.085 + 0.75 * q, 0.05 + 0.15 * q, 30 * q, None, (sg(s) * 0.6, 0.2, 1))
    return p


@anim("fall", 0.9)
def _(t):
    p = Pose()
    p.rot("spine", -6).rot("head", -8)
    for s in "LR":
        p.arm(s, 30 + 25 * wave(t, 1, 0.5 * (s == "L")), 75, 40)
        p.feet(s, sg(s) * 0.13, 0.25 + 0.08 * wave(t, 1, 0.5 * (s == "L")), 0.1, 30)
    return p


# ---------------------------------------------------------------------------- seats and vehicles
def seat(p, y, z=0.0, recline=-8):
    p.hip = V((0, y + 0.09 - 0.96, z))
    p.rot("hips", recline).rot("spine", -recline * 0.3).rot("chest", 4).rot("head", 2)
    return p


@anim("sit_chair", 3.6)
def _(t):
    p = seat(Pose(), 0.45, 0, -4)
    p.rot("spine", 8 + wave(t) * 0.6).rot("head", 2, 8 * wave(t))
    for s in "LR":
        p.feet(s, sg(s) * 0.13, 0.085, 0.44)
        p.reach(s, sg(s) * 0.13, 0.64, 0.30, (sg(s), -0.3, -0.6), (-sg(s) * 0.1, -0.3, 0.9), (-sg(s) * 0.9, 0.2, 0))
    return p


@anim("sit_bench", 4.0)
def _(t):
    """Leaning forward, elbows on the knees."""
    p = seat(Pose(), 0.45, 0, 14)
    p.rot("spine", 22 + wave(t)).rot("chest", 10).rot("neck", -8).rot("head", -6, 14 * wave(t))
    for s in "LR":
        p.feet(s, sg(s) * 0.18, 0.085, 0.40, 0, sg(s) * 14, (sg(s) * 0.5, 0, 1))
        p.reach(s, sg(s) * 0.05, 0.66, 0.56, (sg(s), -0.6, -0.2), (-sg(s) * 0.5, -0.5, 0.7), (-sg(s) * 0.2, 0.8, 0.2))
    return p


def drive(t, steer=0.0, wheel=True):
    p = seat(Pose(), 0.30, 0, -18)
    p.rot("spine", 6).rot("chest", 6).rot("neck", 4).rot("head", 2 + wave(t) * 0.6, steer * 14)
    p.feet("L", 0.13, 0.12, 0.66, -18).feet("R", -0.11, 0.13, 0.70, -22 + 4 * wave(t))
    if wheel:
        for s in "LR":
            a = rad(90 * (1 if s == "L" else -1) * 0.75 + steer * 35)
            p.reach(s, sin(a) * 0.185, 0.72 + cos(a) * 0.17, 0.40 - cos(a) * 0.05, (sg(s) * 0.9, -0.8, 0), (-sg(s) * 0.3, 0.5, 0.8), (-sg(s) * 0.7, 0.7, 0))
            p.grip((s, 80))
    return p


@anim("drive", 2.4)
def _(t):
    return drive(t)


@anim("drive_left", 1.6)
def _(t):
    return drive(t, 1.0 + 0.05 * wave(t))


@anim("drive_right", 1.6)
def _(t):
    return drive(t, -1.0 + 0.05 * wave(t))


@anim("drive_reverse", 2.0)
def _(t):
    p = drive(t)
    p.rot("chest", 4, -34).rot("neck", 0, -24).rot("head", 0, -44)
    p.reach("R", -0.48, 0.92, -0.10, (-0.5, -0.8, 0.4))
    return p


@anim("passenger", 3.2)
def _(t):
    p = drive(t, 0, False)
    p.rot("head", 4, 16 * wave(t))
    for s in "LR":
        p.reach(s, sg(s) * 0.12, 0.50, 0.28, (sg(s), -0.3, -0.5))
    return p


@anim("enter_car", 1.1, False)
def _(t):
    """Ends in drive. Stands to the left of the seat (+x 0.85) at the start."""
    k = ease((t - 0.3) / 0.7)
    p = drive(0)
    q = Pose()
    out = p
    out.hip = V((mix(0.85, 0, k), mix(0, p.hip.y, ease((t - 0.35) / 0.5)), 0))
    out.rot("hips", mix(20 * bump(t, 0.1, 0.4, 0.5, 0.9), -18, k), mix(-50 * bump(t, 0, 0.3, 0.6, 1), 0, k))
    out.rot("spine", mix(0, 6, k) + 22 * bump(t, 0.2, 0.45, 0.55, 0.9)).rot("head", 2 + 14 * bump(t, 0.2, 0.45, 0.6, 0.9))
    kr, kl = ease((t - 0.2) / 0.35), ease((t - 0.6) / 0.35)
    out.feet("R", mix(0.75, -0.11, kr), 0.085 + 0.25 * sin(pi * kr) + 0.045 * kr, mix(0, 0.70, kr), -22 * kr)
    out.feet("L", mix(0.95, 0.13, kl), 0.085 + 0.25 * sin(pi * kl) + 0.035 * kl, mix(0, 0.66, kl), -18 * kl)
    for s in "LR":
        tgt, pole, fi, th = p.hand[s]
        h = ease((t - 0.45) / 0.5)
        start = V((0.85 + sg(s) * 0.25, 0.95 + 0.25 * (s == "L") * bump(t, 0, 0.15, 0.4, 0.6), 0.15 + 0.25 * (s == "L") * bump(t, 0, 0.15, 0.4, 0.6)))
        out.hand[s] = (start.lerp(tgt, h), pole, None, None)
    return out


@anim("exit_car", 1.1, False)
def _(t):
    return A["enter_car"][2](1 - t)


def bike(t, stand=0.0):
    p = Pose()
    p.hip = V((0.012 * wave(t), 0.95 + 0.07 + 0.10 * stand - 0.96, -0.20 + 0.14 * stand))
    p.rot("hips", 26 + 8 * stand, 0, 2.5 * wave(t)).rot("spine", 12).rot("chest", 6).rot("neck", -14).rot("head", -20)
    for s in "LR":
        a = 2 * pi * (t + (0 if s == "L" else 0.5))
        y, z = 0.29 + 0.17 * cos(a), 0.10 + 0.17 * sin(a)
        p.feet(s, sg(s) * 0.11, y + 0.095, z - 0.10, 8 + 14 * sin(a + 0.6), sg(s) * 3, (sg(s) * 0.12, 0.2, 1))
        p.reach(s, sg(s) * 0.26, 1.07, 0.42, (sg(s) * 0.7, -0.7, -0.3), (-sg(s) * 0.25, -0.35, 0.9), (-sg(s) * 0.9, 0.1, -0.1)).grip((s, 85))
    return p


@anim("bike_ride", 0.9)
def _(t):
    return bike(t)


@anim("bike_sprint", 0.6)
def _(t):
    p = bike(t, 1.0)
    p.rot("hips", 38, 0, 7 * wave(t))
    return p


@anim("bike_coast", 3.0)
def _(t):
    p = bike(0.25)
    p.hip += V((0, 0.004 * wave(t), 0))
    p.rot("head", -20, 10 * wave(t))
    return p


@anim("scooter_ride", 2.4)
def _(t):
    """Standing on an e-scooter."""
    p = Pose()
    p.hip = V((0.008 * wave(t), 0.13 - 0.045 + 0.006 * wave(t, 2), -0.10))
    p.rot("hips", 8, -14).rot("spine", 4, 8).rot("chest", 4, 6).rot("neck", -4).rot("head", -8, 6 * wave(t))
    p.feet("L", 0.035, 0.215, 0.06, 0, -8).feet("R", -0.035, 0.215, -0.24, 0, -34, (-0.35, 0, 1))
    for s in "LR":
        p.reach(s, sg(s) * 0.20, 1.10, 0.34, (sg(s) * 0.8, -0.8, -0.2), (-sg(s) * 0.2, -0.3, 0.9), (-sg(s) * 0.9, 0.1, 0)).grip((s, 85))
    return p


@anim("scooter_kick", 0.9)
def _(t):
    p = A["scooter_ride"][2](t)
    z = 0.22 * cos(2 * pi * t)
    y = 0.085 + max(0, 0.16 * sin(2 * pi * t))
    p.feet("R", -0.16, y, z - 0.08, 24 * max(0, -cos(2 * pi * t)), -6)
    p.feet("L", 0.0, 0.215, 0.0, 0, 0)
    p.hip += V((0.02, -0.04 + 0.02 * wave(t), 0))
    return p


@anim("moped_ride", 2.0)
def _(t):
    p = Pose()
    p.hip = V((0, 0.76 + 0.08 - 0.96 + 0.004 * wave(t, 2), -0.22))
    p.rot("hips", 4).rot("spine", 8).rot("chest", 4).rot("neck", -2).rot("head", -8, 8 * wave(t))
    for s in "LR":
        p.feet(s, sg(s) * 0.15, 0.345, 0.16, 0, sg(s) * 8, (sg(s) * 0.45, 0.2, 1))
        p.reach(s, sg(s) * 0.30, 1.0, 0.37, (sg(s) * 0.8, -0.7, -0.2), (-sg(s) * 0.25, -0.2, 0.9), (-sg(s) * 0.9, 0.1, 0)).grip((s, 85))
    return p


@anim("moped_passenger", 2.0)
def _(t):
    p = A["moped_ride"][2](t)
    for s in "LR":
        p.reach(s, sg(s) * 0.17, 0.98, 0.24, (sg(s) * 0.9, -0.5, -0.2), (-sg(s) * 0.7, 0, 0.7), (0, 1, 0))
    return p


@anim("kicksled", 1.1)
def _(t):
    """Standing on the runners of a kick-sled, one foot pushing."""
    p = A["scooter_kick"][2](t)
    for s in "LR":
        p.reach(s, sg(s) * 0.22, 0.98, 0.36, (sg(s) * 0.8, -0.8, -0.2), (-sg(s) * 0.2, -0.3, 0.9), (-sg(s) * 0.9, 0.1, 0)).grip((s, 85))
    return p


# ---------------------------------------------------------------------------- hands and work
@anim("hand_over", 1.5, False)
def _(t):
    """Gives a small thing with the right hand; the item changes hands at 0.75 s."""
    p = cold(Pose(), t, 0)
    k = bump(t, 0.08, 0.42, 0.58, 0.95)
    p.rot("spine", 2 + 5 * k).rot("chest", 4 + 2 * k, 12 * k).rot("head", -4 + 6 * k)
    r = V((-0.25, 0.92, 0.02)).lerp(V((-0.03, 1.08, 0.50)), k)
    p.reach("R", *r, (-0.8, -0.6, -0.3), (0.1 + 0.1 * k, mix(-0.9, -0.05, k), 0.3 + 0.7 * k), (0.5 * k + 0.1, 0.8 * k, 1 - k)).grip(("R", mix(25, 45, k)))
    p.feet("R", -0.10, 0.085, -0.015 + 0.10 * k)
    return p


@anim("receive", 1.5, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.12, 0.45, 0.55, 0.92)
    pocket = bump(t, 0.6, 0.85, 0.9, 1.0)
    p.rot("chest", 4 + 2 * k, 10 * k).rot("head", -4 + 12 * k)
    r = V((-0.25, 0.92, 0.02)).lerp(V((-0.02, 1.05, 0.48)), k).lerp(V((-0.185, 0.95, 0.10)), pocket)
    p.reach("R", *r, (-0.8, -0.6, -0.3), (0.1, mix(-0.9, 0, k), 0.3 + 0.7 * k), (0.9 * k, -0.2, 1 - k)).grip(("R", mix(25, 10, k) + 40 * pocket))
    return p


@anim("hand_over_hidden", 1.3, False)
def _(t):
    """Low, close to the body: a street deal."""
    p = cold(Pose(), t, 0)
    k = bump(t, 0.1, 0.4, 0.6, 0.95)
    p.rot("chest", 6, 16 * k).rot("head", -2, -34 * bump(t, 0.0, 0.2, 0.35, 0.5) + 10 * k)
    r = V((-0.185, 0.93, 0.10)).lerp(V((-0.10, 0.90, 0.34)), k)
    p.reach("R", *r, (-0.8, -0.5, -0.4), (0.2, -0.5, 0.8), (0.8, 0.4, 0)).grip(("R", 60))
    p.reach("L", 0.185, 0.93, 0.10, (0.9, -0.1, -0.6), (-0.35, -0.9, 0.35), (0, 0.3, 1))
    return p


@anim("handshake", 1.8, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.05, 0.25, 0.75, 0.98)
    r = V((-0.25, 0.92, 0.02)).lerp(V((-0.02, 1.02 + 0.035 * wave(t, 4) * k, 0.44)), k)
    p.rot("chest", 4, 10 * k).rot("head", -4 + 4 * k)
    p.reach("R", *r, (-0.8, -0.6, -0.3), (0.15, mix(-0.9, -0.05, k), 0.3 + 0.7 * k), (0.1, 1, 0.1)).grip(("R", 30))
    return p


@anim("count_money", 2.0)
def _(t):
    p = cold(Pose(), t)
    p.rot("neck", 16).rot("head", 14)
    f = (t * 4) % 1
    p.reach("L", 0.06, 1.12, 0.28, (0.8, -0.7, -0.2), (-0.5, 0.2, 0.7), (-0.2, 0.9, 0)).grip(("L", 55))
    p.reach("R", -0.05 - 0.05 * ease(f), 1.15 + 0.02 * sin(pi * f), 0.29, (-0.8, -0.7, -0.2), (0.6, 0, 0.6), (0.1, 0.9, 0)).grip(("R", 40))
    return p


@anim("interact", 1.0, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.05, 0.35, 0.65, 0.95)
    r = V((-0.25, 0.92, 0.02)).lerp(V((-0.08, 1.22, 0.50)), k)
    p.rot("chest", 4, 10 * k)
    p.reach("R", *r, (-0.8, -0.6, -0.3), (0.1, mix(-0.9, 0.1, k), 0.3 + 0.7 * k), (0.7, 0.4, 0.1))
    return p


@anim("pick_up", 1.3, False)
def _(t):
    p = Pose()
    k = bump(t, 0.05, 0.42, 0.52, 0.95)
    p.hip = V((0, -0.40 * k, -0.06 * k))
    p.rot("hips", 34 * k).rot("spine", 22 * k).rot("chest", 12 * k).rot("head", -10 * k)
    p.feet("L", 0.11, 0.085, 0.14 * k).feet("R", -0.12, 0.085 + 0.05 * k, -0.15 * k, 26 * k)
    r = V((-0.25, 0.92, 0.02)).lerp(V((-0.10, 0.14, 0.38)), k)
    p.reach("R", *r, (-0.8, 0.1, -0.6)).grip(("R", mix(20, 70, ease((t - 0.45) / 0.1))))
    p.arm("L", 30 * k, 12, 14 + 50 * k)
    return p


@anim("put_down", 1.3, False)
def _(t):
    return A["pick_up"][2](1 - t)


@anim("pack_table", 2.4)
def _(t):
    """Working with both hands on a table 0.85 m high."""
    p = cold(Pose(), t)
    p.rot("spine", 12).rot("chest", 8, 5 * wave(t)).rot("neck", 12).rot("head", 12, 6 * wave(t))
    p.reach("L", 0.10 + 0.05 * wave(t, 2), 0.98 + 0.02 * wave(t, 4), 0.40 + 0.03 * wave(t), (0.9, -0.6, -0.2), (-0.3, -0.5, 0.8), (-0.6, 0.5, 0)).grip(("L", 45))
    p.reach("R", -0.12 + 0.07 * wave(t, 1), 0.99 + 0.03 * wave(t, 3), 0.42 + 0.05 * wave(t, 2), (-0.9, -0.6, -0.2), (0.3, -0.5, 0.8), (0.6, 0.5, 0)).grip(("R", 45))
    return p


@anim("carry", 2.4)
def _(t):
    """Standing with a box in both arms."""
    p = cold(Pose(), t)
    p.rot("spine", -4).rot("chest", -2)
    for s in "LR":
        p.reach(s, sg(s) * 0.19, 1.02, 0.34, (sg(s) * 0.8, -0.8, -0.3), (-sg(s) * 0.5, 0.1, 0.8), (-sg(s) * 0.2, 0.9, 0))
    return p


@anim("carry_walk", 1.1)
def _(t):
    p = gait(t, 1.1, 1.4, 0.6, 0.93, 0.05, -2, 0, 20, 0.012, 5)
    for s in "LR":
        p.reach(s, sg(s) * 0.19, 1.02 + 0.008 * wave(t, 2), 0.34, (sg(s) * 0.8, -0.8, -0.3), (-sg(s) * 0.5, 0.1, 0.8), (-sg(s) * 0.2, 0.9, 0))
    return p


@anim("open_trunk", 1.4, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.02, 0.2, 0.8, 1.0)
    lift = ease((t - 0.25) / 0.45)
    p.rot("spine", 14 * k * (1 - lift)).rot("head", -10 * lift * k)
    for s in "LR":
        r = V((sg(s) * 0.25, 0.92, 0.02)).lerp(V((sg(s) * 0.16, mix(0.85, 1.62, lift), mix(0.46, 0.34, lift))), k)
        p.reach(s, *r, (sg(s) * 0.8, -0.7, -0.2), (0, 0.8, 0.5), (-sg(s), 0, 0))
    return p


@anim("unlock_door", 1.6, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.05, 0.25, 0.8, 1.0)
    r = V((-0.25, 0.92, 0.02)).lerp(V((-0.10, 1.04, 0.46)), k)
    tw = 50 * wave(t, 2) * bump(t, 0.3, 0.4, 0.65, 0.75)
    p.rot("spine", 8 * k).rot("head", 14 * k)
    p.reach("R", *r, (-0.8, -0.6, -0.3), (0.1, -0.1, 1), (0.9 * cos(rad(tw)), 0.9 * sin(rad(tw)), 0)).grip(("R", 60))
    return p


@anim("graffiti", 2.4)
def _(t):
    p = cold(Pose(), t)
    p.reach("R", -0.05 + 0.22 * wave(t), 1.38 + 0.14 * wave(t, 2, 0.1), 0.48, (-0.9, -0.5, -0.2), (0.1, 0.2, 0.9), (0.4, 0.8, 0)).grip(("R", 70))
    p.rot("chest", 4, 10 * wave(t)).rot("head", -8, 8 * wave(t))
    return p


@anim("sweep", 1.8)
def _(t):
    p = cold(Pose(), t)
    w = wave(t)
    p.rot("spine", 14, 18 * w).rot("chest", 8, 14 * w).rot("head", 12, -12 * w)
    p.reach("R", -0.12 + 0.12 * w, 1.20, 0.32, (-0.9, -0.4, -0.3)).reach("L", 0.06 + 0.22 * w, 0.92, 0.40, (0.9, -0.4, -0.3)).grip(("R", 80), ("L", 80))
    return p


@anim("drink", 2.6, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.1, 0.35, 0.6, 0.9)
    r = V((-0.22, 0.98, 0.16)).lerp(V((-0.05, 1.47, 0.16)), k)
    p.rot("head", -4 - 14 * k)
    p.reach("R", *r, (-0.8, -0.6, 0), (0.5, 0.2 + 0.2 * k, 0.6), (0.2, 0.9, -0.2)).grip(("R", 70))
    return p


@anim("eat_pizza", 2.8)
def _(t):
    p = cold(Pose(), t)
    k = bump(t, 0.1, 0.3, 0.45, 0.65)
    p.reach("R", mix(-0.14, -0.04, k), mix(1.16, 1.46, k), mix(0.28, 0.17, k), (-0.8, -0.6, 0), (0.5, 0.2, 0.6), (0.2, 0.9, -0.2)).grip(("R", 45))
    p.rot("neck", 6 + 6 * k).rot("head", 2 + 4 * wave(t, 6) * bump(t, 0.5, 0.6, 0.95, 1.0))
    return p


# ---------------------------------------------------------------------------- gestures and trouble
@anim("wave", 1.6, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.05, 0.25, 0.78, 0.98)
    p.reach("R", mix(-0.25, -0.34 + 0.09 * wave(t, 4), k), mix(0.92, 1.66, k), mix(0.02, 0.14, k), (-0.9, -0.6, 0), (0, mix(-1, 1, k) + 0.01, 0.1), (1, 0, 0.2)).grip(("R", 5))
    return p


@anim("nod", 1.0, False)
def _(t):
    p = cold(Pose(), t, 0)
    p.rot("head", -4 + 16 * abs(sin(2 * pi * t)) * (1 - t * 0.3)).rot("neck", 4 + 6 * abs(sin(2 * pi * t)))
    return p


@anim("shake_head", 1.2, False)
def _(t):
    p = cold(Pose(), t, 0)
    p.rot("head", -2, 24 * sin(4 * pi * t) * (1 - t * 0.4))
    return p


@anim("shrug", 1.4, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.1, 0.35, 0.6, 0.95)
    p.rot("clav.L", 0, 0, 5 + 16 * k).rot("clav.R", 0, 0, -5 - 16 * k).rot("head", -2, 0, 10 * k)
    for s in "LR":
        p.arm(s, 12 * k, 8 + 12 * k, 14 + 70 * k, -60 * k)
    return p


@anim("point", 1.4, False)
def _(t):
    p = cold(Pose(), t, 0)
    k = bump(t, 0.08, 0.3, 0.7, 0.95)
    r = V((-0.25, 0.92, 0.02)).lerp(V((-0.14, 1.40, 0.52)), k)
    p.reach("R", *r, (-0.8, -0.6, -0.3), (0, mix(-0.9, 0, k), 0.2 + 0.8 * k), (0.7, 0.7, 0.1)).grip(("R", 15))
    return p


@anim("cheer", 1.6)
def _(t):
    p = Pose()
    p.hip = V((0, 0.02 * abs(wave(t)), 0))
    for s in "LR":
        p.reach(s, sg(s) * 0.30, 1.78 + 0.06 * wave(t, 2), 0.05, (sg(s), 0, 0), (0, 1, 0), (-sg(s), 0, 0)).grip((s, 80))
    return p


@anim("hands_up", 2.4)
def _(t):
    p = cold(Pose(), t)
    p.rot("clav.L", 0, 0, 14).rot("clav.R", 0, 0, -14)
    for s in "LR":
        p.reach(s, sg(s) * 0.34, 1.62 + 0.006 * wave(t, 2), 0.10, (sg(s) * 0.9, -0.6, 0), (0, 1, 0.05), (-sg(s), 0, 0.2)).grip((s, 5))
    return p


@anim("kneel_arrest", 2.8)
def _(t):
    p = Pose()
    p.hip = V((0, -0.50 + 0.003 * wave(t), 0))
    p.rot("spine", 6).rot("head", 16)
    for s in "LR":
        p.feet(s, sg(s) * 0.11, 0.07, -0.42, 78, 0, (sg(s) * 0.1, -0.2, 1))
        p.reach(s, sg(s) * 0.10, 1.56, -0.12, (sg(s), 0.3, 0), (-sg(s) * 0.8, 0.1, -0.2), (0, -1, 0))
    return p


@anim("handcuffed", 2.8)
def _(t):
    p = cold(Pose(), t)
    p.rot("head", 14)
    for s in "LR":
        p.reach(s, sg(s) * 0.05, 0.95, -0.20, (sg(s), -0.1, -0.6), (-sg(s) * 0.2, -0.9, 0), (-sg(s) * 0.6, 0, -0.6))
    return p


@anim("handcuffed_walk", 1.2)
def _(t):
    p = gait(t, 1.2, 1.1, 0.62, 0.93, 0.045, 10, 0, 20, 0.012, 5)
    p.rot("head", 14)
    for s in "LR":
        p.reach(s, sg(s) * 0.05, 0.95, -0.20, (sg(s), -0.1, -0.6), (-sg(s) * 0.2, -0.9, 0), (-sg(s) * 0.6, 0, -0.6))
    return p


@anim("aim", 2.4)
def _(t):
    p = cold(Pose(), t)
    p.rot("head", 2).rot("chest", 4)
    p.feet("L", 0.12, 0.085, 0.12).feet("R", -0.13, 0.085, -0.16)
    p.reach("R", -0.02, 1.36, 0.48, (-0.8, -0.7, 0), (0.02, 0, 1), (0.2, 1, 0)).reach("L", 0.03, 1.33, 0.45, (0.8, -0.7, 0), (-0.3, 0, 0.9), (-0.2, 0.9, 0)).grip(("R", 75), ("L", 70))
    return p


@anim("shoot", 0.4, False)
def _(t):
    p = A["aim"][2](0)
    k = bump(t, 0, 0.12, 0.2, 0.9)
    p.reach("R", -0.02, 1.36 + 0.06 * k, 0.48 - 0.06 * k, (-0.8, -0.7, 0), (0.02, 0.3 * k, 1), (0.2, 1, 0)).reach("L", 0.03, 1.33 + 0.05 * k, 0.45 - 0.06 * k, (0.8, -0.7, 0), (-0.3, 0, 0.9), (-0.2, 0.9, 0))
    p.rot("chest", 4 - 5 * k)
    return p


@anim("punch", 0.6, False)
def _(t):
    p = Pose()
    k = bump(t, 0.15, 0.38, 0.45, 0.8)
    p.hip = V((0, -0.06, 0.06 * k))
    p.rot("hips", 4, 14 * k).rot("chest", 8, 36 * k - 18)
    p.feet("L", 0.12, 0.085, 0.14).feet("R", -0.13, 0.085, -0.18)
    r = V((-0.16, 1.30, 0.16)).lerp(V((0.0, 1.42, 0.62)), k)
    p.reach("R", *r, (-0.9, -0.5, 0), (0.05, 0, 1), (0.6, 0.6, 0)).reach("L", 0.12, 1.38, 0.24, (0.9, -0.6, 0), (-0.1, 0.5, 0.8), (-0.6, 0.6, 0)).grip(("R", 95), ("L", 95))
    return p


@anim("block", 1.6)
def _(t):
    p = cold(Pose(), t)
    p.hip = V((0, -0.07, 0))
    p.rot("spine", 10).rot("head", 10)
    p.feet("L", 0.12, 0.085, 0.12).feet("R", -0.13, 0.085, -0.16)
    for s in "LR":
        p.reach(s, sg(s) * 0.09, 1.46, 0.22, (sg(s) * 0.7, -0.9, 0.2), (0, 0.9, 0.2), (-sg(s) * 0.5, 0, 0.6)).grip((s, 95))
    return p


@anim("hit", 0.55, False)
def _(t):
    p = Pose()
    k = bump(t, 0, 0.2, 0.3, 1.0)
    p.hip = V((0, -0.05 * k, -0.08 * k))
    p.rot("spine", -10 * k).rot("chest", -14 * k, 24 * k).rot("head", -12 * k, 22 * k)
    p.feet("R", -0.12, 0.085, -0.015 - 0.2 * k)
    p.arm("L", 25 * k, 20 + 20 * k, 40 * k + 14).arm("R", 10 * k, 26, 50 * k + 14)
    return p


@anim("cower", 1.0)
def _(t):
    p = Pose()
    p.hip = V((0, -0.42 + 0.006 * wave(t, 3), -0.06))
    p.rot("hips", 30).rot("spine", 26).rot("chest", 18).rot("neck", 14).rot("head", 14)
    p.feet("L", 0.13, 0.085, 0.10).feet("R", -0.13, 0.11, -0.10, 14)
    for s in "LR":
        p.reach(s, sg(s) * 0.11, 1.10, 0.42, (sg(s), -0.4, 0.3), (-sg(s) * 0.4, 0.7, -0.5), (0, 0, 1))
    return p


@anim("knocked_out", 1.3, False)
def _(t):
    """Falls backwards and stays down."""
    k = ease(t / 0.62) ** 1.4
    p = Pose()
    p.hip = V((0, mix(0, -0.84, k), mix(0, -0.35, k)))
    p.rot("hips", -86 * k).rot("spine", -4 * k).rot("chest", -4 * k).rot("head", 14 * k, 24 * k)
    p.feet("L", 0.16, mix(0.085, 0.07, k), mix(-0.015, 0.46, k), -60 * k, 14, (0.5, 1, 0.3)).feet("R", -0.16, 0.085 + 0.02 * k, mix(-0.015, 0.50, k), -70 * k, -18, (-0.5, 1, 0.3))
    p.arm("L", 10, mix(8, 80, k), 14 + 24 * k).arm("R", 10, mix(8, 66, k), 14 + 40 * k)
    return p


@anim("lie", 3.0)
def _(t):
    p = A["knocked_out"][2](1.0)
    p.rot("chest", -4 - 1.2 * wave(t))
    return p


@anim("get_up", 1.5, False)
def _(t):
    a, b = A["knocked_out"][2](1.0), A["crouch_idle"][2](0)
    p = Pose()
    k1, k2 = ease(t / 0.5), ease((t - 0.45) / 0.55)
    p.hip = a.hip.lerp(b.hip, k1).lerp(V((0, 0, 0)), k2)
    p.rot("hips", mix(mix(-86, 16, k1), 0, k2)).rot("spine", 20 * k1 * (1 - k2)).rot("head", mix(14, 0, k1))
    for s in "LR":
        f = a.foot[s][0].lerp(b.foot[s][0], k1).lerp(V((sg(s) * 0.1, 0.085, -0.015)), k2)
        p.feet(s, f.x, f.y, f.z, mix(a.foot[s][1], 0, k1), None, (sg(s) * 0.3, 0.4 * (1 - k1), 1))
        h = V((sg(s) * 0.45, 0.06, -0.30)).lerp(V((sg(s) * 0.2, 0.9, 0.1)), k2)
        p.reach(s, *h, (sg(s), 0.1, -0.6))
    return p


@anim("sleep_bed", 4.0)
def _(t):
    """Lying on the back on a bed 0.45 m high, hips at the origin."""
    p = Pose()
    p.hip = V((0, 0.45 + 0.12 - 0.96, 0))
    p.rot("hips", -90).rot("chest", -1.5 * wave(t)).rot("head", 8, 12)
    for s in "LR":
        p.feet(s, sg(s) * 0.11, 0.56, 0.84, -70, sg(s) * 12, (sg(s) * 0.2, 1, 0))
    p.reach("L", 0.10, 0.74, -0.10, (0.9, 0.3, 0)).reach("R", -0.30, 0.55, 0.06, (-0.9, 0.4, 0))
    return p


# ---------------------------------------------------------------------------- bake and export
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
arm = K.build_armature()
K.glasses("m").object(arm)      # a skinned mesh, or Godot makes no skeleton
scene = bpy.context.scene
scene.render.fps = 30
L = {b.name: b.matrix_local.to_3x3() for b in arm.data.bones}
for pb in arm.pose.bones:
    pb.rotation_mode = 'QUATERNION'
arm.animation_data_create()
CT = C.transposed()
for name, (sec, loop, fn) in A.items():
    act = bpy.data.actions.new(name + ("-loop" if loop else ""))
    arm.animation_data.action = act
    n = max(2, round(sec * 30))
    step = 2 if n > 24 else 1
    last = {}
    for f in list(range(0, n, step)) + [n]:
        D = fn((f / n) % 1.0 if loop else f / n) if not (loop and f == n) else fn(0.0)
        pose = D
        W = pose.solve()
        for b in ORDER:
            if b == "root":
                continue
            Db, Dp = C @ W[b] @ CT, C @ W[PAR[b]] @ CT
            q = (L[b].transposed() @ Dp.transposed() @ Db @ L[b]).to_quaternion()
            if b in last and q.dot(last[b]) < 0:
                q.negate()
            last[b] = q
            pb = arm.pose.bones[b]
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if b == "hips":
                pb.location = L[b].transposed() @ (C @ pose.hip)
                pb.keyframe_insert("location", frame=f)
    tr = arm.animation_data.nla_tracks.new()
    tr.name = act.name
    st = tr.strips.new(act.name, 0, act)
    st.name = act.name
    arm.animation_data.action = None
bpy.ops.export_scene.gltf(filepath=os.path.join(K.MODELS, "people_anims.glb"), export_format='GLB', export_yup=True, export_animations=True,
                          export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_step=1, export_def_bones=False, export_rest_position_armature=True,
                          export_optimize_animation_size=True)
print("ANIMS", len(A), " ".join(A))
