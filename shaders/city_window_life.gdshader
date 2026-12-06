shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley, specular_schlick_ggx;
#include "res://shaders/include/building_fade.gdshaderinc"

// Road step 30 (B6): living windows on the city's baked blocks, as a next pass on the block's own material
// (scripts/world/window_life.gd), so it draws only on the painted panes: `pane_ids` (art_src/city/window_life_tex.py)
// gives the pane's number at the pixel, `rects` its exact rect in UV. By day only curtains, blinds and the odd cat
// cover the painted glass; after dusk the pane is covered whole: a room light by its own clock, curtains lit from
// behind, a TV, a figure passing now and then, an open window with a fan, or dark glass when nobody is home.
// The building adds `life_seed`, so the same model differs per house. Looks only, from the clock and seeds.

uniform sampler2D pane_ids : filter_nearest, repeat_disable;
uniform vec4 rects[96];
uniform int count = 0;
uniform float emission_energy = 0.0; // CityAtmosphere.register_window(): 0 by day
uniform float hour = 12.0;           // CityAtmosphere.register_clock(): 7.0 .. 31.0 (past midnight + 24)
instance uniform float life_seed = 0.0;
instance uniform float life_ghost = 0.0; // CutawayService: the building's ghosting (transparency skips an ALPHA shader)
global uniform float world_time;
global uniform float wetness;
global uniform float night_amount;

const float PANE_H = 1.2; // metres: a pane's height, for the shapes inside

varying vec3 v_world_pos;

float h11(float x) {
	return fract(sin(x * 127.1 + 311.7) * 43758.5453);
}

