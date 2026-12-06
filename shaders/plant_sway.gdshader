shader_type spatial;
render_mode cull_disabled;

// Leaves of the walk-in rooms' plants (W7): vertex colour times a per-plant tint, lit from behind a little, and a slow
// sway that grows with height (the stem's foot stays put). Hung bundles use sway 0. Looks only: nothing is sent.
instance uniform vec4 tint : source_color = vec4(0.32, 0.5, 0.2, 1.0);
instance uniform float sway = 1.0;
uniform float amount = 0.035;
uniform float speed = 1.3;

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float h = clamp(VERTEX.y, 0.0, 1.0);
	float t = TIME * speed + w.x * 1.7 + w.z * 1.3;
	VERTEX.x += sin(t) * amount * h * h * sway;
	VERTEX.z += sin(t * 0.83 + 1.1) * amount * 0.7 * h * h * sway;
}

void fragment() {
	ALBEDO = COLOR.rgb * tint.rgb;
	ROUGHNESS = 0.8;
	BACKLIGHT = vec3(0.18, 0.3, 0.1) * tint.rgb * 2.0;
}
