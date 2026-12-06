shader_type spatial;
render_mode cull_back, shadows_disabled;
// The lenses of the city's traffic lights (road step 20, scripts/world/traffic_lights.gd). One MultiMesh for every head:
// INSTANCE_CUSTOM.r is the state shown (0 red, 1 amber, 2 green, 3 out of order: amber blinks). UV.y is the lens: 0 red
// (top), 1 amber, 2 green. Emission only, no Light3D: the light and shadow budgets stay as they are.

uniform float glow = 1.0; // CityAtmosphere.lamp_level: brighter at night
uniform float blink = 1.0; // 1 or 0, flipped twice a second by TrafficLights

varying flat float v_state;

void vertex() {
	v_state = INSTANCE_CUSTOM.r;
}

void fragment() {
	float lens = floor(UV.y + 0.5);
	bool on = abs(lens - v_state) < 0.5 || (v_state > 2.5 && abs(lens - 1.0) < 0.5 && blink > 0.5);
	vec3 col = lens < 0.5 ? vec3(1.0, 0.08, 0.05) : (lens < 1.5 ? vec3(1.0, 0.6, 0.04) : vec3(0.1, 1.0, 0.4));
	// a round lens in a square face: dark outside the circle
	vec2 c = vec2(UV.x, fract(UV.y + 0.5)) - vec2(0.5);
	float disc = 1.0 - smoothstep(0.40, 0.46, length(c));
	ALBEDO = mix(vec3(0.02), col * (on ? 0.9 : 0.08), disc);
	ROUGHNESS = 0.25;
	EMISSION = on ? col * disc * (2.5 + 7.0 * glow) : vec3(0.0);
}
