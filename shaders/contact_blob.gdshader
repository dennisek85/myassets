shader_type spatial;
render_mode blend_mix, unshaded, depth_draw_never, shadows_disabled, fog_disabled;

// Soft dark patch under a vehicle.
uniform float strength = 0.62;

void fragment() {
	vec2 q = abs(UV - 0.5) * 2.0;
	float edge = length(max(q - vec2(0.62, 0.78), 0.0) / vec2(0.38, 0.22));
	ALBEDO = vec3(0.0);
	ALPHA = (1.0 - smoothstep(0.0, 1.0, edge)) * strength;
}
