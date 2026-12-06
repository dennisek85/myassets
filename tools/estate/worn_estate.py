"""The other estate blocks in the run-down style of worn_kit.WornBlock: every balcony and window by chance, stains and repairs
placed from the bays, and one big thing of its own per building (the "own" method named in build_estate.py)."""
import math
import bpy
from estate_kit import Block, Face, CON, PAINT, GLOW, H, OUT, STEEL, DARK, FLASH, box, rect, sh, tube
from worn_kit import WornBlock, TARP, SHEET, CLOTHES, PLY, PLY2


class WornEstate(WornBlock):
    plain = 0.45                # share of balconies that stay ordinary
    sign_light, fire = None, None

    def clutter(self, p, f, u0, u1, y, s):
        r = self.rng
        if r.random() < self.plain:
            Block.clutter(self, p, f, u0, u1, y, s)
        else:
            r.choice((self.glazed, self.laundry, self.tarp_only, self.cloths, self.cloths))(p, f, u0, u1, y)

    def cloths(self, p, f, u0, u1, y):
        """A few big things over the rail and a line of washing: cheap, so most balconies can have it."""
        r, u = self.rng, u0 + 0.15
        while u < u1 - 0.5:
            w, h = r.uniform(0.4, 0.8), r.uniform(0.45, 0.95)
            c = r.choice(CLOTHES)
            p.poly(PAINT, [f.p(u, y + 2.0 - h, OUT), f.p(u + w, y + 2.0 - h + r.uniform(-.1, .1), OUT), f.p(u + w, y + 2.0, OUT - 0.04), f.p(u, y + 2.0, OUT - 0.04)], [sh(c, 0.75, 0.0)] * 2 + [c] * 2)
            u += w + r.uniform(0.15, 0.7)
        if r.random() < 0.5:
            self.dish(p, f, r.choice((u0 + 0.05, u1 - 0.05)), y + 1.1, OUT + 0.3, 0.46)

    def tarp_only(self, p, f, u0, u1, y):
        c = self.rng.choice((TARP, (0.05, 0.16, 0.08, 0.0), (0.30, 0.12, 0.04, 0.0), SHEET))
        n = 4
        for i in range(n):
            a, b = u0 - 0.1 + (u1 - u0 + 0.2) * i / n, u0 - 0.1 + (u1 - u0 + 0.2) * (i + 1) / n
            s0, s1 = 0.22 * math.sin(3.14 * i / n), 0.22 * math.sin(3.14 * (i + 1) / n)
            p.poly(PAINT, [f.p(a, y + 2.5, 0.0), f.p(a, y + 2.05 - s0, OUT + 0.6), f.p(b, y + 2.05 - s1, OUT + 0.6), f.p(b, y + 2.5, 0.0)], sh(c, 0.9 if i % 2 else 1.05, 0.0))

    def gable(self, f):
        Block.gable(self, f)
        half = self.D / 2
        for u in (-half + 0.8, half - 0.9):
            self.run(self.up, f, u, self.top - 0.02, 0.9, min(6.0, self.top - H - 0.5), self.panel(0.96), 0.4)

    def roof(self):
        Block.roof(self)
        p, W2, D2, t, r = self.up, self.W / 2, self.D / 2, self.top, self.rng
        for _ in range(max(2, int(self.W / 5))):        # tar patches
            x, z, w = r.uniform(-W2 + 2, W2 - 2), r.uniform(-D2 + 1.5, D2 - 1.5), r.uniform(1.2, 2.6)
            n = 7
            p.poly(PAINT, [(x + w / 2 * math.cos(6.283 * k / n) * r.uniform(.8, 1.1), t + 0.02, z + w * 0.35 * math.sin(6.283 * k / n) * r.uniform(.8, 1.1)) for k in range(n)][::-1], (0.02, 0.02, 0.022, 0.0))
        for k in range(max(2, int(self.W / 6))):         # crooked aerials
            x, h, lean = -W2 + 1.2 + (self.W - 2.4) * (k + r.random() * 0.6) / max(2, int(self.W / 6)), r.uniform(2.0, 3.2), r.uniform(-.5, .5)
            tube(p, PAINT, [(x, t + 0.2, D2 - 0.6), (x + lean, t + h, D2 - 0.7)], 0.04, STEEL, 4)
            for j in range(3):
                y = t + h - 0.15 - 0.24 * j
                q = x + lean * (y - t) / h
                tube(p, PAINT, [(q - 0.5, y, D2 - 0.7), (q + 0.5, y + 0.1 * lean, D2 - 0.7)], 0.022, STEEL, 3)

    def dress(self):
        for f, pattern, width in ((self.front, self._front, self.W), (self.back, self._back, self.W)):
            bays = self.bays(pattern, width)
            for i, (c, u0, u1) in enumerate(bays):
                if i and c not in "SB" and bays[i - 1][0] not in "SB" and self.rng.random() < 0.6:
                    self.run(self.up, f, u0, self.top - 0.02, 0.5, min(5.0, self.top - H - 0.3), self.panel(0.96), 0.4)
                if c in "Ww" and self.rng.random() < 0.3:
                    s = self.rng.randrange(1, self.floors)
                    self.patch(self.up, f, u0 + 0.25, u0 + 0.25 + min(1.3, (u1 - u0) * 0.5), s * H + 0.12, s * H + 0.75, self.rng.choice(("sheet", "concrete")))
                if c == "W" and self.rng.random() < 0.2:
                    s = self.rng.randrange(1, self.floors)
                    self.wound(self.up, f, u1 - 0.35, s * H + 1.5, 0.6, 1.3)
        if self.own:
            getattr(self, self.own)()

    # ---------------------------------------------------------------- one thing of its own
    def letters(self, part, mat, f, text, u, y, h, o, col, skip=""):
        cu = bpy.data.curves.new("t", 'FONT')
        cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u, cu.offset = text, 1.0, 'CENTER', 'CENTER', 1, 0.02
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        m = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        X, Y = [v.co.x for v in m.vertices], [v.co.y for v in m.vertices]
        k, cx, cy = h / (max(Y) - min(Y)), (max(X) + min(X)) / 2, (max(Y) + min(Y)) / 2
        for q in m.polygons:
            part.poly(mat, [f.p(u + (m.vertices[i].co.x - cx) * k, y + (m.vertices[i].co.y - cy) * k, o) for i in q.vertices], col)
        bpy.data.objects.remove(ob)

    def q3(self):
        """A painted growth curve, ten metres high: Nordlys' old slogan wall."""
        f, p = self.right, self.up
        u0, y0 = -3.4, 6.0
        rect(p, PAINT, f, u0 - 0.6, u0 + 7.4, y0 - 0.9, y0 + 10.2, 0.016, (0.40, 0.38, 0.33, 0.0))
        pts = [(0, 0.6), (1.3, 1.4), (2.6, 1.1), (3.9, 3.2), (5.0, 4.6), (6.2, 8.6)]
        for (a, b), (c, d) in zip(pts, pts[1:]):
            l = math.hypot(c - a, d - b)
            nx, ny = -(d - b) / l * 0.22, (c - a) / l * 0.22
            p.poly(PAINT, [f.p(u0 + a - nx, y0 + b - ny, 0.03), f.p(u0 + c - nx, y0 + d - ny, 0.03), f.p(u0 + c + nx, y0 + d + ny, 0.03), f.p(u0 + a + nx, y0 + b + ny, 0.03)], (0.45, 0.04, 0.03, 0.0))
        p.poly(PAINT, [f.p(u0 + 5.5, y0 + 8.4, 0.035), f.p(u0 + 7.0, y0 + 8.1, 0.035), f.p(u0 + 6.6, y0 + 9.8, 0.035)], (0.45, 0.04, 0.03, 0.0))
        rect(p, PAINT, f, u0 - 0.1, u0, y0, y0 + 9.4, 0.03, (0.06, 0.07, 0.10, 0.0))
        rect(p, PAINT, f, u0 - 0.1, u0 + 6.8, y0 - 0.1, y0, 0.03, (0.06, 0.07, 0.10, 0.0))
        self.letters(p, PAINT, f, "Q3 ÄR DU", u0 + 2.1, y0 + 8.9, 0.75, 0.04, (0.05, 0.10, 0.28, 0.0))
        for _ in range(22):
            u, y, s = u0 + self.rng.uniform(-.5, 7.2), y0 + self.rng.uniform(-.8, 10), self.rng.uniform(0.12, 0.45)
            p.poly(CON, [f.p(u + s * math.cos(6.283 * k / 5) * self.rng.uniform(.6, 1.3), y + s * math.sin(6.283 * k / 5) * self.rng.uniform(.6, 1.3), 0.06) for k in range(5)], self.panel(0.96))

    def roof_sign(self):
        """ROSENGÅRD in lights on the roof; the E is dark and the D hangs."""
        f = Face((0, 0, 1), self.D / 2 - 0.5)
        p, t = self.up, self.top
        word = "ROSENGÅRD"
        step = (self.W - 2.0) / len(word)
        for i, ch in enumerate(word):
            u = -self.W / 2 + 1.0 + step * (i + 0.5)
            lit = i != 3
            self.letters(p, GLOW if lit else PAINT, f, ch, u, t + 2.0 - (0.35 if i == 8 else 0), 1.5, 0.0, (0.95, 0.16, 0.10) if lit else (0.07, 0.05, 0.05, 0.0))
            for du in (-0.35, 0.35):
                tube(p, PAINT, [f.p(u + du, t, -0.12), f.p(u + du, t + 2.9, -0.12)], 0.04, STEEL, 4)
        for y in (1.15, 2.85):
            tube(p, PAINT, [f.p(-self.W / 2 + 0.8, t + y, -0.12), f.p(self.W / 2 - 0.8, t + y, -0.12)], 0.045, STEEL, 4)

    def burnt(self):
        """A corner that burnt on two floors, with tarpaulins where the windows were."""
        f, p = self.front, self.up
        u1 = self.W / 2
        for s in (2, 3):
            y = s * H
            self.soot(p, f, u1 - 1.4, y + 2.1, 2.7, min(2.6, self.top - y - 2.1), self.panel(0.96))
        P = [(u1 - 2.9, 11.0), (u1 - 0.1, 10.8), (u1 - 0.15, 6.4), (u1 - 1.2, 5.9), (u1 - 2.6, 6.6)]
        for a, b in zip(P, P[1:] + P[:1]):
            p.poly(PAINT, [f.p(u1 - 1.4, 8.6, 0.32), f.p(*a, 0.12), f.p(*b, 0.12)], [sh(TARP, 1.15, 0.0), TARP, sh(TARP, 0.75, 0.0)])
        for u in (u1 - 2.2, u1 - 0.9):
            tube(p, PAINT, [f.p(u, 11.1, 0.2), f.p(u + 0.1, 5.2, 0.35)], 0.025, (0.4, 0.3, 0.12, 0.0), 3)

    def star_roof(self):
        """A home-made advent star on the roof, three metres across, and lights along the whole edge."""
        f, p, t = self.front, self.up, self.top
        self.star(p, f, 0.0, t + 2.4, -0.4, 1.6)
        for du in (-0.5, 0.5):
            tube(p, PAINT, [f.p(du * 2, t, -0.6), f.p(du * 0.5, t + 1.8, -0.5)], 0.05, STEEL, 4)
        n = int(self.W / 0.9)
        for k in range(n + 1):
            u = -self.W / 2 + self.W * k / n
            c = ((1.0, 0.55, 0.18), (0.2, 0.85, 0.3), (1.0, 0.14, 0.1), (0.25, 0.4, 1.0))[k % 4]
            if self.rng.random() < 0.82:
                y = t + 0.24 - 0.12 * abs(math.sin(k * 1.3))
                box(p, GLOW, f, u - 0.06, u + 0.06, y - 0.06, y + 0.06, 0.05, 0.14, c, 0, ('back', 'bottom'))

    def build(self, front, back, sides=None, own=None, plain=0.45, **kw):
        self._front, self._back, self.own, self.plain = front, back, own, plain
        return super().build(front, back, sides, **kw)
