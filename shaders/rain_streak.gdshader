shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, ambient_light_disabled;

// Camera-facing streak with a minimum width in pixels, so drops never fall below what
// anti-aliasing can keep. Lit by nearby lamps, so rain glows orange under them.
uniform float length_m = 0.55;
uniform float width_m = 0.010;
uniform float min_px = 1.4;
uniform vec3 fall_dir = vec3(-0.08, -1.0, 0.05);
uniform vec3 tint : source_color = vec3(0.72, 0.78, 0.86);
uniform float opacity = 0.30;
uniform float ambient = 0.30;
global uniform vec3 rain_exclusion_center;
global uniform vec3 rain_exclusion_half;
varying float v_fade;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	vec3 axis = normalize(fall_dir);
	float rnd = fract(float(INSTANCE_ID) * 0.618);
	vec3 wp = origin - axis * (VERTEX.y * length_m * mix(0.6, 1.2, rnd));
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - wp);
	vec3 side = normalize(cross(axis, to_cam));
	vec4 vp = VIEW_MATRIX * vec4(wp, 1.0);
	float m_per_px = abs(2.0 * vp.z / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y));
	wp += side * VERTEX.x * max(width_m, min_px * m_per_px);
	VERTEX = (VIEW_MATRIX * vec4(wp, 1.0)).xyz;
	NORMAL = vec3(0.0, 0.0, 1.0);
	vec3 q = abs(origin - rain_exclusion_center) - rain_exclusion_half;
	float inside = step(max(q.x, max(q.y, q.z)), 0.0);
	// Thin the drops right in front of the lens so they never become white bars.
	float near_fade = smoothstep(6.0, 16.0, -vp.z);
	v_fade = (1.0 - inside) * near_fade * mix(0.5, 1.0, fract(float(INSTANCE_ID) * 0.377));
	POSITION = PROJECTION_MATRIX * vec4(VERTEX, 1.0);
}

void fragment() {
	float edge = 1.0 - smoothstep(0.30, 0.50, abs(UV.x - 0.5));
	float ends = smoothstep(0.0, 0.35, UV.y) * smoothstep(1.0, 0.75, UV.y);
	ALBEDO = tint;
	EMISSION = tint * ambient;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	ALPHA = opacity * edge * ends * v_fade;
}

void light() {
	DIFFUSE_LIGHT += ATTENUATION * LIGHT_COLOR / PI * (LIGHT_IS_DIRECTIONAL ? 0.15 : 0.85);
}
