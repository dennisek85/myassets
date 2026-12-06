shader_type spatial;
render_mode blend_mix, depth_prepass_alpha, cull_back;

uniform vec4 albedo_color : source_color = vec4(0.32, 0.34, 0.38, 1.0);
uniform float ghost_alpha : hint_range(0.1, 1.0) = 1.0;
uniform float roughness_val : hint_range(0.0, 1.0) = 0.55;
uniform float metallic_val : hint_range(0.0, 1.0) = 0.35;

void fragment() {
	ALBEDO = albedo_color.rgb;
	ALPHA = ghost_alpha;
	ROUGHNESS = roughness_val;
	METALLIC = metallic_val;
}
