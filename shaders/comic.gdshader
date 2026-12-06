shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;
#include "res://shaders/include/wet_ground.gdshaderinc"
#include "res://shaders/include/car_dent.gdshaderinc"

// Comic look: light in two steps with short blends, broad highlights and a bright edge.
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D rough_tex : hint_default_white, filter_linear_mipmap, repeat_disable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_disable;
uniform float lift = 1.25;
uniform float normal_depth = 0.6;
uniform float rim_strength = 0.3;
uniform float gloss = 0.0; // 0 cloth, 1 car paint
// People: the painting's own detail, strengthened so it survives at 80 pixels tall.
uniform float tex_bias = 0.0; // below 0 = sharper
uniform float detail = 0.0;
uniform float gamma = 1.0; // below 1 = lighter darks
uniform float far_bump = 0.4; // part of the bump map left at game distance
uniform vec3 sky_rim : source_color = vec3(0.42, 0.55, 0.75);
global uniform float night_amount;
// Road step 24, cars only (ComicLook sets them; people leave them at 0): scratches (r) and dirt (g) grow with car_wear.y;
// a respray recolours the light, grey parts of the body (brighter than paint_from, around paint_body) to paint.rgb.
uniform sampler2D wear_tex : hint_default_black, filter_linear_mipmap, repeat_enable;
uniform float paint_from = 0.15;
uniform float paint_body = 0.0; // 0: never resprayed
instance uniform vec4 paint : instance_index(5) = vec4(0.0); // rgb, a = 1 resprayed

varying float v_up;
varying float v_far; // 0 close up, 1 at game distance: everything thinner than a pixel there is toned down

void vertex() {
	VERTEX = car_dent(VERTEX, length(MODEL_MATRIX[0].xyz));
	v_up = (MODEL_MATRIX * vec4(NORMAL, 0.0)).y;
	v_far = smoothstep(14.0, 32.0, length((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz));
}

void fragment() {
	vec3 col = texture(albedo_tex, UV, tex_bias).rgb;
	if (detail > 0.0) {
		// Local contrast: the picture against its own blurred (smaller) version, in brightness only
		float here = sqrt(dot(col, vec3(0.3, 0.59, 0.11)) + 0.0004);
		float around = sqrt(dot(texture(albedo_tex, UV, tex_bias + 2.2).rgb, vec3(0.3, 0.59, 0.11)) + 0.0004);
		col *= clamp(1.0 + detail * (here - around) / max(around, 0.08), 0.45, 1.8);
		col = pow(col, vec3(gamma));
	}
	if (paint.a > 0.0 && paint_body > 0.0) {
		float lum = dot(col, vec3(0.3, 0.59, 0.11));
		float sat = (max(col.r, max(col.g, col.b)) - min(col.r, min(col.g, col.b))) / max(max(col.r, max(col.g, col.b)), 0.001);
		float m = smoothstep(paint_from, paint_from * 1.5, lum) * (1.0 - smoothstep(0.25, 0.45, sat));
		col = mix(col, paint.rgb * clamp(lum / paint_body, 0.0, 1.6), m * paint.a);
	}
	if (car_wear.y > 0.0) {
		vec2 w = texture(wear_tex, UV * 3.0).rg;
		col = mix(col, vec3(0.42, 0.41, 0.39), smoothstep(1.0 - car_wear.y, 1.0, w.r) * 0.85); // bare metal and primer
		col *= 1.0 - w.g * car_wear.y * 0.35; // grime
	}
	col *= lift;
	float wet = wetness * (0.2 + 0.5 * smoothstep(0.25, 0.9, v_up)) * (1.0 - gloss);
	ALBEDO = col * mix(1.0, 0.84, wet);
	ROUGHNESS = clamp(mix(texture(rough_tex, UV).g, 0.30, gloss) - 0.2 * wet, 0.28, 1.0);
	SPECULAR = mix(0.3, 0.5, gloss);
	NORMAL_MAP = texture(normal_tex, UV).rgb;
	NORMAL_MAP_DEPTH = normal_depth * mix(1.0, far_bump, v_far);
	float edge = pow(1.0 - clamp(dot(normalize(NORMAL), VIEW), 0.0, 1.0), 3.0);
	EMISSION = sky_rim * edge * smoothstep(-0.4, 0.6, v_up) * rim_strength * 0.22 * mix(1.0, 0.25, v_far) * mix(0.4, 1.0, night_amount);
}

void light() {
	float ndl = dot(NORMAL, LIGHT);
	float band = smoothstep(-0.05 * v_far, mix(0.14, 0.22, v_far), ndl) * 0.42 + smoothstep(mix(0.38, 0.30, v_far), mix(0.56, 0.64, v_far), ndl) * 0.58;
	vec3 lc = LIGHT_COLOR * ATTENUATION / PI;
	DIFFUSE_LIGHT += band * lc;
	float ndh = max(dot(NORMAL, normalize(VIEW + LIGHT)), 0.0);
	float hi = smoothstep(0.25, 0.6, pow(ndh, mix(18.0, 70.0, gloss))) * step(0.0, ndl);
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.5);
	float edge = smoothstep(0.40, 0.75, fres) * smoothstep(-0.25, 0.35, ndl);
	SPECULAR_LIGHT += lc * (hi * mix(1.0, 0.5, v_far * (1.0 - gloss)) * mix(0.10, 0.9, gloss) + edge * rim_strength * mix(1.0, 0.12, v_far));
}
