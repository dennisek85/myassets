shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;
#include "res://shaders/include/wet_ground.gdshaderinc"

// Sidewalks and kerbs: the textures of the model plus wetness, ripples and lamp streaks.
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform sampler2D tex_albedo : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float normal_scale = 0.6;
uniform vec3 uv1_scale = vec3(1.0);
uniform float brightness = 1.0;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;
varying float v_wet;

void vertex() {
	UV = UV * uv1_scale.xy;
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float up = smoothstep(0.6, 0.95, v_world_nrm.y);
	vec3 col = texture(tex_albedo, UV).rgb * albedo_color.rgb * brightness;
	float film = wg_noise(wp * 0.55) * 0.6 + wg_noise(wp * 1.9) * 0.4;
	float pool = smoothstep(0.60 - wetness * 0.10, 0.74, film) * up * smoothstep(0.35, 0.9, wetness);
	v_wet = wetness * up * (0.55 + 0.45 * pool);
	ALBEDO = col * mix(1.0, 0.62, wetness * (0.6 + 0.4 * pool));
	NORMAL_MAP = texture(tex_normal, UV).rgb;
	NORMAL_MAP_DEPTH = normal_scale * mix(1.0, 0.35, pool);
	vec2 rip = wg_ripples(wp, TIME, rain_amount * 0.6) * pool * 0.35;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(rip.x, 0.0, rip.y, 0.0)).xyz);
	ROUGHNESS = mix(0.85, mix(0.38, 0.10, pool), wetness * up);
	SPECULAR = mix(0.35, 0.6, wetness);
}

void light() {
	float ndl = max(dot(NORMAL, LIGHT), 0.0);
	DIFFUSE_LIGHT += ndl * ATTENUATION * LIGHT_COLOR / PI;
	float ax = mix(0.75, 0.46, v_wet);
	float ay = mix(0.60, 0.10, v_wet);
	float s = wg_streak(NORMAL, VIEW, LIGHT, ax, ay) * mix(0.15, 5.0, v_wet);
	SPECULAR_LIGHT += s * ATTENUATION * LIGHT_COLOR / PI * SPECULAR_AMOUNT * (LIGHT_IS_DIRECTIONAL ? 0.15 : 1.0);
}
