shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, specular_schlick_ggx;
#include "res://shaders/include/wet_ground.gdshaderinc"
#include "res://shaders/include/building_fade.gdshaderinc"

// Shop glass: mostly clear, a little dirt low down, rain streaks, and sky reflections.

varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	float h = v_world_pos.x + v_world_pos.z;
	float dirt = smoothstep(1.0, 0.25, v_world_pos.y) * (0.4 + 0.6 * wg_noise(vec2(h * 3.0, v_world_pos.y * 2.0)));
	float streak = smoothstep(0.55, 0.85, wg_noise(vec2(h * 14.0, v_world_pos.y * 0.9 - world_time * 0.02)));
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	ALBEDO = vec3(0.10, 0.10, 0.09) * dirt;
	ALPHA = clamp(0.08 + 0.45 * fres + 0.30 * dirt + 0.08 * streak, 0.0, 0.85);
	ROUGHNESS = 0.06 + 0.2 * dirt;
	SPECULAR = 0.8;
}
