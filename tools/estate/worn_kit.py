"""Run-down, lived-in estate block. Same parts, materials and draw calls as estate_kit.Block, but every balcony and window
is somebody's. Details are big: one pixel is 2 cm at game distance, so nothing that matters is under 20 cm.

Godot local space as in estate_kit: x right, y up, z towards the front. Colours are linear."""
import math
from estate_kit import (Block, Face, CON, PAINT, GLOW, H, LOGGIA, OUT, STAIR_OUT, RAIL, STEEL, DARK, FLASH,
                        box, holed, level, pane, rect, sh, side, tube)

PLY, PLY2 = (0.34, 0.22, 0.11, 0.0), (0.26, 0.17, 0.09, 0.0)
TARP, NET = (0.03, 0.10, 0.30, 0.0), (0.05, 0.17, 0.09, 0.0)
SHEET, WOOL = (0.46, 0.43, 0.38, 0.0), (0.20, 0.15, 0.085, 0.0)
CLOTHES = [(0.50, 0.06, 0.05, 0.0), (0.50, 0.47, 0.42, 0.0), (0.06, 0.16, 0.42, 0.0), (0.48, 0.34, 0.06, 0.0), (0.07, 0.26, 0.14, 0.0),
           (0.40, 0.14, 0.26, 0.0), (0.10, 0.10, 0.12, 0.0)]


