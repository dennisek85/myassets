shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform sampler2D tex_diff : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_nor : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rough : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;

uniform vec3 tint_color : source_color = vec3(0.82, 0.70, 0.66);
uniform float wetness : hint_range(0.0, 1.0) = 0.85;
uniform float tile_meters = 2.6;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 uv = (abs(v_world_nrm.x) > 0.5) ? v_world_pos.zy : v_world_pos.xy;
	uv /= tile_meters;

	vec3 diff = texture(tex_diff, uv).rgb * tint_color;
	float rough = texture(tex_rough, uv).r;
	vec3 nor = texture(tex_nor, uv).rgb;

	// Soot & splashback AO near sidewalk + subtle cornice darkening at roofline
	float street_grime = smoothstep(2.4, 0.0, v_world_pos.y);
	diff *= mix(1.0, 0.55, street_grime * 0.65);
	diff *= mix(1.0, 0.76, wetness * 0.45);

	ALBEDO = diff;
	NORMAL_MAP = nor;
	NORMAL_MAP_DEPTH = 0.75;
	ROUGHNESS = clamp(mix(rough, rough * 0.48, wetness * (0.35 + 0.65 * street_grime)), 0.14, 0.95);
	METALLIC = 0.02;
}
