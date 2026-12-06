// Shared wet-ground helpers: rain ripples and stretched lamp reflections.
// Lamps on wet ground smear into long streaks toward the viewer (the key-art look), so the
// specular lobe is anisotropic: wide along the view direction, narrow across it.

global uniform float wetness;
global uniform float rain_amount;
global uniform float world_time;
// Settled snow (TimeWeatherManager): x = cover 0..1, y = how fresh 0..1 (1 = just fallen, white; less = grey and trodden).
// (0, 0) when it has not snowed: every snow branch is skipped and the picture is as before.
global uniform vec2 snow;
// 256 x 256 lattice of wg_hash21() values for cells -128..127, so noise is one lookup.
global uniform sampler2D noise_lattice : filter_linear, repeat_enable;

float wg_hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

vec2 wg_hash22(vec2 p) {
	float n = wg_hash21(p);
	return vec2(n, wg_hash21(p + n + 17.17));
}

float wg_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	// Bilinear filtering does the four-way mix; the smoothed f is the blend position.
	return textureLod(noise_lattice, (i + f + 128.5) / 256.0, 0.0).r;
}

// Expanding drop rings. Returns a world XZ slope to add to a ground normal.
vec2 wg_ripple_layer(vec2 p, float t, float density) {
	vec2 cell = floor(p);
	vec2 f = fract(p) - 0.5;
	vec2 h = wg_hash22(cell);
	float clock = t * (0.9 + 0.5 * h.x) + h.y;
	float phase = fract(clock);
	float alive = step(wg_hash21(cell + floor(clock) * 1.7), density);
	vec2 d = f - (h - 0.5) * 0.45;
	float r = length(d);
	float ring = r - phase * 0.42;
	float w = sin(ring * 42.0) * smoothstep(0.10, 0.0, abs(ring)) * (1.0 - phase) * alive;
	return (r > 0.001 ? d / r : vec2(0.0)) * w;
}

vec2 wg_ripples(vec2 wp, float t, float density) {
	return wg_ripple_layer(wp * 2.4, t, density) + wg_ripple_layer(wp * 3.7 + 13.7, t * 1.13, density) * 0.7;
}

// Anisotropic wet specular for one light. ax = roughness along the view, ay = across it.
float wg_streak(vec3 n, vec3 v, vec3 l, float ax, float ay) {
	vec3 h = normalize(v + l);
	vec3 t = v - n * dot(n, v);
	float tl = length(t);
	t = tl > 0.001 ? t / tl : vec3(1.0, 0.0, 0.0);
	vec3 b = cross(n, t);
	float ht = dot(h, t) / ax;
	float hb = dot(h, b) / ay;
	float nh = max(dot(n, h), 0.0);
	float k = ht * ht + hb * hb + nh * nh;
	float d = 1.0 / (3.14159 * ax * ay * k * k);
	float lh = max(dot(l, h), 0.15);
	float f = 0.03 + 0.97 * pow(1.0 - lh, 5.0);
	return d * f * 0.25 / (lh * lh) * max(dot(n, l), 0.0);
}

// --- snow -------------------------------------------------------------------------------------
// Colour of lying snow: white when fresh and untouched, grey-brown where trodden or driven on (trodden 0..1).
vec3 wg_snow_col(float fresh, float trodden, float n) {
	vec3 white = vec3(0.78, 0.80, 0.83);
	vec3 grey = mix(vec3(0.34, 0.35, 0.36), vec3(0.21, 0.20, 0.19), trodden);
	return mix(grey, white, fresh * (1.0 - trodden * 0.85)) * (0.88 + 0.24 * n);
}

