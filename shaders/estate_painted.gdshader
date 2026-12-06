shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;
#include "res://shaders/include/wet_ground.gdshaderinc"
#include "res://shaders/include/building_fade.gdshaderinc"

// Small painted and metal parts. Vertex colour carries the paint; grime, rust spots and rain film
// are added here so every part ages the same way.

uniform bool can_fade = true; // off for thin props such as lamps and trees

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize(mat3(MODEL_MATRIX) * NORMAL);
}

void fragment() {
	if (can_fade && bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	vec3 p = v_world_pos;
	float n1 = wg_noise(p.xz * 2.3 + p.y * 1.7);
	float n2 = wg_noise(p.zx * 7.1 - p.y * 5.3);
	float n3 = wg_noise(vec2(p.x + p.z, p.y * 0.6) * 11.0);
	float up = smoothstep(0.35, 0.9, v_world_nrm.y);
	vec3 col = COLOR.rgb * mix(0.72, 1.12, n1);
	col *= 1.0 - 0.35 * smoothstep(0.45, 0.8, n3) * (1.0 - up);
	float rust = smoothstep(0.66, 0.82, n2 * 0.6 + n1 * 0.4);
	rust *= step(0.5, COLOR.a); // alpha 0 = cloth or plastic
	col = mix(col, vec3(0.13, 0.055, 0.022), rust * 0.65);
	float base = smoothstep(0.8, 0.05, p.y);
	col = mix(col, vec3(0.04, 0.038, 0.03), base * 0.6);
	float wet = wetness * (0.35 + 0.65 * up);
	col *= mix(1.0, 0.7, wet);
	ALBEDO = col;
	ROUGHNESS = mix(mix(0.46, 0.85, rust), 0.20, wet * 0.75);
	SPECULAR = 0.5;
}
