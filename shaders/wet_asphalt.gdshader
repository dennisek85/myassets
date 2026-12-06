shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;
#include "res://shaders/include/wet_ground.gdshaderinc"

uniform sampler2D tex_diff : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_nor : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rough : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;

uniform vec3 asphalt_tint : source_color = vec3(0.66, 0.67, 0.69);
uniform vec3 lane_paint : source_color = vec3(0.58, 0.58, 0.57);
uniform vec3 slush_col : source_color = vec3(0.36, 0.36, 0.36);
uniform vec3 crosswalk_white : source_color = vec3(0.56, 0.59, 0.64);

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float amp = 0.5;
	for (int i = 0; i < 4; i++) {
		v += amp * value_noise(p);
		p *= 2.03;
		amp *= 0.5;
	}
	return v;
}

vec2 rotate_uv(vec2 uv, float rad) {
	float c = cos(rad);
	float s = sin(rad);
	return mat2(vec2(c, s), vec2(-s, c)) * uv;
}

// Continuous exact 2D SDF to the 4 rounded sidewalk blocks at (+-23, +-23), half-size 17.4, corner radius 1.25
float dist_to_nearest_curb(vec2 wp) {
	vec2 q = abs(abs(wp) - vec2(23.0, 23.0)) - (vec2(17.4, 17.4) - vec2(1.25));
	return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 1.25;
}

