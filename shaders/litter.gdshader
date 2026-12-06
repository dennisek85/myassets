shader_type spatial;
render_mode cull_disabled, depth_draw_opaque, specular_schlick_ggx;

// Flat rubbish and leaves (LitterScatter). INSTANCE_CUSTOM.x = atlas cell / 8, y = tone.

uniform sampler2D tex_litter : source_color, filter_linear_mipmap, repeat_disable;
global uniform float wetness;
varying flat vec2 v_cell;
varying flat float v_tone;

void vertex() {
	float cell = floor(INSTANCE_CUSTOM.x * 8.0 + 0.5);
	v_cell = vec2(mod(cell, 4.0), floor(cell / 4.0));
	v_tone = INSTANCE_CUSTOM.y;
}

void fragment() {
	vec4 t = texture(tex_litter, (v_cell + clamp(UV, 0.02, 0.98)) / vec2(4.0, 2.0));
	ALBEDO = t.rgb * mix(0.55, 0.95, v_tone) * mix(1.0, 0.62, wetness);
	ROUGHNESS = mix(0.85, 0.32, wetness);
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = 0.45;
}
