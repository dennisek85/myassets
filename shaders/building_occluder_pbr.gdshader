shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;
#include "res://shaders/include/building_fade.gdshaderinc"

// 100% branchless PBR uniforms via Godot 4 default fallback textures (hint_default_white / hint_normal)
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform sampler2D tex_albedo : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;

uniform float roughness_val : hint_range(0.0, 1.0) = 0.75;
uniform sampler2D tex_roughness : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 roughness_channel = vec4(0.0, 1.0, 0.0, 0.0);

uniform float metallic_val : hint_range(0.0, 1.0) = 0.0;
uniform sampler2D tex_metallic : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 metallic_channel = vec4(0.0, 0.0, 1.0, 0.0);

uniform sampler2D tex_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float normal_scale = 0.0;

uniform vec4 emission_color : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float emission_energy = 0.0;
uniform sampler2D tex_emission : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;

uniform vec3 uv1_scale = vec3(1.0);
uniform vec3 uv1_offset = vec3(0.0);
uniform float street_grime_strength : hint_range(0.0, 1.0) = 0.35;

global uniform float wetness;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

void vertex() {
	UV = UV * uv1_scale.xy + uv1_offset.xy;
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}

	// Pure branchless PBR evaluation (with alpha-scissor support for scalloped fabric awnings!)
	vec4 alb_sample = texture(tex_albedo, UV);
	if (alb_sample.a < 0.42) {
		discard;
	}
	vec3 col = albedo_color.rgb * alb_sample.rgb;
	float grime = smoothstep(2.2, 0.16, v_world_pos.y);
	ALBEDO = col * mix(1.0, 0.56, grime * street_grime_strength);

	float r_sample = dot(texture(tex_roughness, UV), roughness_channel);
	float wet_here = wetness * max(smoothstep(0.6, 0.95, v_world_nrm.y), grime * 0.55);
	ALBEDO *= mix(1.0, 0.72, wet_here);
	ROUGHNESS = clamp(mix(roughness_val * r_sample, 0.22, wet_here * 0.8), 0.08, 0.98);

	float m_sample = dot(texture(tex_metallic, UV), metallic_channel);
	METALLIC = clamp(metallic_val * m_sample, 0.0, 1.0);

	NORMAL_MAP = texture(tex_normal, UV).rgb;
	NORMAL_MAP_DEPTH = normal_scale;

	EMISSION = emission_color.rgb * texture(tex_emission, UV).rgb * emission_energy;
}
