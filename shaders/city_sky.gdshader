shader_type sky;
// Overcast Nordic sky. Seen almost only through reflections and ambient light, so the clouds are
// broad and still: moving ones would re-render the radiance map every frame.
uniform vec3 top_color : source_color = vec3(0.05, 0.07, 0.10);
uniform vec3 horizon_color : source_color = vec3(0.10, 0.11, 0.13);
uniform vec3 ground_color : source_color = vec3(0.05, 0.05, 0.05);
uniform float energy = 1.0;
uniform float cloud_contrast = 0.55;
// City light on the underside of the clouds, strongest at the horizon. Set by CityAtmosphere.
uniform vec3 glow_color : source_color = vec3(1.0, 0.604, 0.180);
uniform float glow = 0.0;

float h21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x), mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}

void sky() {
	float h = EYEDIR.y;
	vec3 up = mix(horizon_color, top_color, smoothstep(0.0, 0.55, h));
	vec2 p = EYEDIR.xz / (max(h, 0.0) + 0.28);
	float c = noise(p * 1.1) * 0.5 + noise(p * 2.7 + 5.0) * 0.3 + noise(p * 6.1 + 11.0) * 0.2;
	up *= mix(1.0, smoothstep(0.22, 0.78, c) * 1.7 + 0.25, cloud_contrast * smoothstep(0.0, 0.15, h));
	up += glow_color * glow * (exp(-max(h, 0.0) * 5.0) * 0.55 + smoothstep(0.35, 0.75, c) * 0.16);
	COLOR = mix(ground_color + glow_color * glow * 0.10, up, smoothstep(-0.06, 0.02, h)) * energy;
}
