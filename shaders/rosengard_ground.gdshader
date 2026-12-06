shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;
#include "res://shaders/include/wet_ground.gdshaderinc"

// Unified SLASK wet-ground shader for authored road curves, concrete paving, dead grass, and slush.
// Vertex COLOR channels:
//   R = asphalt mask (1 = road asphalt, 0 = paving/grass)
//   G = secondary mask: on road -> centre-line dash enable; off road -> dead grass mask (1 = grass, 0 = paving)
//   B = crosswalk zebra zone on road (1 = zebra stripes) / darker concrete kerb off road
//   A = extra slush/gutter accumulation weight
// On road strips: UV.x = signed cross-road coord (-1..+1), UV.y = arc length in metres.

uniform sampler2D tex_asphalt_diff : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_asphalt_nor : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_asphalt_rough : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;

uniform sampler2D tex_paving_diff : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_paving_nor : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_paving_arm : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_grass_diff : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_grass_nor : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;

// Baked by ContactMap: R = contact shadow, G = dirt and slush apron around things on the ground.
uniform sampler2D tex_contact : hint_default_black, filter_linear, repeat_disable;
uniform vec4 contact_rect = vec4(-47.5, -47.5, 95.0, 95.0);

// Tyre tracks and footprints in the snow (TrackMap, scripts/world/track_map.gd): a world-locked, wrapping window of
// TRACK_SPAN x TRACK_SPAN texels around the camera, drawn on the GPU as soft quads (shaders/track_stamp.gdshader).
// Premultiplied by coverage: R = c * when, G = c * kind (1 tyre, 0 foot), A = c, so linear filtering is exact.
// track_rect = window origin x, z (m), snow fallen now (same base as `when`), 1 = on.
global uniform sampler2D track_map : filter_linear, repeat_enable;
global uniform vec4 track_rect;
const float TRACK_TEXEL = 0.0625;
const float TRACK_SPAN = 1600.0;
const float TRACK_FILL = 2.0; // this much new snow (in cover units, about an hour of snowfall) fills a track in

// Scanned snow (CC0, docs/CREDITS.md), packed by hand: crust (Poly Haven snow_02) R,G = normal XY, B = roughness,
// A = brightness grain around 0.5; grass (ambientCG Snow015) R,G = normal XY, B = AO, A = where snow lies over grass.
// Globals so they load once at start (no stall the first time it snows); 1K each, BPTC: about 2.7 MB VRAM together.
global uniform sampler2D snow_crust : filter_linear_mipmap_anisotropic, repeat_enable;
global uniform sampler2D snow_grass : filter_linear_mipmap_anisotropic, repeat_enable;
const float SNOW_TILE_A = 2.6; // metres per repeat of the first tap
const float SNOW_TILE_B = 3.7; // and of the second, turned: the two never line up from the camera

const vec3 PAVING_AVG = vec3(0.208, 0.193, 0.159); // linear mean of the paving
const float GRASS_AVG = 0.246; // and its luminance, for the grass

uniform vec3 asphalt_tint : source_color = vec3(0.54, 0.56, 0.59);
uniform vec3 paving_tint : source_color = vec3(0.42, 0.415, 0.40);   // dry concrete slabs, darken when wet
uniform vec3 kerb_tint : source_color = vec3(0.46, 0.46, 0.44);
uniform vec3 grass_tint : source_color = vec3(0.37, 0.38, 0.27);    // #5E6146 yellow-olive dead grass
uniform vec3 lane_paint : source_color = vec3(0.60, 0.61, 0.60);
uniform vec3 slush_tint : source_color = vec3(0.42, 0.45, 0.48);    // #7E8A96 wet slush grey-blue

varying vec3 v_world_pos;
varying vec3 v_world_nrm;
varying vec4 v_mask;
varying float v_wet;

vec2 rot2(vec2 p, float a) {
	float c = cos(a);
	float s = sin(a);
	return mat2(vec2(c, s), vec2(-s, c)) * p;
}

float fbm2(vec2 p) {
	float v = 0.0;
	float amp = 0.5;
	for (int i = 0; i < 4; i++) {
		v += amp * wg_noise(p);
		p *= 2.03;
		amp *= 0.5;
	}
	return v;
}