class WornBlock(Block):
    # ---------------------------------------------------------------- walls
    def shade(self, part, f, u0, u1, y0, y1, col, k, nu=3, ny=3, o=0.012):
        """Dark or light patch on a wall: k(s, t) is the brightness over the patch, s and t from 0 to 1. 1 at the border = no edge."""
        for i in range(nu):
            for j in range(ny):
                s0, s1, t0, t1 = i / nu, (i + 1) / nu, j / ny, (j + 1) / ny
                P = [(s0, t0), (s1, t0), (s1, t1), (s0, t1)]
                part.poly(CON, [f.p(u0 + (u1 - u0) * s, y0 + (y1 - y0) * t, o) for s, t in P], [sh(col, k(s, t)) for s, t in P])

    def run(self, part, f, uc, y1, w, length, col, dark=0.42):
        """Water run below an edge at y1."""
        self.shade(part, f, uc - w / 2, uc + w / 2, y1 - length, y1, col,
                   lambda s, t: 1 - (1 - dark) * t ** 1.3 * (1 - abs(2 * s - 1) ** 2), 4, 3)

    def soot(self, part, f, uc, y, w, h, col):
        """Plume above a burnt-out window."""
        self.shade(part, f, uc - w / 2, uc + w / 2, y, y + h, col,
                   lambda s, t: 1 - 0.92 * max(0, 1 - t) ** 0.8 * max(0, 1 - abs(2 * s - 1) ** 1.6), 6, 4, 0.016)

    def wound(self, part, f, uc, yc, w, h):
        """Cladding that has come off: ragged dark edge, insulation and studs behind."""
        r = self.rng
        n = 12
        ring = [(max(-.8, min(.8, 1.25 * math.cos(6.283 * k / n))) * 1.2, max(-.8, min(.8, 1.25 * math.sin(6.283 * k / n))) * 1.2, r.uniform(0.75, 1.1)) for k in range(n)]
        for k_, o, col in ((1.0, 0.014, (0.05, 0.045, 0.04, 0.0)), (0.86, 0.018, WOOL)):
            part.poly(PAINT, [f.p(uc + a * w / 2 * q * k_, yc + b * h / 2 * q * k_, o) for a, b, q in ring], col)
        for du in (-0.22, 0.2):
            rect(part, PAINT, f, uc + du * w - 0.04, uc + du * w + 0.04, yc - h * 0.4, yc + h * 0.4, 0.024, (0.10, 0.065, 0.035, 0.0))

    def patch(self, part, f, u0, u1, y0, y1, kind):
        """A repair that does not match: new concrete, corrugated sheet or a rolled-over tag."""
        if kind == "concrete":
            rect(part, CON, f, u0, u1, y0, y1, 0.016, self.panel(1.45))
        elif kind == "sheet":
            n = max(3, int((u1 - u0) / 0.28))
            for k in range(n):
                a, b = u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n
                c = (0.23, 0.23, 0.22, 1.0) if k % 2 else (0.13, 0.13, 0.13, 1.0)
                rect(part, PAINT, f, a, b, y0, y1 + self.rng.uniform(-0.06, 0.06), 0.03, c)
        else:
            c = self.rng.choice(((0.42, 0.37, 0.28, 0.0), (0.34, 0.36, 0.34, 0.0), (0.45, 0.43, 0.39, 0.0)))
            n = 4
            for k in range(n):
                a, b = u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n
                rect(part, PAINT, f, a, b, y0 + self.rng.uniform(-.12, .12), y1 + self.rng.uniform(-.16, .16), 0.014, c)

    def boards(self, part, f, uc, y, w, h, o=-0.04):
        """Window closed with plywood and planks."""
        rect(part, PAINT, f, uc - w / 2, uc + w * 0.16, y, y + h, o, PLY)
        rect(part, PAINT, f, uc + w * 0.16, uc + w / 2, y, y + h, o, PLY2)
        for a, b in ((0.22, 0.34), (0.66, 0.58)):
            part.poly(PAINT, [f.p(uc - w * 0.58, y + h * a, 0.04), f.p(uc + w * 0.58, y + h * b, 0.04),
                              f.p(uc + w * 0.58, y + h * b + 0.2, 0.04), f.p(uc - w * 0.58, y + h * a + 0.2, 0.04)], sh(PLY, 1.25, 0.0))

    def ac(self, part, f, u, y):
        box(part, PAINT, f, u - 0.42, u + 0.42, y, y + 0.58, 0.0, 0.4, (0.46, 0.45, 0.42), 0.0, ('back',))
        n = 8
        part.poly(PAINT, [f.p(u - 0.1 + 0.22 * math.cos(6.283 * k / n), y + 0.29 + 0.22 * math.sin(6.283 * k / n), 0.41) for k in range(n)], DARK)

    def cable(self, part, a, b, sag, r=0.03, n=6):
        pts = []
        for k in range(n + 1):
            t = k / n
            pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t), a[2] + (b[2] - a[2]) * t))
        tube(part, PAINT, pts, r, DARK, 3)

    # ---------------------------------------------------------------- windows
    def window_bay(self, f, u0, u1, s, w=1.9):
        part = self.g if s == 0 else self.up
        y, uc, r = s * H, (u0 + u1) / 2, self.rng
        if s == 0:
            col = self.panel()
            rect(part, CON, f, u0, u1, 0, H, 0, col)
            self.patch(part, f, u0 + 0.35, u1 - 0.4, 0.7, 1.95, "paint")
            for du in (-0.5, 0.5):
                rect(part, PAINT, f, uc + du - 0.22, uc + du + 0.22, 0.46, 0.64, 0.03, DARK)
            return
        col = self.panel(r.choice((0.8, 0.95, 1.0, 1.12)))
        ww, wy, wh = min(w, u1 - u0 - 0.7), y + 0.92, 1.38
        holed(part, f, u0, u1, y, y + H, 0, (uc, wy, ww, wh), col)
        kind = self.fate.get((f is self.front, round(u0, 1), s)) or r.choice(("lit", "dark", "sheet", "dark", "ac", "board"))
        if kind == "burnt":
            rect(part, PAINT, f, uc - ww / 2, uc + ww / 2, wy, wy + wh, -0.12, (0.008, 0.007, 0.006, 0.0))
            for k in range(3):      # charred frame and curtain rags
                a = uc - ww / 2 + ww * (0.15 + 0.3 * k)
                part.poly(PAINT, [f.p(a, wy + wh, -0.09), f.p(a + 0.22, wy + wh, -0.09), f.p(a + r.uniform(0, 0.25), wy + wh * r.uniform(0.3, 0.6), -0.09)], (0.05, 0.035, 0.025, 0.0))
            self.soot(part, f, uc, wy + wh - 0.05, min(u1 - u0, ww + 1.4), min(H * 1.1, self.top - wy - wh), col)
            self.run(part, f, uc, wy - 0.02, ww, 1.2, col, 0.25)
        elif kind == "board":
            self.boards(part, f, uc, wy, ww, wh)
            self.run(part, f, uc + 0.2, wy - 0.02, ww * 0.7, 1.1, col)
        else:
            lit = kind in ("lit", "tv", "grow")
            pane(part, f, uc, wy, ww, wh, -0.14, kind == "lit", r.uniform(0, 0.85), r.random())
            if kind == "tv":            # blue light behind a thin curtain
                rect(part, GLOW, f, uc - ww * 0.44, uc + ww * 0.44, wy + 0.06, wy + wh - 0.06, -0.11, [(0.10, 0.22, 0.5), (0.05, 0.11, 0.3), (0.04, 0.08, 0.2), (0.07, 0.16, 0.4)])
            elif kind == "grow":        # somebody else has had the same idea
                rect(part, GLOW, f, uc - ww * 0.44, uc + ww * 0.44, wy + 0.06, wy + wh * 0.9, -0.11, [(0.24, 0.03, 0.22), (0.24, 0.03, 0.22), (0.40, 0.07, 0.36), (0.40, 0.07, 0.36)])
                for k in range(3):
                    rect(part, PAINT, f, uc - ww * 0.44 + k * ww * 0.31, uc - ww * 0.44 + k * ww * 0.31 + ww * 0.2, wy, wy + wh * r.uniform(0.25, 0.5), -0.09, (0.02, 0.05, 0.02, 0.0))
            elif kind == "sheet":       # bedsheet for a curtain, half fallen down
                c = r.choice(CLOTHES[:6])
                part.poly(PAINT, [f.p(uc - ww * 0.5, wy + 0.1, -0.1), f.p(uc + ww * 0.1, wy + 0.35, -0.1), f.p(uc + ww * 0.45, wy + wh * 0.9, -0.1), f.p(uc - ww * 0.5, wy + wh, -0.1)], sh(c, 0.8, 0.0))
            elif kind == "ac":
                self.ac(part, f, uc + ww * 0.2, wy - 0.62)
                self.run(part, f, uc + ww * 0.2, wy - 0.6, 0.8, 1.0, col, 0.35)
            if kind == "dark" and r.random() < 0.5:     # cracked and taped
                for a, b in ((-0.4, 0.4), (0.4, -0.4)):
                    part.poly(PAINT, [f.p(uc + a * ww, wy + 0.1, -0.11), f.p(uc + a * ww + 0.12, wy + 0.1, -0.11), f.p(uc + b * ww + 0.12, wy + wh - 0.1, -0.11), f.p(uc + b * ww, wy + wh - 0.1, -0.11)], (0.36, 0.34, 0.28, 0.0))
            if not lit and r.random() < 0.5:
                self.run(part, f, uc - ww * 0.3, wy - 0.02, 0.9, 1.0, col)

    # ---------------------------------------------------------------- balconies
    def balcony_bay(self, f, u0, u1, s):
        super().balcony_bay(f, u0, u1, s)
        if s:
            self.run(self.up, f, u0 - 0.35, s * H + 0.1, 0.8, 1.9, self.panel(0.9))

    def clutter(self, p, f, u0, u1, y, s):
        {1: self.glazed, 2: self.laundry, 3: self.tarp}.get(s, self.laundry)(p, f, u0, u1, y)

    def glazed(self, p, f, u0, u1, y):
        """Closed in with whatever was at hand; a light on behind."""
        r = self.rng
        n, o = 6, OUT + 0.05
        for k in range(n + 1):
            u = u0 + (u1 - u0) * k / n
            box(p, PAINT, f, u - 0.04, u + 0.04, y + 0.78, y + 2.42, o - 0.05, o + 0.03, (0.30, 0.29, 0.27), 0, ('back', 'bottom'))
        for k, kind in enumerate(("glow", "ply", "glow", "dirt", "tarp", "glow")):
            a, b = u0 + (u1 - u0) * k / n + 0.04, u0 + (u1 - u0) * (k + 1) / n - 0.04
            if kind == "glow":
                rect(p, GLOW, f, a, b, y + 0.84, y + 2.38, o, [(0.30, 0.15, 0.045)] * 2 + [(0.60, 0.33, 0.11)] * 2)
                rect(p, PAINT, f, a, b, y + 1.6, y + 1.65, o + 0.01, (0.2, 0.19, 0.18))
                if r.random() < 0.7:    # things on the sill, in silhouette
                    c = r.uniform(a + 0.15, b - 0.15)
                    rect(p, PAINT, f, c - 0.13, c + 0.13, y + 0.84, y + r.uniform(1.1, 1.45), o + 0.012, (0.02, 0.02, 0.02, 0.0))
            else:
                rect(p, PAINT, f, a, b, y + 0.80, y + 2.40, o, {"ply": PLY, "dirt": (0.10, 0.11, 0.105, 0.0), "tarp": TARP}[kind])
        box(p, PAINT, f, u0 - 0.1, u1 + 0.1, y + 2.40, y + 2.50, 0.0, o + 0.12, (0.20, 0.195, 0.18), 0, ('back',))
        self.dish(p, f, u1 - 0.1, y + 1.25, OUT + 0.35, 0.5)

    def laundry(self, p, f, u0, u1, y):
        """Washing, a string of lights, a fridge and a bicycle."""
        r = self.rng
        for o, dy in ((OUT - 0.08, 2.1), (OUT + 0.22, 1.82)):
            tube(p, PAINT, [f.p(u0, y + dy, o), f.p(u1, y + dy, o)], 0.018, STEEL, 3)
            u = u0 + 0.15
            while u < u1 - 0.5:
                w, h = r.uniform(0.34, 0.7), r.uniform(0.5, 1.0)
                c = r.choice(CLOTHES)
                z = r.uniform(-0.05, 0.05)
                p.poly(PAINT, [f.p(u, y + dy - h, o + z), f.p(u + w, y + dy - h + r.uniform(-.1, .1), o + z), f.p(u + w, y + dy, o), f.p(u, y + dy, o)], [sh(c, 0.75, 0.0)] * 2 + [c] * 2)
                u += w + r.uniform(0.1, 0.4)
        n = 12
        for k in range(n):          # fairy lights along the rail
            t = k / (n - 1)
            u, yy = u0 + (u1 - u0) * t, y + 1.02 - 0.16 * abs(math.sin(t * 9.4))
            c = ((1.0, 0.5, 0.15), (0.2, 0.9, 0.3), (1.0, 0.12, 0.1), (0.2, 0.35, 1.0))[k % 4]
            box(p, GLOW, f, u - 0.045, u + 0.045, yy - 0.045, yy + 0.045, OUT + 0.1, OUT + 0.17, c, 0, ('back', 'bottom'))
        box(p, PAINT, f, u0 + 0.05, u0 + 0.75, y, y + 1.6, 0.0, 0.6, (0.50, 0.49, 0.45), 0.02)
        for du in (0.0, 0.95):      # bicycle hung outside
            c = (u1 - 1.5 + du, y + 0.42, OUT + 0.2)
            ring = [f.p(c[0] + 0.33 * math.cos(6.283 * k / 9), c[1] + 0.33 * math.sin(6.283 * k / 9), c[2]) for k in range(10)]
            tube(p, PAINT, ring, 0.03, DARK, 3)
        for a, b in (((0, 0), (0.35, 0.42)), ((0.35, 0.42), (0.95, 0)), ((0.35, 0.42), (0.85, 0.45)), ((0.42, 0.0), (0.85, 0.45)), ((0, 0), (0.42, 0))):
            tube(p, PAINT, [f.p(u1 - 1.5 + a[0], y + 0.42 + a[1], OUT + 0.2), f.p(u1 - 1.5 + b[0], y + 0.42 + b[1], OUT + 0.2)], 0.028, (0.45, 0.05, 0.04), 3)

    def tarp(self, p, f, u0, u1, y):
        """A sagging tarpaulin roof, a banner over the edge and three dishes."""
        nu, no = 5, 3
        g = [[f.p(u0 - 0.15 + (u1 - u0 + 0.3) * i / nu, y + 2.5 - 0.42 * j / no - 0.22 * math.sin(3.14 * i / nu) * (j / no), 0.0 + (OUT + 0.65) * j / no) for j in range(no + 1)] for i in range(nu + 1)]
        for i in range(nu):
            for j in range(no):
                k = (0.95, 0.72, 0.88)[j] * (1.0 if i % 2 else 0.9)
                p.poly(PAINT, [g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]], sh(TARP, k, 0.0))
        for u in (u0, u1):
            tube(p, PAINT, [f.p(u, y + 0.78, OUT), f.p(u, y + 2.1, OUT + 0.5)], 0.035, (0.26, 0.17, 0.09, 0.0), 4)
        c, d = (u0 + u1) / 2, OUT + 0.13
        p.poly(PAINT, [f.p(c - 1.05, y - 0.35, d), f.p(c + 0.95, y - 0.2, d), f.p(c + 1.0, y + 0.8, d), f.p(c - 1.0, y + 0.8, d)], SHEET)
        bar = lambda x0, y0, x1, y1, t=0.085: p.poly(PAINT, [f.p(c - 0.95 + x0, y - 0.2 + y0 - t, d + 0.014), f.p(c - 0.95 + x1, y - 0.2 + y1 - t, d + 0.014), f.p(c - 0.95 + x1, y - 0.2 + y1 + t, d + 0.014), f.p(c - 0.95 + x0, y - 0.2 + y0 + t, d + 0.014)], (0.40, 0.03, 0.025, 0.0))
        post = lambda x, y0, y1: p.poly(PAINT, [f.p(c - 0.95 + x - 0.085, y - 0.2 + y0, d + 0.014), f.p(c - 0.95 + x + 0.085, y - 0.2 + y0, d + 0.014), f.p(c - 0.95 + x + 0.085, y - 0.2 + y1, d + 0.014), f.p(c - 0.95 + x - 0.085, y - 0.2 + y1, d + 0.014)], (0.40, 0.03, 0.025, 0.0))
        post(0.15, 0.1, 0.85); post(0.55, 0.1, 0.85); bar(0.15, 0.75, 0.55, 0.2)                      # N
        post(0.80, 0.1, 0.85)                                                                        # E
        for yy in (0.18, 0.48, 0.77):
            bar(0.80, yy, 1.15, yy)
        post(1.55, 0.1, 0.85); bar(1.32, 0.18, 1.6, 0.18)                                             # J
        post(1.80, 0.35, 0.85); post(1.80, 0.1, 0.24)                                                # !
        for u, dy in ((u0 + 0.05, 1.5), (u1 - 0.05, 1.1), (u1 - 0.05, 1.9)):
            self.dish(p, f, u, y + dy, OUT + 0.35, 0.46)

    # ---------------------------------------------------------------- entrance
    def stair_bay(self, f, u0, u1, s):
        super().stair_bay(f, u0, u1, s)
        uc = (u0 + u1) / 2
        if s == 0:
            g, o = self.g, STAIR_OUT
            rect(g, PAINT, f, uc + 0.04, uc + 0.78, 0.3, 2.2, o - 0.42, PLY)         # one door leaf boarded
            rect(g, PAINT, f, uc + 0.1, uc + 0.72, 1.1, 1.65, o - 0.41, SHEET)        # notice
            tube(g, PAINT, [f.p(uc + 1.2, 0.16, o + 0.95), f.p(uc + 1.15, 2.42, o + 0.98)], 0.05, (0.45, 0.10, 0.02), 5)   # prop under the canopy
            for k in range(4):          # posters by the door
                u, yy = uc - 1.22 + 0.04 * k, 0.75 + 0.36 * k
                rect(g, PAINT, f, u - 0.02, u + 0.26, yy, yy + 0.33, o + 0.015 + 0.004 * k, (CLOTHES[k][0], CLOTHES[k][1], CLOTHES[k][2], 0.0))
            for k in range(3):          # rubbish on the canopy
                box(g, PAINT, f, uc - 0.9 + 0.6 * k, uc - 0.5 + 0.6 * k, 2.66, 2.80 + 0.1 * k, o + 0.2, o + 0.55, (PLY2, TARP, DARK)[k], 0, ('bottom',))

    # ---------------------------------------------------------------- gables
    def gable(self, f):
        if f is not self.right:
            super().gable(f)
            return
        half, n = self.D / 2, 3
        low = self.open_ground(f, -half, half)
        for s in range(1 if low else 0, self.floors):       # windows bricked up
            part, y = (self.g, 0) if s == 0 else (self.up, s * H)
            for k in range(n):
                u0, u1 = -half + 2 * half * k / n, -half + 2 * half * (k + 1) / n
                rect(part, CON, f, u0, u1, y, y + H, 0, self.panel(0.96))
        for k in (1, 2):
            self.groove(f, -half + 2 * half * k / n, H, self.top)
        c = self.panel(0.96)
        for u, w, l in ((-4.3, 1.0, 5.0), (3.9, 1.3, 6.2), (2.6, 0.7, 3.0)):
            self.run(self.up, f, u, self.top - 0.02, w, l, c, 0.4)
        self.rose(f, -0.9, 7.0, 2.75)
        self.wound(self.up, f, 3.6, 4.4, 1.5, 1.2)
        box(self.up, PAINT, f, -1.3, -0.5, self.top - 0.42, self.top - 0.28, 0, 1.1, STEEL, 0, ('back',))     # floodlight
        box(self.up, GLOW, f, -1.25, -0.55, self.top - 0.50, self.top - 0.42, 0.7, 1.05, (1.0, 0.66, 0.34), 0)
        self.sign_light = [round(v, 2) for v in f.p(-0.9, self.top - 1.4, 2.2)]

    def rose(self, f, uc, yc, R):
        """Rosengård: a six-metre faded rose, flaking off."""
        p, r = self.up, self.rng
        n = 22
        p.poly(PAINT, [f.p(uc + 1.18 * R * math.cos(6.283 * k / n) * r.uniform(0.97, 1.03), yc + 1.18 * R * math.sin(6.283 * k / n) * r.uniform(0.97, 1.03), 0.016) for k in range(n)], (0.44, 0.40, 0.32, 0.0))
        green = (0.05, 0.20, 0.08, 0.0)
        for a, b, w in (((0.0, -0.8), (0.12, -1.16), 0.16), ((0.12, -1.16), (0.05, -1.55), 0.15)):
            p.poly(PAINT, [f.p(uc + a[0] * R - w, yc + a[1] * R, 0.02), f.p(uc + b[0] * R - w, yc + b[1] * R, 0.02), f.p(uc + b[0] * R + w, yc + b[1] * R, 0.02), f.p(uc + a[0] * R + w, yc + a[1] * R, 0.02)], green)
        for sgn, y0 in ((1, -1.0), (-1, -1.22)):
            P = [(0.08, y0), (0.35, y0 + 0.2), (0.72, y0 + 0.2), (0.95, y0 + 0.02), (0.62, y0 - 0.1), (0.3, y0 - 0.1)]
            q = [f.p(uc + sgn * a * R, yc + b * R, 0.022) for a, b in P]
            p.poly(PAINT, q if sgn < 0 else q[::-1], sh(green, 1.25, 0.0))
        layers = [(1.0, 7, (0.30, 0.025, 0.03)), (0.78, 6, (0.44, 0.05, 0.05)), (0.56, 5, (0.56, 0.09, 0.08)), (0.36, 4, (0.40, 0.035, 0.04)), (0.2, 3, (0.62, 0.14, 0.11))]
        for li, (k, m, col) in enumerate(layers):
            for i in range(m):
                a = 6.283 * (i + 0.5 * (li % 2)) / m + 0.3 * li
                P = []
                for da, rr in ((-0.62, 0.30), (-0.66, 0.78), (-0.34, 1.0), (0.1, 1.03), (0.48, 0.93), (0.66, 0.6), (0.4, 0.25)):
                    b = a + da * 6.283 / m * 0.95
                    P.append((math.cos(b) * rr * k * R, math.sin(b) * rr * k * R * 0.94))
                j = 0.85 + 0.3 * ((i * 3 + li) % 4) / 3
                p.poly(PAINT, [f.p(uc + x, yc + y, 0.026 + 0.012 * li + 0.003 * i) for x, y in P], [(*(v * j * (0.72 if q in (0, 6) else 1.0) for v in col), 0.0) for q in range(7)])
        for _ in range(26):         # flakes: the wall shows through
            a, d = r.uniform(0, 6.283), R * math.sqrt(r.random()) * 1.15
            u, y, s = uc + math.cos(a) * d, yc + math.sin(a) * d, r.uniform(0.08, 0.3)
            c = self.panel(0.96)
            p.poly(CON, [f.p(u + s * math.cos(6.283 * k / 5) * r.uniform(0.6, 1.3), y + s * math.sin(6.283 * k / 5) * r.uniform(0.6, 1.3), 0.11) for k in range(5)], c)

    # ---------------------------------------------------------------- facade as a whole
    def dress(self):
        f, up, g = self.front, self.up, self.g
        c = self.panel(0.95)
        for u, w, l in ((-5.95, 0.8, 4.6), (-3.05, 0.8, 3.0), (4.48, 0.5, 2.8), (6.22, 0.5, 5.4)):
            self.run(up, f, u, self.top - 0.02, w, l, c, 0.38)
        self.wound(up, f, -3.1, 6.15, 0.95, 1.5)
        self.patch(up, f, 4.35, 6.3, 2.95, 3.6, "sheet")
        self.patch(up, f, -6.35, -4.9, 8.5, 9.2, "concrete")
        self.ac(up, f, -2.95, 9.6)
        # cables down the facade and along it
        self.cable(up, f.p(-2.62, self.top, 0.06), f.p(-2.7, 2.9, 0.1), 0.0)
        self.cable(up, f.p(-6.4, 8.3, 0.1), f.p(0.0, 8.0, 0.12), 0.35)
        self.cable(up, f.p(4.25, 10.6, 0.1), f.p(6.45, 5.2, 0.1), 0.3)
        self.cable(up, f.p(4.25, 10.4, 0.1), f.p(6.45, 5.0, 0.1), 0.6)
        # gutter that has let go
        tube(up, PAINT, [f.p(6.3, self.top + 0.1, 0.12), f.p(6.3, 5.4, 0.12), f.p(6.75, 4.1, 0.45)], 0.07, (0.20, 0.19, 0.18), 6)
        tube(g, PAINT, [f.p(6.3, 0.1, 0.12), f.p(6.32, 2.6, 0.12)], 0.07, (0.20, 0.19, 0.18), 6)
        self.scaffold(f, -6.75, -3.35)
        self.rubbish(f)
        b = self.back
        for u, w, l in ((-3.75, 0.9, 5.0), (0.35, 1.4, 4.4), (4.45, 0.55, 6.5)):
            self.run(up, b, u, self.top - 0.02, w, l, c, 0.38)
        self.wound(up, b, 2.1, 5.78, 1.4, 1.0)
        self.patch(up, b, -2.2, -0.6, 5.7, 6.3, "sheet")

    def scaffold(self, f, u0, u1):
        """Left behind by a renovation that ran out of money."""
        g, up, r = self.g, self.up, self.rng
        pole, o0, o1 = (0.30, 0.29, 0.27), 0.22, 1.25
        lifts = (2.0, 4.0, 6.0)
        for u in (u0, (u0 + u1) / 2, u1):
            for o in (o0, o1):
                top = 7.1 - (0.9 if u == u1 else 0)
                tube(g, PAINT, [f.p(u, 0, o), f.p(u, H, o)], 0.04, pole, 4)
                tube(up, PAINT, [f.p(u, H, o), f.p(u + r.uniform(-.05, .05), top, o)], 0.04, pole, 4)
        for y in lifts:
            part = g if y < H else up
            for o in (o0, o1):
                tube(part, PAINT, [f.p(u0 - 0.15, y, o), f.p(u1 + 0.15, y, o)], 0.035, pole, 4)
            if y > 2.5:
                tube(part, PAINT, [f.p(u0 - 0.15, y + 1.0, o1), f.p(u1 + 0.15, y + 1.0, o1)], 0.03, pole, 4)
            for k in range(3):
                if (y, k) == (6.0, 2):
                    continue            # a plank is gone
                a = o0 + (o1 - o0) * k / 3
                box(part, PAINT, f, u0 - 0.2, u1 + (0.5 if k == 1 else 0.1), y + 0.04, y + 0.10, a, a + 0.3, (PLY, PLY2, sh(PLY, 0.8, 0.0))[k], 0)
        mid = (u0 + u1) / 2
        for (a, ya), (b, yb) in (((u0, 0.1), (mid, 2.0)), ((mid, 2.0), (u1, 0.1))):
            tube(g, PAINT, [f.p(a, ya, o1 + 0.04), f.p(b, yb, o1 + 0.04)], 0.03, pole, 4)
        for (a, ya), (b, yb) in (((u0, 4.0), (mid, 6.0)), ((mid, 4.0), (u1, 6.0))):
            tube(up, PAINT, [f.p(a, ya, o1 + 0.04), f.p(b, yb, o1 + 0.04)], 0.03, pole, 4)
        P = [(u0 - 0.1, 6.9), (u0 + 1.0, 6.75), (u0 + 1.6, 6.2), (u0 + 1.5, 5.2), (u0 + 1.9, 4.6), (u0 + 1.2, 4.1), (u0 + 0.7, 4.6), (u0 + 0.3, 3.5), (u0 - 0.1, 3.3)]   # torn netting
        c0 = (u0 + 0.6, 5.4)
        for a, b in zip(P, P[1:] + P[:1]):
            up.poly(PAINT, [f.p(*c0, o1 + 0.12), f.p(*a, o1 + 0.07), f.p(*b, o1 + 0.07)], [sh(NET, 1.2, 0.0), NET, sh(NET, 0.8, 0.0)])
        up.poly(PAINT, [f.p(u1 - 1.0, 5.1, o1 + 0.07), f.p(u1 + 0.2, 4.2, o1 + 0.2), f.p(u1 + 0.1, 5.0, o1 + 0.07)], NET)
        for k in range(3):              # buckets and bags on the deck
            box(up, PAINT, f, u0 + 0.5 + 0.8 * k, u0 + 0.85 + 0.8 * k, 4.1, 4.45, 0.5, 0.85, (SHEET, (0.4, 0.08, 0.03), DARK)[k], 0, ('bottom',))

    def rubbish(self, f):
        """Ground by the walls; needs colliders in the chunk JSON."""
        g, r = self.g, self.rng
        rt = self.right
        # sofa and mattress by the gable
        green = (0.10, 0.17, 0.08, 0.0)
        box(g, PAINT, rt, -4.3, -2.3, 0.12, 0.45, 0.25, 1.15, green, 0.04)
        box(g, PAINT, rt, -4.3, -2.3, 0.45, 0.95, 0.25, 0.5, sh(green, 1.2, 0.0), 0.04)
        for u in (-4.42, -2.38):
            box(g, PAINT, rt, u, u + 0.22, 0.12, 0.68, 0.25, 1.15, sh(green, 0.85, 0.0), 0.03)
        g.poly(PAINT, [rt.p(-1.9, 0.02, 0.75), rt.p(-0.6, 0.02, 0.75), rt.p(-0.6, 1.75, 0.16), rt.p(-1.9, 1.75, 0.16)], [(0.36, 0.33, 0.27, 0.0)] * 2 + [(0.46, 0.43, 0.36, 0.0)] * 2)
        g.poly(PAINT, [rt.p(-1.55, 0.5, 0.60), rt.p(-0.95, 0.4, 0.63), rt.p(-0.85, 1.0, 0.43), rt.p(-1.4, 1.1, 0.40)], (0.22, 0.14, 0.06, 0.0))
        # oil drum with a fire, in front
        c, rad, n = (-3.6, 0.0, self.D / 2 + 2.3), 0.32, 10
        ring = lambda y, q=1.0: [(c[0] + rad * q * math.cos(6.283 * k / n), y, c[2] + rad * q * math.sin(6.283 * k / n)) for k in range(n)]
        lo, hi = ring(0.0), ring(0.88)
        for k in range(n):
            m = (k + 1) % n
            g.poly(PAINT, [lo[m], lo[k], hi[k], hi[m]], (0.16, 0.07, 0.03) if k % 3 else (0.07, 0.045, 0.03))
        g.poly(GLOW, ring(0.80, 0.94)[::-1], (1.0, 0.42, 0.08))
        for k in range(5):
            a = 1.256 * k
            x, z = c[0] + 0.14 * math.cos(a), c[2] + 0.14 * math.sin(a)
            g.poly(GLOW, [(x - 0.09, 0.8, z), (x + 0.09, 0.8, z + 0.04), (x + r.uniform(-.08, .08), 1.15 + r.uniform(0, 0.25), z)], [(1.0, 0.45, 0.1), (1.0, 0.45, 0.1), (1.0, 0.75, 0.25)])
        self.fire = [round(c[0], 2), 1.5, round(c[2], 2)]
        for dx, dz, yaw in ((0.95, 0.35, 0.4), (-0.75, 0.75, 2.2)):     # beer crates to sit on
            ca, sa = math.cos(yaw) * 0.24, math.sin(yaw) * 0.24
            P = [(c[0] + dx + ca - sa, c[2] + dz + sa + ca), (c[0] + dx - ca - sa, c[2] + dz - sa + ca), (c[0] + dx - ca + sa, c[2] + dz - sa - ca), (c[0] + dx + ca + sa, c[2] + dz + sa - ca)]
            col = ((0.40, 0.05, 0.03), (0.05, 0.10, 0.34))[dx < 0]
            for k in range(4):
                a, b = P[k], P[(k + 1) % 4]
                g.poly(PAINT, [(a[0], 0, a[1]), (a[0], 0.36, a[1]), (b[0], 0.36, b[1]), (b[0], 0, b[1])], (*col, 0.0))
            g.poly(PAINT, [(q[0], 0.36, q[1]) for q in P][::-1], (*(v * 1.2 for v in col), 0.0))
        # bags and planks under the scaffold
        for u, o, s_ in ((-6.3, 0.7, 0.34), (-5.8, 0.95, 0.28), (-5.95, 0.5, 0.4), (-3.9, 0.7, 0.32)):
            P = [f.p(u + s_ * math.cos(6.283 * k / 6), 0.02, o + s_ * math.sin(6.283 * k / 6)) for k in range(6)]
            t = f.p(u + 0.05, s_ * 1.7, o)
            q = [f.p(u + s_ * 0.85 * math.cos(6.283 * k / 6), s_ * 1.0, o + s_ * 0.85 * math.sin(6.283 * k / 6)) for k in range(6)]
            for k in range(6):
                m = (k + 1) % 6
                g.poly(PAINT, [P[m], P[k], q[k], q[m]], (0.03, 0.03, 0.034, 0.0))
                g.poly(PAINT, [q[m], q[k], t], (0.05, 0.05, 0.055, 0.0))
        for k in range(3):
            tube(g, PAINT, [f.p(-3.1 + 0.16 * k, 0.05, 0.75 + 0.1 * k), f.p(-3.0 + 0.1 * k, 2.1 + 0.25 * k, 0.1)], 0.06, (PLY, PLY2, PLY)[k], 4)

    # ---------------------------------------------------------------- roof
    def roof(self):
        super().roof()
        p, W2, D2, t, r = self.up, self.W / 2, self.D / 2, self.top, self.rng
        F = Face((0, 0, 1), 0.0)
        for x, z, w, d in ((-1.2, 3.2, 2.6, 1.5), (2.6, -3.2, 3.0, 1.2), (-4.6, 3.0, 1.6, 2.2)):     # tar and felt patches
            n = 7
            p.poly(PAINT, [(x + w / 2 * math.cos(6.283 * k / n) * r.uniform(0.8, 1.1), t + 0.02, z + d / 2 * math.sin(6.283 * k / n) * r.uniform(0.8, 1.1)) for k in range(n)][::-1], (0.012, 0.012, 0.014, 0.0))
        for x, z in ((-1.9, 1.9), (-0.8, 1.9)):                              # roof lights over the stairs
            box(p, PAINT, F, x - 0.48, x + 0.48, t, t + 0.3, z - 0.48, z + 0.48, STEEL, 0, ('bottom',))
            p.poly(GLOW, [(x - 0.4, t + 0.31, z + 0.4), (x + 0.4, t + 0.31, z + 0.4), (x + 0.4, t + 0.31, z - 0.4), (x - 0.4, t + 0.31, z - 0.4)], (0.16, 0.10, 0.04))
        # a shack somebody lives or smokes in
        x, z = 3.1, 2.4
        box(p, PAINT, F, x - 1.1, x + 1.1, t, t + 1.75, z - 0.8, z + 0.8, PLY2, 0, ('bottom',))
        rect(p, PAINT, F, x - 1.1, x - 0.1, t, t + 1.75, z + 0.815, PLY)
        rect(p, GLOW, F, x + 0.2, x + 0.85, t + 0.75, t + 1.3, z + 0.82, (0.75, 0.42, 0.14))
        n = 8
        for k in range(n):
            a, b = x - 1.35 + 2.7 * k / n, x - 1.35 + 2.7 * (k + 1) / n
            p.poly(PAINT, [(a, t + 1.78, z + 1.1), (b, t + 1.78, z + 1.1), (b, t + 2.1, z - 1.0), (a, t + 2.1, z - 1.0)], (0.24, 0.22, 0.20) if k % 2 else (0.17, 0.09, 0.05))
        for xx, zz in ((x - 0.9, z - 0.4), (x + 0.7, z + 0.2), (x, z - 0.6)):      # tyres hold the sheets down
            tube(p, PAINT, [(xx + 0.3 * math.cos(6.283 * k / 8), t + 2.12 - (zz - z + 1.0) * 0.15, zz + 0.3 * math.sin(6.283 * k / 8)) for k in range(9)], 0.11, DARK, 4)
        # sofa, crate and a string of lights: the best view in Rosengård
        for dx in (0.0, 0.75):
            box(p, PAINT, F, 0.2 + dx, 0.9 + dx, t + 0.1, t + 0.45, 3.5, 4.2, (0.30, 0.10, 0.06, 0.0), 0.03)
        box(p, PAINT, F, 0.2, 1.65, t + 0.45, t + 0.9, 3.4, 3.6, (0.34, 0.12, 0.07, 0.0), 0.03)
        a, b = (x - 1.0, t + 1.75, z + 0.9), (0.2, t + 2.3, 4.6)
        self.cable(p, a, b, 0.4, 0.02, 7)
        tube(p, PAINT, [(0.2, t, 4.6), (0.2, t + 2.35, 4.6)], 0.04, STEEL, 4)
        for k in range(1, 7):
            q = k / 7
            c = [a[i] + (b[i] - a[i]) * q for i in range(3)]
            c[1] -= 0.4 * 4 * q * (1 - q) + 0.08
            box(p, GLOW, F, c[0] - 0.05, c[0] + 0.05, c[1] - 0.05, c[1] + 0.05, c[2] - 0.05, c[2] + 0.05, (1.0, 0.62, 0.25), 0)
        # crooked aerials and dishes along the edge
        for x, h, lean in ((-5.6, 2.6, 0.5), (-2.2, 3.2, -0.4), (5.7, 2.3, 0.35), (1.9, 2.7, 0.15)):
            tube(p, PAINT, [(x, t + 0.2, 4.5), (x + lean, t + h, 4.4)], 0.04, STEEL, 4)
            for k in range(4):
                y = t + h - 0.15 - 0.22 * k
                q = x + lean * (y - t) / h
                tube(p, PAINT, [(q - 0.5 + 0.06 * k, y, 4.4), (q + 0.5 - 0.06 * k, y + 0.1 * lean, 4.4)], 0.022, STEEL, 3)
        self.cable(p, (-5.1, t + 2.4, 4.4), (-2.6, t + 3.0, 4.4), 0.7, 0.022)
        self.cable(p, (-2.6, t + 3.0, 4.4), (2.05, t + 2.6, 4.4), 1.0, 0.022)
        self.cable(p, (2.05, t + 2.6, 4.4), (6.05, t + 2.2, 4.4), 0.8, 0.022)

    def build(self, front, back, sides=None, fate=None, **kw):
        """fate: {(front?, u0, storey): what happened to that window}; the rest is drawn by chance."""
        self.fate = fate or {}
        super().build(front, back, sides, **kw)
        self.dress()
        print("WORN sign light", self.sign_light, "fire", self.fire)
        return self
