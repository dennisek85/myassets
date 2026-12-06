shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled;
#include "res://shaders/include/wet_ground.gdshaderinc"

// Kerb slush (night plan 4, W1, redone): grey-brown half-melted lumps with grit frozen in, a paler crest, and a
// dark wet margin where it melts into the road (UV.y near 0 is the foot of the ridge, 1 the crest).
// Never pure white: #B8BEC3 is the brightest it gets, unless fresh snow has fallen on it (snow.y).
uniform vec3 clean : source_color = vec3(0.50, 0.53, 0.56);
uniform vec3 dirty : source_color = vec3(0.24, 0.22, 0.20);
uniform vec3 melt : source_color = vec3(0.075, 0.072, 0.07);
// The bank is built at full size. Without settled snow it is a low bank of old slush; it grows to full height and
// width as the snow settles (snow.x) and shrinks back as it melts (decision 2026-12-03-snow-and-physics).
// UV2: x metres risen above the kerb line, y metres out from it; COLOR.rg the sideways direction (0..1).
const float BASE_HEIGHT = 0.40;
const float BASE_WIDTH = 0.70;
varying vec3 v_world_pos;
varying float v_bank;

void vertex() {
	float grow = smoothstep(0.0, 0.85, snow.x);
	float h = mix(BASE_HEIGHT, 1.0, grow);
	float w = mix(BASE_WIDTH, 1.0, grow);
	vec2 side = COLOR.rg * 2.0 - 1.0;
	VERTEX.y -= UV2.x * (1.0 - h);
	VERTEX.xz -= side * UV2.y * (1.0 - w);
	// The normal of the squashed shape: across and up scaled the other way
	vec3 across = vec3(side.x, 0.0, side.y);
	float n_across = dot(NORMAL, across);
	NORMAL = normalize(NORMAL - across * n_across + across * n_across / w);
	NORMAL.y /= h;
	NORMAL = normalize(NORMAL);
	v_bank = grow;
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float n = wg_noise(wp * 2.2);
	float crest = clamp(UV.y, 0.0, 1.0);
	float foot = 1.0 - smoothstep(0.0, 0.22, crest); // the soft edge: wet, dark, shiny like the road
	vec3 col = mix(dirty, clean, clamp(crest * 0.85 + (n - 0.5) * 0.9, 0.0, 1.0));
	// Road grit and spray frozen into the lower half, in specks and streaks
	float grit = step(0.82, wg_hash21(floor(wp * 22.0))) * (1.0 - crest * 0.7);
	float spray = smoothstep(0.55, 0.8, wg_noise(wp * vec2(6.0, 1.5) + 7.0)) * (1.0 - crest);
	col *= 1.0 - 0.55 * grit - 0.25 * spray;
	col *= mix(1.0, 0.85, wetness);
	// Settled cover: the wet black foot goes under the new snow, so the bank melts into the white ground instead of
	// sitting in a dark cut (pictures, 3 Dec evening)
	float cov = smoothstep(0.0, 0.6, snow.x);
	col = mix(col, melt, foot * 0.85 * (1.0 - 0.85 * cov));
	float rough = mix(0.85, 0.62, wetness * (1.0 - crest * 0.5));
	rough = mix(rough, 0.12, foot * wetness * (1.0 - cov));
	// Fresh snow on the upper part as it settles; the lower part keeps the grey road spray, so the bank reads as a
	// pile with a dirty skirt, not a white cut-out (user, 3 Dec)
	if (snow.x > 0.001) {
		float amt = smoothstep(0.30, 0.70, crest + (v_bank - 0.5) * 0.35 + (n - 0.5) * 0.45 + cov * 0.2) * smoothstep(0.0, 0.5, snow.x);
		vec3 fresh = wg_snow_col(snow.y, 0.3, n);
		col = mix(col, fresh, amt);
		col = mix(col, fresh * 0.92, foot * cov * 0.75);
		rough = mix(rough, 0.85, amt);
	}
	// A little darker where it meets the ground and in the folds, so the lump reads in 3D at game distance
	col *= mix(mix(0.72, 0.9, cov), 1.0, smoothstep(0.0, 0.55, crest));
	ALBEDO = col;
	vec2 e = vec2(wg_noise(wp * 14.0 + 3.0) - 0.5, wg_noise(wp * 14.0 + 9.0) - 0.5);
	// The real shape shows (lamp side and shadow side), with small bumps; the wet foot lies flat like the road.
	// Was "mostly upward" (0.9): that lit the bank flat, white paper from above (user, 3 Dec).
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(e.x * 0.12, 0.25 + foot * 2.0, e.y * 0.12, 0.0)).xyz);
	ROUGHNESS = rough;
	SPECULAR = mix(0.25, 0.6, foot * wetness);
}
