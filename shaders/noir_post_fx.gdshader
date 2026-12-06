shader_type canvas_item;
render_mode unshaded, blend_mul;

// Lens overlay: soft vignette and very light film grain. Multiplies the picture instead of reading
// it back, because a screen read copies the whole frame. The split-tone lives in CityAtmosphere's
// colour correction.

global uniform float world_time;
uniform float vignette_strength : hint_range(0.0, 0.6) = 0.24;
uniform float grain_strength : hint_range(0.0, 0.2) = 0.05;

void fragment() {
	vec2 seed = UV * vec2(1600.0, 900.0) + fract(world_time * 7.23) * 193.0;
	float noise = fract(sin(dot(seed, vec2(12.9898, 78.233))) * 43758.5453);
	vec2 centered = (UV - 0.5) * vec2(1.12, 1.0);
	float vig = 1.0 - smoothstep(0.36, 0.84, length(centered)) * vignette_strength;
	COLOR = vec4(vec3(vig * (1.0 - grain_strength * noise)), 1.0);
}
