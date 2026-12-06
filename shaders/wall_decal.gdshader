shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, specular_schlick_ggx;
#include "res://shaders/include/building_fade.gdshaderinc"

// Graffiti, posters and stains on buildings. One mesh per building, one shared atlas.

uniform sampler2D tex_decals : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
global uniform float wetness;
varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	vec4 t = texture(tex_decals, UV);
	ALBEDO = t.rgb * mix(0.82, 0.60, wetness);
	ALPHA = t.a * COLOR.a;
	ROUGHNESS = mix(0.85, 0.42, wetness);
	SPECULAR = 0.35;
}
