shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
#include "res://shaders/include/building_fade.gdshaderinc"

// One shader for every window in the estate. Glass reflects the sky; behind it a fake room is
// traced per pixel (interior mapping), so no interior geometry is needed.
// Mesh data: UV = 0..1 across the pane, UV2 = pane size in metres,
// COLOR = (random a, lit 0/1, random b, kind). Kind 0 = flat, 1 = shop.
// Local X/Z faces only (the building's own axes).

uniform float emission_energy = 1.0; // driven by CityAtmosphere.register_window()
uniform vec3 light_color : source_color = vec3(1.0, 0.851, 0.627); // #FFD9A0
uniform vec3 room_tint : source_color = vec3(1.0);
uniform vec3 frame_color : source_color = vec3(0.30, 0.31, 0.31);
global uniform float wetness;
global uniform float world_time;

varying vec3 v_world_pos;
varying vec3 v_local_nrm;

float h21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_local_nrm = NORMAL;
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	float ra = COLOR.r;
	float lit = COLOR.g;
	float rb = COLOR.b;
	bool shop = COLOR.a > 0.5;
	vec2 size = UV2;
	vec2 p = vec2(UV.x, 1.0 - UV.y) * size; // metres from the lower left corner

	// --- Frame, mullions, sill ---
	float aa = max(fwidth(p.x) + fwidth(p.y), 0.004) * 0.5;
	vec2 edge = min(p, size - p);
	float fr = 1.0 - smoothstep(0.055, 0.055 + aa, min(edge.x, edge.y));
	if (shop) {
		float bay = size.x / max(1.0, floor(size.x / 1.15 + 0.5));
		float mx = abs(fract(p.x / bay + 0.5) - 0.5) * bay;
		fr = max(fr, 1.0 - smoothstep(0.03, 0.03 + aa, mx));
		fr = max(fr, 1.0 - smoothstep(0.03, 0.03 + aa, abs(p.y - size.y + 0.48)));
		fr = max(fr, 1.0 - smoothstep(0.24, 0.24 + aa, p.y));
	} else {
		float split = size.x * (ra > 0.5 ? 0.64 : 0.36);
		fr = max(fr, 1.0 - smoothstep(0.032, 0.032 + aa, abs(p.x - split)));
	}

	// --- Trace a box room behind the pane, in the building's axes ---
	vec3 n = normalize(v_local_nrm);
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 ray_w = v_world_pos - INV_VIEW_MATRIX[3].xyz;
	vec3 ray_l = transpose(mat3(MODEL_MATRIX)) * ray_w;
	vec3 d = vec3(dot(ray_l, right), ray_l.y, dot(ray_l, -n));
	d.z = max(d.z, 0.0001);
	float depth = shop ? 3.6 : 3.2;
	float pad = shop ? 0.0 : 0.9;
	vec2 lo = vec2(-pad, shop ? -0.2 : -0.85);
	vec2 hi = size + vec2(pad, shop ? 0.25 : 0.35);
	vec2 tw = (mix(lo, hi, step(vec2(0.0), d.xy)) - p) / (abs(d.xy) + 1e-4) * sign(d.xy + vec2(1e-5));
	float tz = depth / d.z;
	float t = min(tz, min(tw.x, tw.y));
	vec3 hit = vec3(p, 0.0) + d * t;

	float rc = h21(vec2(ra * 13.0, rb * 7.0));
	vec3 paper = rc < 0.4 ? vec3(0.62, 0.54, 0.42) : (rc < 0.6 ? vec3(0.50, 0.53, 0.50) : (rc < 0.8 ? vec3(0.60, 0.40, 0.26) : vec3(0.44, 0.52, 0.58)));
	vec3 wall = (shop ? mix(vec3(0.62, 0.54, 0.42), vec3(0.50, 0.52, 0.50), rb) : paper) * mix(0.75, 1.1, ra);
	vec3 room;
	if (t == tw.y && d.y < 0.0) {
		room = shop ? mix(vec3(0.19, 0.17, 0.15), vec3(0.25, 0.23, 0.20), mod(floor(hit.x / 0.5) + floor(hit.z / 0.5), 2.0)) : mix(vec3(0.24, 0.15, 0.085), vec3(0.30, 0.25, 0.19), step(0.6, rb)) * (0.82 + 0.18 * step(0.06, fract(hit.x / 0.22)));
		if (!shop) {
			// Rug
			vec2 rq = abs(vec2(hit.x - size.x * 0.5, hit.z - 1.5)) - vec2(0.85, 0.6);
			vec3 rug = mix(vec3(0.34, 0.09, 0.07), vec3(0.14, 0.20, 0.28), step(0.5, rc)) * (max(rq.x, rq.y) > -0.12 ? 1.5 : 1.0);
			room = mix(room, rug, step(max(rq.x, rq.y), 0.0) * step(0.3, ra));
		}
	} else if (t == tw.y) {
		room = vec3(0.85, 0.82, 0.75);
	} else {
		room = wall;
		float along = (t == tw.x) ? hit.z : hit.x;
		if (shop) {
			// Shelves with goods
			vec2 sc = vec2(0.17, 0.38);
			vec2 id = floor(vec2(along, hit.y) / sc);
			vec2 f = fract(vec2(along, hit.y) / sc);
			vec3 goods = 0.18 + 0.55 * vec3(h21(id + 1.3), h21(id + 7.7), h21(id + 3.1));
			goods = mix(vec3(dot(goods, vec3(0.33))), goods, 0.55);
			float item = step(0.08, f.x) * step(f.y, 0.45 + 0.45 * h21(id + 9.0)) * step(hit.y, 1.9) * step(0.15, h21(id + 4.0));
			room = mix(room * 0.55, goods, item);
			room = mix(room, vec3(0.16, 0.13, 0.10), step(0.9, f.y) * step(hit.y, 1.95));
		} else {
			// A picture or bookcase on the back wall
			vec2 q = vec2(along - size.x * ra, hit.y - 0.9);
			room = mix(room, vec3(0.16, 0.12, 0.10) + 0.18 * h21(vec2(ra, rb)), step(abs(q.x), 0.35) * step(abs(q.y), 0.28));
		}
	}
	if (!shop) {
		// Table with a cloth, then a sofa or sideboard along the back wall: boxes seen from above
		float ty = (-0.12 - p.y) / min(d.y, -1e-4);
		vec3 th2 = vec3(p, 0.0) + d * ty;
		vec2 tq = abs(vec2(th2.x - size.x * (0.25 + 0.5 * rb), th2.z - 1.05)) - vec2(0.55, 0.38);
		float sy = (-0.05 + 0.35 * step(0.5, rc) - p.y) / min(d.y, -1e-4);
		vec3 sh2 = vec3(p, 0.0) + d * sy;
		float bz = (2.45 - 0.0) / d.z;
		vec3 fh = vec3(p, 0.0) + d * bz;
		float sofa_x = size.x * (0.3 + 0.5 * ra);
		vec3 sofa = rc < 0.3 ? vec3(0.22, 0.10, 0.07) : (rc < 0.7 ? vec3(0.16, 0.17, 0.15) : vec3(0.30, 0.24, 0.16));
		if (ty > 0.0 && ty < t && max(tq.x, tq.y) < 0.0 && rc > 0.25) {
			room = mix(vec3(0.42, 0.28, 0.16), vec3(0.70, 0.66, 0.58), step(0.6, rb)) * (0.85 + 0.15 * step(0.03, abs(tq.x + 0.3)));
			hit = th2;
		} else if (sy > 0.0 && sy < t && sh2.z > 2.45 && abs(sh2.x - sofa_x) < 1.0) {
			room = sofa * 1.5;
			hit = sh2;
		} else if (bz < t && fh.y < -0.05 + 0.35 * step(0.5, rc) && abs(fh.x - sofa_x) < 1.0) {
			room = sofa * (0.8 + 0.2 * step(0.04, fract(fh.x / 0.66)));
			hit = fh;
		}
	}
	if (shop) {
		// Free-standing display shelf just inside the glass, seen from above: front, then top
		float st = 0.55 / d.z;
		vec3 sh = vec3(p, 0.0) + d * st;
		float top_t = (0.95 - p.y) / min(d.y, -1e-4);
		vec3 th = vec3(p, 0.0) + d * top_t;
		if (st < t && sh.y > 0.0 && sh.y < 0.95 && step(0.16, fract(sh.x / 2.3 + ra)) > 0.5) {
			vec2 sc2 = vec2(0.21, 0.32);
			vec2 id2 = floor(sh.xy / sc2);
			vec2 f2 = fract(sh.xy / sc2);
			vec3 g2 = 0.16 + 0.62 * vec3(h21(id2 + 2.1), h21(id2 + 5.4), h21(id2 + 8.8));
			g2 = mix(vec3(dot(g2, vec3(0.33))), g2, 0.6);
			room = mix(vec3(0.13, 0.11, 0.09), g2, step(0.08, f2.x) * step(0.06, f2.y) * step(f2.y, 0.6 + 0.35 * h21(id2)));
			hit = sh;
		} else if (top_t > 0.0 && top_t < t && th.z > 0.55 && th.z < 1.05 && step(0.16, fract(th.x / 2.3 + ra)) > 0.5) {
			vec2 id3 = floor(vec2(th.x / 0.26, th.z / 0.25));
			vec3 g3 = 0.18 + 0.55 * vec3(h21(id3 + 1.9), h21(id3 + 6.2), h21(id3 + 3.7));
			room = mix(vec3(dot(g3, vec3(0.33))), g3, 0.6);
			hit = th;
		}
	}
	// Ceiling lamp falloff, darker in the far corners
	vec3 lamp = vec3(size.x * 0.5, hi.y - 0.3, depth * 0.45);
	float lamp_d = length(hit - lamp);
	float glow = shop ? 1.15 / (1.0 + 0.10 * lamp_d * lamp_d) : 1.25 / (1.0 + 0.28 * lamp_d * lamp_d);
	vec3 inside = room * glow * room_tint;

	// --- Curtains, blinds, plants, TV (flats only) ---
	if (!shop) {
		float folds = 0.78 + 0.22 * sin(p.x * 46.0 + sin(p.y * 2.0) * 0.8);
		vec3 cloth = mix(vec3(0.78, 0.66, 0.46), mix(vec3(0.50, 0.24, 0.18), vec3(0.42, 0.47, 0.44), ra), step(0.6, rb)) * folds;
		float open_w = rb < 0.18 ? 0.5 : mix(0.10, 0.24, ra);
		float curtain = step(min(UV.x, 1.0 - UV.x), open_w) * step(rb, 0.72);
		inside = mix(inside, cloth * 0.62, curtain * 0.94);
		float blind = step(0.86, rb) * step(UV.y, 0.35 + 0.5 * ra);
		inside = mix(inside, vec3(0.62, 0.58, 0.50) * (0.7 + 0.3 * step(0.3, fract(p.y * 22.0))), blind * 0.9);
		vec2 pl = (p - vec2(size.x * (0.25 + 0.5 * ra), 0.16)) / vec2(0.22, 0.24);
		float plant = step(length(pl) + 0.35 * sin(atan(pl.y, pl.x) * 7.0 + rb * 20.0) * 0.5, 0.85) * step(0.45, ra) * step(rb, 0.8);
		inside = mix(inside, vec3(0.025, 0.04, 0.02), plant);
	}
	vec3 lamp_col = light_color;
	if (!shop && ra > 0.88) {
		// TV instead of a lamp
		float fl = 0.55 + 0.45 * h21(vec2(floor(world_time * 5.0 + ra * 90.0), rb));
		lamp_col = vec3(0.34, 0.48, 0.80) * fl;
	} else if (!shop) {
		lamp_col = mix(lamp_col, vec3(1.0, 0.72, 0.42), step(0.7, fract(ra * 7.3)) * 0.8);
	}

	float glass = 1.0 - fr;
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	// Unlit rooms still show a little of the street light that falls in
	vec3 light_in = lamp_col * emission_energy * lit + vec3(0.022, 0.026, 0.032) * (shop ? 2.2 : 1.0);
	EMISSION = inside * light_in * glass * (1.0 - 0.6 * fres);
	ALBEDO = mix(vec3(0.016, 0.020, 0.022), frame_color * mix(1.0, 0.75, wetness), fr);
	ROUGHNESS = mix(0.07 + 0.05 * rb, 0.5, fr);
	SPECULAR = mix(0.75, 0.4, fr);
	// Old panes are never quite flat, so neighbouring reflections differ
	vec3 warp = vec3((h21(vec2(ra, 1.0)) - 0.5), (h21(vec2(rb, 2.0)) - 0.5), 0.0) * 0.05 * glass;
	NORMAL = normalize(NORMAL + warp);
}
