shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, ambient_light_disabled;

// Ground impact: a flat ring that widens and fades, or a small upright crown.
uniform vec3 tint : source_color = vec3(0.75, 0.80, 0.86);
uniform float opacity = 0.45;
uniform float ambient = 0.25;
uniform float crown = 0.0;
global uniform vec3 rain_exclusion_center;
global uniform vec3 rain_exclusion_half;
varying float v_life;
varying float v_vis;

void vertex() {
	v_life = clamp(INSTANCE_CUSTOM.y, 0.0, 1.0);
	vec3 origin = MODEL_MATRIX[3].xyz;
	vec3 q = abs(origin - rain_exclusion_center) - rain_exclusion_half;
	v_vis = 1.0 - step(max(q.x, max(q.y, q.z)), 0.0);
	vec3 wp;
	if (crown > 0.5) {
		vec3 right = normalize(vec3(INV_VIEW_MATRIX[0].x, 0.0, INV_VIEW_MATRIX[0].z));
		float h = sin(v_life * 3.14159);
		wp = origin + right * VERTEX.x * 0.10 + vec3(0.0, 1.0, 0.0) * (VERTEX.y + 0.5) * 0.16 * h;
	} else {
		wp = origin + vec3(VERTEX.x, 0.0, VERTEX.y) * mix(0.07, 0.38, v_life) + vec3(0.0, 0.015, 0.0);
	}
	VERTEX = (VIEW_MATRIX * vec4(wp, 1.0)).xyz;
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	POSITION = PROJECTION_MATRIX * vec4(VERTEX, 1.0);
}

void fragment() {
	float a;
	if (crown > 0.5) {
		vec2 d = vec2((UV.x - 0.5) * 2.0, UV.y - 0.5);
		a = (1.0 - smoothstep(0.15, 0.9, length(d * vec2(1.0, 1.4)))) * (1.0 - v_life) * 0.8;
	} else {
		float r = length(UV - 0.5) * 2.0;
		a = smoothstep(0.62, 0.82, r) * (1.0 - smoothstep(0.86, 1.0, r)) * (1.0 - v_life);
	}
	ALBEDO = tint;
	EMISSION = tint * ambient;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	ALPHA = a * opacity * v_vis;
}

void light() {
	DIFFUSE_LIGHT += ATTENUATION * LIGHT_COLOR / PI * (LIGHT_IS_DIRECTIONAL ? 0.2 : 0.9);
}