void vertex() {
	VERTEX += NORMAL * 0.01; // a hair in front of the wall it repeats
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	// which way is up in the texture (the painted islands are often turned a quarter): before any discard
	mat2 m = mat2(dFdx(UV), dFdy(UV));
	vec2 gy = vec2(dFdx(v_world_pos.y), dFdy(v_world_pos.y));
	float det = determinant(m);
	vec2 up = abs(det) > 1e-14 ? transpose(inverse(m)) * gy : vec2(0.0, -1.0);
	int id = int(round(texture(pane_ids, UV).r * 255.0));
	if (id <= 0 || id > count || bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	vec4 r = rects[id - 1];
	vec2 q = (UV - r.xy) / r.zw;
	if (q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0) {
		discard;
	}
	// pane-local: x along, y up, 0..1; aspect = width / height
	vec2 uv;
	float aspect;
	if (abs(up.y) >= abs(up.x)) {
		uv = vec2(q.x, up.y < 0.0 ? 1.0 - q.y : q.y);
		aspect = r.z / r.w;
	} else {
		uv = vec2(q.y, up.x > 0.0 ? q.x : 1.0 - q.x);
		aspect = r.w / r.z;
	}
	vec2 size = vec2(PANE_H * clamp(aspect, 0.3, 3.0), PANE_H);
	vec2 p = uv * size; // metres from the lower left

	float base = float(id) * 1.37 + r.x * 91.3 + r.y * 47.1 + life_seed * 13.7;
	float s1 = h11(base);
	float s2 = h11(base + 1.0);
	float s3 = h11(base + 2.0);
	float s4 = h11(base + 3.0);
	float s5 = h11(base + 4.0);
	float s6 = h11(base + 5.0);

	// --- who is home: a room light with its own evening and morning ---
	float on_at = 15.4 + 3.2 * s1;
	float off_at = s2 > 0.9 ? 31.5 : 21.8 + 5.0 * s2;
	float lamp = step(on_at, hour) * step(hour, off_at);
	lamp = max(lamp, step(0.7, s3) * step(30.0 + 0.8 * s4, hour));
	float night = clamp(night_amount, 0.0, 1.0);

	// --- what hangs in the window: curtains in ten colours, blinds, a net curtain, or open with a fan ---
	vec3 pal[10] = vec3[](vec3(0.72, 0.20, 0.16), vec3(0.86, 0.70, 0.36), vec3(0.24, 0.42, 0.62), vec3(0.34, 0.52, 0.30),
		vec3(0.80, 0.78, 0.70), vec3(0.58, 0.30, 0.52), vec3(0.90, 0.52, 0.22), vec3(0.30, 0.62, 0.60),
		vec3(0.92, 0.88, 0.80), vec3(0.62, 0.16, 0.30));
	vec3 cloth = pal[int(s4 * 9.99)] * mix(0.8, 1.1, s5);
	float folds = 0.80 + 0.20 * sin(p.x * 40.0 + sin(p.y * 3.0) * 0.7);
	float cover = 0.0;
	vec3 cover_col = cloth * folds;
	float fan = 0.0;
	if (s6 < 0.12) {
		float slat = 0.75 + 0.25 * step(0.35, fract(p.y * 18.0));
		cover = step(1.0 - uv.y, mix(0.25, 0.95, s5));
		cover_col = mix(vec3(0.85, 0.83, 0.78), cloth, 0.35) * slat;
	} else if (s6 < 0.2) {
		cover = 0.55 * smoothstep(0.0, 0.08, uv.x) * smoothstep(0.0, 0.08, 1.0 - uv.x);
		cover_col = vec3(0.92, 0.90, 0.85) * (0.9 + 0.1 * sin(p.x * 90.0));
	} else if (s6 < 0.24) {
		vec2 fc = (p - size * vec2(0.5, 0.45)) / max(min(size.x, size.y) * 0.3, 0.05);
		float rr = length(fc);
		float a = atan(fc.y, fc.x) + world_time * 9.0;
		float blades = step(0.5, fract(a / 6.2831853 * 3.0));
		fan = step(rr, 1.0) * (0.25 + 0.75 * blades * step(0.18, rr)) + step(rr, 1.06) * step(0.94, rr);
	} else {
		float open_w = s5 < 0.12 ? 0.5 : mix(0.10, 0.32, s5);
		cover = step(min(uv.x, 1.0 - uv.x), open_w);
	}
	// a cat on the sill, one window in twenty, day and night
	float cat = 0.0;
	if (s3 < 0.05 && size.x > 0.45) {
		vec2 cp = (p - vec2(size.x * (0.25 + 0.5 * s2), 0.0)) / 0.13;
		float body = step(length(cp / vec2(1.25, 1.0) - vec2(0.0, 0.85)), 0.9);
		float head = step(length(cp - vec2(0.55, 1.95)), 0.48);
		float ears = (step(abs(cp.x - 0.38) + (cp.y - 2.55) * 0.9, 0.16) + step(abs(cp.x - 0.75) + (cp.y - 2.55) * 0.9, 0.16)) * step(2.3, cp.y);
		float tail = step(abs(cp.y - 0.25 - 0.25 * sin(cp.x * 2.2 + world_time * 1.3)), 0.12) * step(-2.1, cp.x) * step(cp.x, -0.6);
		cat = clamp(body + head + ears + tail, 0.0, 1.0);
	}
	// a figure crossing the room now and then (seen in lit rooms); the floor is under the sill
	float figure = 0.0;
	if (s2 < 0.35) {
		float period = 35.0 + 60.0 * s4;
		float tt = mod(world_time + s1 * 97.0, period) / 7.0;
		if (tt < 1.0) {
			float fx = mix(-0.4, size.x + 0.4, s5 < 0.5 ? tt : 1.0 - tt);
			vec2 fp = p - vec2(fx, -0.9);
			float torso = step(abs(fp.x), 0.21 - 0.05 * smoothstep(1.2, 1.5, fp.y)) * step(fp.y, 1.45);
			float headf = step(length(fp - vec2(0.0, 1.62)), 0.13);
			figure = clamp(torso + headf, 0.0, 1.0) * 0.85;
		}
	}

	// --- the picture ---
	vec3 room = mix(vec3(1.0, 0.80, 0.55), vec3(0.86, 0.92, 1.0), step(0.8, s4));
	// a ceiling lamp: bright under it, the corners and the floor darker, the back wall a shade warmer
	room *= 0.45 + 0.55 * smoothstep(0.95, 0.15, length((uv - vec2(0.5 + 0.3 * (s5 - 0.5), 0.85)) * vec2(1.1, 0.9)));
	room = mix(room * vec3(1.0, 0.86, 0.72), room, smoothstep(0.1, 0.45, uv.y));
	if (s1 > 0.86 && s6 >= 0.24) {
		float fl = 0.5 + 0.5 * h11(floor(mod(world_time, 600.0) * 6.0) + base); // mod: sin() of huge numbers goes blocky
		room = vec3(0.36, 0.50, 0.86) * (0.45 + 0.55 * fl);
	}
	float lit = lamp * night;
	vec3 inside = mix(vec3(0.018, 0.022, 0.028), room, lit);
	inside = mix(inside, inside * 0.18, figure * lit);
	inside = mix(inside, vec3(0.012), fan * 0.9);
	vec3 seen = mix(inside, cover_col * mix(0.22, 1.0, lit), cover);
	// by day only the cloth and the cat; after dusk the whole pane
	float alpha = max(max(cover, cat), fan * 0.9);
	alpha = mix(alpha * 0.95, 1.0, smoothstep(0.15, 0.6, night));
	ALBEDO = mix(mix(cover_col, vec3(0.03), cat) * (1.0 - night * 0.85), vec3(0.02), max(cat, fan) * night);
	// the building's ghosting fades the light as well: glow over 1.0 still reads bright at a quarter alpha
	float keep = 1.0 - life_ghost;
	EMISSION = seen * emission_energy * (1.0 - cat) * mix(0.55, 1.0, lit) * keep * keep;
	ALPHA = alpha * keep;
	ROUGHNESS = mix(mix(0.12, 0.85, max(cover, cat)), 0.2, wetness * 0.5);
	SPECULAR = mix(0.6, 0.3, cover);
}
