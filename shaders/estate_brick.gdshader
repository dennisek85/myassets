shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
#include "res://shaders/include/wet_ground.gdshaderinc"
#include "res://shaders/include/building_fade.gdshaderinc"

// Estate brick, projected from object space: damp, sooty and uneven.

uniform sampler2D tex_brick : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_brick_nor : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_brick_rough : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint : source_color = vec3(0.86, 0.72, 0.60);
uniform float tile_m = 1.7;

varying vec3 v_world_pos;
varying vec3 v_local_pos;
varying vec3 v_local_nrm;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_local_pos = VERTEX;
	v_local_nrm = NORMAL;
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	vec3 n = normalize(v_local_nrm);
	bool side_x = abs(n.x) > abs(n.z);
	float h = side_x ? v_local_pos.z : v_local_pos.x;
	float y = v_world_pos.y;
	vec2 uv = (abs(n.y) > 0.6 ? v_local_pos.xz : vec2(h, -y)) / tile_m;
	vec3 a = texture(tex_brick, uv).rgb;
	float r = texture(tex_brick_rough, uv).r;
	vec3 tn = texture(tex_brick_nor, uv).rgb * 2.0 - 1.0;
	float big = wg_noise(vec2(h * 0.45, y * 0.6)) * 0.65 + wg_noise(vec2(h * 1.9, y * 1.4)) * 0.35;
	float run = wg_noise(vec2(h * 3.1, y * 0.35)) * wg_noise(vec2(h * 8.0, y * 0.7 + 3.0));
	vec3 col = a * tint * mix(0.62, 1.25, big);
	col *= 1.0 - 0.45 * smoothstep(0.22, 0.5, run);
	float base = smoothstep(1.1, 0.1, y + (wg_noise(vec2(h * 1.6, y)) - 0.5) * 0.7);
	col = mix(col, vec3(0.045, 0.045, 0.034), base * 0.65);
	float soffit = smoothstep(2.3, 2.95, y) * (1.0 - smoothstep(3.0, 3.3, y));
	col *= 1.0 - 0.45 * soffit;
	float wet = wetness * clamp(0.25 + 0.55 * base + 0.35 * smoothstep(0.2, 0.5, run) - 0.3 * soffit, 0.0, 1.0);
	col *= mix(1.0, 0.6, wet);

	vec3 t_axis = side_x ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);
	vec3 nl = normalize(t_axis * tn.x * 1.2 + vec3(0.0, 1.0, 0.0) * tn.y * 1.2 + n);
	NORMAL = normalize((VIEW_MATRIX * vec4(mat3(MODEL_MATRIX) * nl, 0.0)).xyz);
	ALBEDO = col;
	ROUGHNESS = clamp(mix(r, 0.38, wet * 0.8), 0.1, 0.95);
	SPECULAR = 0.4;
}