varying vec3 v_world_pos;
varying float v_wet;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;

	// 100% branchless dual-scale rotated stochastic UV blend
	vec2 uv_a = wp / 3.9;
	vec2 uv_b = rotate_uv(wp / 6.3, 0.64) + vec2(11.3, 5.9);
	float blend_m = smoothstep(0.34, 0.66, fbm(wp * 0.15));

	vec3 base_albedo = mix(texture(tex_diff, uv_a).rgb, texture(tex_diff, uv_b).rgb, blend_m) * asphalt_tint;
	float scanned_rough = mix(texture(tex_rough, uv_a).r, texture(tex_rough, uv_b).r, blend_m);
	vec3 scanned_nor = normalize(mix(texture(tex_nor, uv_a).rgb * 2.0 - 1.0, texture(tex_nor, uv_b).rgb * 2.0 - 1.0, blend_m)) * 0.5 + 0.5;

	float ax = abs(wp.x);
	float az = abs(wp.y);

	// Smooth rounded-curb distance gutter wetness & AO
	float d_curb = dist_to_nearest_curb(wp);
	float gutter_mask = 1.0 - smoothstep(0.0, 1.55, max(0.0, d_curb));

	float macro = fbm(wp * 0.16 + vec2(3.1, -2.4));
	float detail_n = value_noise(wp * 0.62);
	float wear_n = fbm(wp * 0.42 + vec2(-5.4, 8.7));
	float puddle_field = macro * 0.80 + detail_n * 0.20 + gutter_mask * 0.16;
	float puddle_mask = smoothstep(0.53 - wetness * 0.22, 0.70 - wetness * 0.15, puddle_field);

	vec3 col = base_albedo;
	float patch_zone = smoothstep(0.60, 0.68, fbm(wp * 0.09 + vec2(9.2, 4.1)));
	col *= mix(1.0, 0.74, patch_zone);
	col *= mix(1.0, 0.54, gutter_mask * 0.78);

	// Branchless tire-rut wear along active 2-lane tracks (+-2.15m)
	float ns_corridor = smoothstep(5.6, 4.8, ax) * smoothstep(3.5, 7.5, az);
	float ew_corridor = smoothstep(5.6, 4.8, az) * smoothstep(3.5, 7.5, ax);
	float ns_rut = ns_corridor * exp(-pow((abs(ax - 2.15) - 0.74) * 3.0, 2.0));
	float ew_rut = ew_corridor * exp(-pow((abs(az - 2.15) - 0.74) * 3.0, 2.0));
	float rut_wear = clamp(max(ns_rut, ew_rut), 0.0, 1.0);
	col *= mix(1.0, 0.80, rut_wear * 0.60);

	// Branchless weathered NYC street paint (double yellow + worn crosswalk bars)
	float paint_chip = smoothstep(0.36, 0.78, scanned_rough * 0.55 + wear_n * 0.55) * (1.0 - rut_wear * 0.52);

	float ns_line = (1.0 - smoothstep(0.045, 0.075, abs(ax))) * smoothstep(8.5, 9.3, az) * smoothstep(5.2, 4.5, ax);
	float ew_line = (1.0 - smoothstep(0.045, 0.075, abs(az))) * smoothstep(8.5, 9.3, ax) * smoothstep(5.2, 4.5, az);
	float yellow_w = max(ns_line, ew_line) * 0.68 * paint_chip;
	// Swedish centre line: single white dashes.
	float dash = step(0.42, fract(max(ax, az) * 0.22));
	yellow_w *= dash;
	col = mix(col, lane_paint, yellow_w);

	float ns_cw_env = smoothstep(5.85, 6.05, az) * (1.0 - smoothstep(7.70, 7.90, az)) * (1.0 - smoothstep(4.35, 4.65, ax));
	float fx = fract((wp.x + 4.5) * 0.92);
	float ns_stripe = smoothstep(0.38, 0.44, fx) * (1.0 - smoothstep(0.86, 0.92, fx)) * ns_cw_env;

	float ew_cw_env = smoothstep(5.85, 6.05, ax) * (1.0 - smoothstep(7.70, 7.90, ax)) * (1.0 - smoothstep(4.35, 4.65, az));
	float fy = fract((wp.y + 4.5) * 0.92);
	float ew_stripe = smoothstep(0.38, 0.44, fy) * (1.0 - smoothstep(0.86, 0.92, fy)) * ew_cw_env;

	float white_w = max(ns_stripe, ew_stripe) * 0.56 * paint_chip;
	col = mix(col, crosswalk_white, white_w);
	float paint_mask = max(yellow_w, white_w);

	// Branchless faded twin-tire rubber drift marks curving through intersection
	vec2 rel = wp - vec2(-6.4, 6.4);
	float rad = length(rel);
	float ang = atan(rel.y, rel.x);
	float arc_fade = smoothstep(-1.42, -1.02, ang) * (1.0 - smoothstep(-0.50, -0.12, ang));
	float twin_skid = max(smoothstep(0.16, 0.03, abs(rad - 6.85)), smoothstep(0.16, 0.03, abs(rad - 8.25))) * arc_fade * (0.50 + 0.50 * detail_n);
	col = mix(col, vec3(0.016, 0.016, 0.020), twin_skid * 0.65);

	float water_pool = clamp(puddle_mask * wetness, 0.0, 1.0);
	v_wet = wetness * (0.72 + 0.28 * puddle_mask);
	col *= mix(1.0, 0.58, wetness * (0.45 + 0.55 * puddle_mask));

	// Thin wet slush: along kerbs and between tyre tracks, worn away where wheels roll.
	float slush_n = wg_noise(wp * 1.3) * 0.55 + wg_noise(wp * 4.7) * 0.30 + wg_noise(wp * 13.0) * 0.15;
	float slush_zone = clamp(gutter_mask * 0.95 + max(ns_corridor * exp(-pow(ax * 2.2, 2.0)), ew_corridor * exp(-pow(az * 2.2, 2.0))) * 0.5, 0.0, 1.0);
	float slush = smoothstep(0.62 - slush_zone * 0.42, 0.80 - slush_zone * 0.34, slush_n) * slush_zone * (1.0 - rut_wear * 0.9);
	col = mix(col, slush_col * (0.6 + 0.6 * slush_n), slush * 0.75);

	ALBEDO = col;
	NORMAL_MAP = scanned_nor;
	NORMAL_MAP_DEPTH = mix(mix(0.50, 0.32, wetness), 0.06, water_pool);
	float damp_rough = mix(scanned_rough, scanned_rough * 0.44, wetness);
	damp_rough = mix(damp_rough, damp_rough * 0.78, rut_wear);
	damp_rough = mix(damp_rough, 0.36, paint_mask * 0.5);
	vec2 rip = wg_ripples(wp, TIME, rain_amount) * water_pool * 0.35;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(rip.x, 0.0, rip.y, 0.0)).xyz);
	ROUGHNESS = clamp(mix(damp_rough, 0.10, water_pool), 0.06, 0.95);
	ROUGHNESS = mix(ROUGHNESS, 0.55, slush * 0.8);
	v_wet *= 1.0 - slush * 0.7;
	METALLIC = 0.0;
	SPECULAR = mix(0.45, 0.85, wetness);
}

void light() {
	float ndl = max(dot(NORMAL, LIGHT), 0.0);
	DIFFUSE_LIGHT += ndl * ATTENUATION * LIGHT_COLOR / PI;
	float ax = mix(0.75, 0.50, v_wet);
	float ay = mix(0.60, 0.085, v_wet);
	float s = wg_streak(NORMAL, VIEW, LIGHT, ax, ay) * mix(0.15, 7.0, v_wet);
	SPECULAR_LIGHT += s * ATTENUATION * LIGHT_COLOR / PI * SPECULAR_AMOUNT * (LIGHT_IS_DIRECTIONAL ? 0.12 : 1.0);
}
