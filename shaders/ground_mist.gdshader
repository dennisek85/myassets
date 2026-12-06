shader_type fog;

// Low drifting street mist. Thick at the ground and gone a few metres up, so lamps glow in it
// without hiding the scene from the high camera. strength comes from CityAtmosphere.

uniform float strength = 0.12;
uniform vec3 tint : source_color = vec3(0.80, 0.81, 0.83);

float h31(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float n31(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(mix(h31(i), h31(i + vec3(1, 0, 0)), f.x), mix(h31(i + vec3(0, 1, 0)), h31(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(h31(i + vec3(0, 0, 1)), h31(i + vec3(1, 0, 1)), f.x), mix(h31(i + vec3(0, 1, 1)), h31(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void fog() {
	vec3 w = WORLD_POSITION;
	float n = n31(w * vec3(0.11, 0.22, 0.11) + vec3(TIME * 0.10, 0.0, TIME * 0.05)) * 0.65
		+ n31(w * vec3(0.31, 0.50, 0.31) - vec3(TIME * 0.14, 0.0, 0.0)) * 0.35;
	DENSITY = smoothstep(0.30, 0.78, n) * exp(-max(w.y, 0.0) * 0.42) * strength;
	ALBEDO = tint;
}
