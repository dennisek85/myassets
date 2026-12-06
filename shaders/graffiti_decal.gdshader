shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D tex_graffiti : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec2 uv_offset = vec2(0.0, 0.0);
uniform vec2 uv_scale = vec2(0.25, 0.50);
uniform float emission_boost : hint_range(0.0, 1.5) = 0.08;

instance uniform float instance_fade : hint_range(0.0, 1.0) = 0.0;
global uniform vec3 occlusion_cam_pos;

varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	// Dissolves with the wall when it is cut away (indoors, camera inside); the see-through ring is gone (3 Dec, round 8)
	float is_main_cam = 1.0 - step(0.45, distance(INV_VIEW_MATRIX[3].xyz, occlusion_cam_pos));
	float dissolve = instance_fade * is_main_cam;
	float ign = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
	if (dissolve > ign + 0.005) {
		discard;
	}

	vec4 g = texture(tex_graffiti, UV * uv_scale + uv_offset);
	if (g.a < 0.03) {
		discard;
	}
	ALBEDO = g.rgb;
	ALPHA = g.a;
	ROUGHNESS = 0.58;
	METALLIC = 0.05;
	EMISSION = g.rgb * emission_boost;
}
