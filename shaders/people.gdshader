shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;
#include "res://shaders/include/wet_ground.gdshaderinc"

// One material for every person. CharacterBuilder bakes the colours into COLOR.rgb (linear);
// COLOR.a = sheen. CUSTOM0 = the point in the rest pose, so cloth patterns stick to the body.

varying vec3 v_rest;

void vertex() {
	v_rest = CUSTOM0.xyz;
}

void fragment() {
	float sheen = COLOR.a;
	float folds = wg_noise(vec2(v_rest.x * 9.0 + v_rest.z * 7.0, v_rest.y * 16.0));
	float weave = wg_noise(v_rest.xy * 140.0 + v_rest.zz * 90.0);
	vec3 col = COLOR.rgb * mix(0.80, 1.10, folds) * mix(0.93, 1.05, weave);
	// Wet and dirty from the ground up, damp on the shoulders
	float hem = smoothstep(0.42, 0.02, v_rest.y + (folds - 0.5) * 0.2);
	col = mix(col, vec3(0.045, 0.040, 0.034), hem * 0.45);
	float up = smoothstep(1.30, 1.47, v_rest.y) * (1.0 - smoothstep(1.50, 1.54, v_rest.y));
	float wet = wetness * clamp(0.25 + 0.6 * up + 0.6 * hem, 0.0, 1.0);
	col *= mix(1.0, 0.68, wet * (1.0 - 0.5 * sheen));
	ALBEDO = col;
	ROUGHNESS = clamp(mix(0.94, 0.42, sheen) - 0.32 * wet, 0.12, 1.0);
	SPECULAR = mix(0.25, 0.5, sheen);
	NORMAL = normalize((FRONT_FACING ? NORMAL : -NORMAL) + (folds - 0.5) * 0.22 * vec3(1.0, 0.4, 0.0) * (1.0 - sheen));
}