// How deep the tracks are here: x = tyre, y = foot (0..1). One filtered sample; fades out over the window's last 3 m.
vec2 track_depth(vec2 wp) {
	vec2 rel = wp - track_rect.xy;
	float span_m = TRACK_TEXEL * TRACK_SPAN;
	float edge = min(min(rel.x, rel.y), min(span_m - rel.x, span_m - rel.y));
	if (edge <= 0.0) {
		return vec2(0.0);
	}
	vec4 t = textureLod(track_map, wp / span_m, 0.0); // no mipmaps: one bilinear sample
	if (t.a < 0.01) {
		return vec2(0.0);
	}
	float when = t.r / t.a;
	float kind = clamp(t.g / t.a, 0.0, 1.0);
	float d = clamp(t.a, 0.0, 1.0) * (1.0 - smoothstep(0.0, TRACK_FILL, track_rect.z - when)) * smoothstep(0.0, 3.0, edge);
	return vec2(d * kind, d * (1.0 - kind));
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	v_mask = COLOR;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float up = smoothstep(0.55, 0.95, v_world_nrm.y);
	float is_road = v_mask.r;
	float is_grass = (1.0 - is_road) * v_mask.g;
	float is_paving = (1.0 - is_road) * (1.0 - v_mask.g);
	vec2 cuv = (wp - contact_rect.xy) / contact_rect.zw;
	vec2 contact = texture(tex_contact, cuv).rg * step(abs(cuv.x - 0.5), 0.5) * step(abs(cuv.y - 0.5), 0.5);

	// Dual-scale stochastic asphalt sample so large areas never tile visibly
	vec2 uv_a = wp / 3.9;
	vec2 uv_b = rot2(wp / 6.3, 0.64) + vec2(11.3, 5.9);
	float st_blend = smoothstep(0.34, 0.66, fbm2(wp * 0.15));
	vec3 asp_alb = mix(texture(tex_asphalt_diff, uv_a).rgb, texture(tex_asphalt_diff, uv_b).rgb, st_blend);
	float asp_rgh = mix(texture(tex_asphalt_rough, uv_a).r, texture(tex_asphalt_rough, uv_b).r, st_blend);
	vec3 asp_nor = normalize(mix(texture(tex_asphalt_nor, uv_a).rgb * 2.0 - 1.0, texture(tex_asphalt_nor, uv_b).rgb * 2.0 - 1.0, st_blend)) * 0.5 + 0.5;

	float macro = fbm2(wp * 0.16 + vec2(3.1, -2.4));
	float detail = wg_noise(wp * 0.85);
	float fine = wg_noise(wp * 3.4);

	// Gradients taken outside the branches below, so mip levels stay correct.
	vec2 wp_dx = dFdx(wp);
	vec2 wp_dy = dFdy(wp);
	vec3 ground_nor = asp_nor;
	float ground_rgh = 0.82;

	// 1. Square concrete slabs with moss in the joints; kerbs use the same stone without joints
	vec3 pav_col = vec3(0.0);
	if (is_paving > 0.01) {
		float ps = 1.8;
		vec3 pd = textureGrad(tex_paving_diff, wp / ps, wp_dx / ps, wp_dy / ps).rgb / PAVING_AVG;
		float rgh = textureGrad(tex_paving_arm, wp / ps, wp_dx / ps, wp_dy / ps).g;
		// Matches the texture's 0.6 m slabs, so whole slabs differ in tone
		vec2 slab = floor(wp / (ps / 3.0));
		float slab_var = 0.80 + 0.36 * wg_hash21(slab) + 0.10 * (macro - 0.5);
		pav_col = paving_tint * mix(vec3(1.0), pd, 0.80) * slab_var;
		float kerb = clamp(v_mask.b, 0.0, 1.0);
		pav_col = mix(pav_col, kerb_tint * (0.75 + 0.4 * asp_alb.r), kerb);
		// Trodden dirt and old stains
		pav_col *= mix(0.62, 1.06, smoothstep(0.18, 0.62, macro * 0.7 + detail * 0.3));
		ground_nor = mix(textureGrad(tex_paving_nor, wp / ps, wp_dx / ps, wp_dy / ps).rgb, asp_nor, kerb);
		ground_rgh = rgh;
	}

	// 2. Dead November grass (#5E6146 olive-brown) over bare mud
	vec3 grs_col = vec3(0.0);
	if (is_grass > 0.01) {
		float gs = 2.8;
		vec3 gd = textureGrad(tex_grass_diff, wp / gs, wp_dx / gs, wp_dy / gs).rgb;
		float lum = dot(gd, vec3(0.299, 0.587, 0.114)) / GRASS_AVG;
		// Yellow-green lawn with drifts of wet brown leaves
		float drift = smoothstep(0.36, 0.66, wg_noise(wp * 0.55 + 17.0) * 0.7 + fine * 0.3);
		grs_col = mix(grass_tint * 1.25 * mix(0.30, 1.0, lum), gd * vec3(0.50, 0.44, 0.40), drift) * (0.82 + 0.30 * fine);
		float mud = smoothstep(0.56, 0.74, macro * 0.65 + detail * 0.35);
		grs_col = mix(grs_col, vec3(0.060, 0.047, 0.036) * (0.6 + 0.5 * lum), mud * 0.7);
		ground_nor = textureGrad(tex_grass_nor, wp / gs, wp_dx / gs, wp_dy / gs).rgb;
	}

	// 3. Curved road asphalt + tyre ruts + Swedish dashed centre line + zebra crossings
	float cross_u = abs(UV.x);
	float gutter = smoothstep(0.70, 0.98, cross_u) * is_road;
	// Painted wear (ruts, patches, oil) hides under settling snow: only real tracks show then (decisions 3 Dec, round 3),
	// and road strips (which have it) and junctions (which do not) look the same under the slush.
	float snow_hide = smoothstep(0.0, 0.25, snow.x);
	float rut = exp(-pow((abs(cross_u - 0.46) - 0.14) * 7.5, 2.0)) * is_road * (1.0 - snow_hide);
	vec3 rd_col = asp_alb * asphalt_tint * mix(1.0, 0.80, rut * 0.65) * mix(1.0, 0.58, gutter * 0.70);
	rd_col *= mix(0.80, 1.30, smoothstep(0.30, 0.68, macro * 0.6 + detail * 0.4)); // sun-bleached and patched areas

	// Repair patches with tar seams, and oil where cars stop
	if (is_road > 0.5 && UV.y > 0.5) {
		vec2 pc = vec2(UV.x * 1.4 + 10.0, UV.y / 5.5);
		vec2 pid = floor(pc);
		vec2 pf = fract(pc);
		vec2 ph = wg_hash22(pid + 7.0);
		vec2 ins = vec2(0.10, 0.16) + ph * 0.18;
		float inside = step(0.70, wg_hash21(pid + 3.0)) * step(ins.x, pf.x) * step(pf.x, 1.0 - ins.y) * step(ins.y, pf.y) * step(pf.y, 1.0 - ins.x);
		vec2 ed = min(pf - ins.xy, vec2(1.0 - ins.y, 1.0 - ins.x) - pf) * vec2(2.8, 5.5);
		float seam = inside * (1.0 - smoothstep(0.02, 0.10, min(ed.x, ed.y)));
		inside *= 1.0 - snow_hide;
		seam *= 1.0 - snow_hide;
		rd_col *= mix(1.0, 0.72 + 0.22 * ph.x, inside);
		rd_col *= 1.0 - 0.45 * seam;
		float oil = smoothstep(0.70, 0.82, wg_noise(wp * 0.62 + 40.0)) * smoothstep(0.3, 0.7, wg_noise(wp * 2.4 + 9.0));
		rd_col *= 1.0 - 0.40 * oil * (1.0 - snow_hide);
	}

	float paint_wear = smoothstep(0.32, 0.76, asp_rgh * 0.5 + detail * 0.55) * (1.0 - rut * 0.55);
	float centre_line = (1.0 - smoothstep(0.018, 0.032, cross_u)) * step(0.45, fract(UV.y * 0.16)) * v_mask.g * is_road;
	float zebra_bar = smoothstep(0.32, 0.38, fract(UV.x * 3.5)) * (1.0 - smoothstep(0.80, 0.86, fract(UV.x * 3.5)))
	                  * (1.0 - smoothstep(0.84, 0.90, cross_u)) * v_mask.b * is_road;
	float paint_m = clamp(max(centre_line, zebra_bar) * 0.68 * paint_wear, 0.0, 1.0) * (1.0 - 0.6 * snow_hide);
	rd_col = mix(rd_col, lane_paint, paint_m);

	vec3 col = rd_col * is_road + pav_col * is_paving + grs_col * is_grass;

	// Where things stand: grit washed against walls and feet, then a soft dark contact
	float apron = contact.g * (1.0 - is_road);
	float grit = smoothstep(0.30, 0.85, apron * 0.95 + (fine - 0.5) * 0.55 + (detail - 0.5) * 0.35);
	col = mix(col, vec3(0.052, 0.047, 0.040) * (0.7 + 0.6 * fine), grit * 0.72);
	col *= 1.0 - 0.62 * contact.r;

	// Puddles & wetness across asphalt and paving (less mirror-like on grass)
	float puddle_bias = gutter * 0.22 + v_mask.a * 0.15 - is_grass * 0.28;
	float puddle_field = macro * 0.78 + detail * 0.22 + puddle_bias;
	float puddle = smoothstep(0.57 - wetness * 0.20, 0.64 - wetness * 0.14, puddle_field) * up * (1.0 - is_grass * 0.80);
	float water_pool = clamp(puddle * wetness, 0.0, 1.0);

	// Wet slush flecks along kerbs, plaza edges, and between tyre ruts
	float slush_n = wg_noise(wp * 1.4) * 0.55 + wg_noise(wp * 4.9) * 0.30 + fine * 0.15;
	float slush_zone = clamp(gutter * 0.90 + v_mask.a * 0.85 + is_grass * 0.17 + apron * 0.62, 0.0, 1.0) * (1.0 - rut * 0.92);
	float slush = smoothstep(0.62 - slush_zone * 0.40, 0.80 - slush_zone * 0.32, slush_n) * slush_zone;

	col *= mix(1.0, mix(0.60, 0.40, is_paving), wetness * (mix(0.45, 0.72, is_paving) + mix(0.55, 0.28, is_paving) * puddle) * (1.0 - is_grass * 0.45));
	col = mix(col, slush_tint * (0.62 + 0.55 * slush_n), slush * 0.74);

	float base_rough = mix(mix(ground_rgh, asp_rgh, is_road), 0.92, is_grass);
	float wet_rough = mix(base_rough, base_rough * mix(0.46, 0.24, is_paving), wetness * up * (1.0 - is_grass * 0.65));
	wet_rough = mix(wet_rough, 0.055, water_pool);
	wet_rough = mix(wet_rough, 0.56, slush * 0.80);

	v_wet = wetness * up * (0.68 + 0.32 * puddle) * (1.0 - is_grass * 0.78) * (1.0 - slush * 0.68);

	// Settled snow (night plan 4, W1; round 3 of 3 Dec): white on pavements and lawns alike, thin grey-brown wet slush on
	// roads (salt and traffic); melts in rain (snow.x falls). Every mask here is world-space or continuous across road
	// strips and junctions, so a junction is not a lighter patch. Tracks come only from the track map: where cars and
	// people actually went, filling in as new snow falls. Tyres push the snow aside down to dark wet asphalt.
	float snow_amt = 0.0;
	if (snow.x > 0.001) {
		float sn = wg_noise(wp * 0.7) * 0.6 + fine * 0.4;
		float lie = mix(1.0, 0.62, is_road) * up;
		snow_amt = smoothstep(0.15, 0.55, snow.x * 1.25 + (sn - 0.5) * 0.6) * lie;
		// Traffic and salt leave the road slush patchy
		snow_amt *= mix(1.0, 0.70 + 0.30 * smoothstep(0.30, 0.70, macro * 0.6 + sn * 0.4), is_road);
		// The scan: two taps at different sizes and angles, mixed by the large noise, so no repeat shows. It comes in with
		// the cover: a dusting carries only a trace of its crust.
		float scan = smoothstep(0.15, 0.85, snow.x);
		float sblend = smoothstep(0.35, 0.65, macro);
		vec2 suv_a = wp / SNOW_TILE_A;
		vec2 suv_b = rot2(wp / SNOW_TILE_B, 1.13) + vec2(0.37, 0.71);
		vec4 crust = mix(textureGrad(snow_crust, suv_a, wp_dx / SNOW_TILE_A, wp_dy / SNOW_TILE_A),
		                 textureGrad(snow_crust, suv_b, rot2(wp_dx / SNOW_TILE_B, 1.13), rot2(wp_dy / SNOW_TILE_B, 1.13)), sblend);
		vec4 sgrass = vec4(0.5, 0.5, 1.0, 1.0);
		if (is_grass > 0.01) {
			sgrass = mix(textureGrad(snow_grass, suv_a, wp_dx / SNOW_TILE_A, wp_dy / SNOW_TILE_A),
			             textureGrad(snow_grass, suv_b, rot2(wp_dx / SNOW_TILE_B, 1.13), rot2(wp_dy / SNOW_TILE_B, 1.13)), sblend);
			// Thin snow over a lawn: the grass shows between the clumps, less of it as the cover grows
			float clumps = smoothstep(0.25, 0.75, sgrass.a + (snow.x - 0.75));
			snow_amt *= mix(1.0, mix(1.0, clumps, scan), is_grass);
		}
		snow_amt = max(snow_amt, gutter * smoothstep(0.1, 0.4, snow.x) * 0.9); // banked against the kerbs
		vec2 trk = track_rect.w > 0.5 ? track_depth(wp) * up : vec2(0.0);
		snow_amt *= 1.0 - 0.90 * trk.x - 0.30 * trk.y;
		col *= 1.0 - 0.38 * trk.x; // wet asphalt or slab in the tyre track
		// Pavements and grass: the same light, slightly trodden snow (the grass no longer glows next to the paving);
		// feet press grey dents into it
		vec3 sc = wg_snow_col(snow.y, 0.18 + 0.6 * trk.y, sn) * (1.0 - 0.16 * trk.y);
		// Roads: grey-brown wet slush, a little lighter while it is fresh
		vec3 road_slush = mix(vec3(0.27, 0.255, 0.235), vec3(0.40, 0.395, 0.385), snow.y * 0.6) * (0.85 + 0.30 * sn);
		sc = mix(sc, road_slush, is_road);
		// The scan's grain and hollows, toned: brightness only, the palette stays ours
		sc *= mix(1.0, (0.86 + 0.28 * crust.a) * mix(1.0, 0.78 + 0.22 * sgrass.b, is_grass), scan);
		col = mix(col, sc * (1.0 - 0.45 * contact.r), snow_amt);
		vec2 sxy = mix(crust.rg, sgrass.rg, is_grass) * 2.0 - 1.0;
		vec3 snor = vec3(sxy, sqrt(max(0.0, 1.0 - dot(sxy, sxy)))) * 0.5 + 0.5;
		ground_nor = mix(ground_nor, snor, snow_amt * scan);
		float srough = mix(0.86, 0.70 + 0.25 * crust.b, scan);
		wet_rough = mix(wet_rough, mix(srough, mix(0.62, 0.38, wetness) * (0.85 + 0.2 * crust.b), is_road), snow_amt);
		wet_rough = mix(wet_rough, 0.22, trk.x * 0.8); // a wet film in the tyre track
		water_pool *= 1.0 - snow_amt;
		v_wet *= 1.0 - snow_amt * mix(0.92, 0.45, is_road);
		v_wet = max(v_wet, 0.75 * trk.x * up); // and it shines like wet road
	}

	ALBEDO = col;
	NORMAL_MAP = ground_nor;
	NORMAL_MAP_DEPTH = 0.55 * mix(mix(0.52, mix(0.85, 0.50, wetness * is_paving), max(is_paving, is_grass)), 0.05, water_pool) * (1.0 - 0.35 * snow_amt);
	vec2 rip = wg_ripples(wp, world_time, rain_amount * (0.55 + 0.45 * is_road)) * water_pool * 0.17;
	// Uneven slabs and grain tilt the wet film a little, which breaks long reflections into shards
	vec2 slab_tilt = is_paving > 0.5 ? (wg_hash22(floor(wp / 0.6) + 3.0) - 0.5) * 0.075 : vec2(0.0);
	vec2 grain = vec2(wg_noise(wp * 5.3) - 0.5, wg_noise(wp * 5.3 + 31.0) - 0.5) * 0.06;
	rip += (slab_tilt + grain) * wetness * (1.0 - 0.85 * water_pool) * (1.0 - snow_amt);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(rip.x, 0.0, rip.y, 0.0)).xyz);
	AO = 1.0 - 0.55 * contact.r;
	AO_LIGHT_AFFECT = 0.35;
	ROUGHNESS = clamp(wet_rough, 0.07, 0.96);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.38, mix(0.82, 0.95, is_paving), wetness * (1.0 - is_grass * 0.65)), 0.42, snow_amt * (1.0 - is_road * 0.5));
}

void light() {
	float ndl = max(dot(NORMAL, LIGHT), 0.0);
	// A wet film sends light away as streaks instead of scattering it
	DIFFUSE_LIGHT += ndl * ATTENUATION * LIGHT_COLOR / PI * (1.0 - 0.34 * v_wet * (LIGHT_IS_DIRECTIONAL ? 0.0 : 1.0));
	float ax = mix(0.75, 0.60, v_wet);
	float ay = mix(0.60, 0.060, v_wet);
	float s = wg_streak(NORMAL, VIEW, LIGHT, ax, ay) * mix(0.12, 8.5 + 4.0 * (1.0 - v_mask.r), v_wet);
	SPECULAR_LIGHT += s * ATTENUATION * LIGHT_COLOR / PI * SPECULAR_AMOUNT * (LIGHT_IS_DIRECTIONAL ? 0.12 : 1.0);
}
