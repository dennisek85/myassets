shader_type spatial;
render_mode diffuse_burley, specular_disabled;
#include "res://shaders/include/building_fade.gdshaderinc"

// The cut surface shown on top of the first storey while the floors above are faded away:
// a plan of flats along a corridor, dark walls and dim floors. Object space, so it fits any block.

uniform vec2 half_size = vec2(10.0, 5.0);
global uniform float wetness;
varying vec3 v_world_pos;
varying vec3 v_local_pos;

float h21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_local_pos = VERTEX;
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	vec2 p = v_local_pos.xz;
	bool corridor = abs(p.y) < 0.85;
	float n = max(1.0, floor(half_size.x * 2.0 / 3.4 + 0.5));
	float cw = half_size.x * 2.0 / n;
	float cell = floor((p.x + half_size.x) / cw);
	float fx = (p.x + half_size.x) - cell * cw;
	float wall = 0.0;
	vec2 edge = half_size - abs(p);
	wall = max(wall, step(min(edge.x, edge.y), 0.26));
	wall = max(wall, step(abs(abs(p.y) - 0.85), 0.08) * (1.0 - step(abs(fx - cw * 0.5), 0.45)));
	wall = max(wall, corridor ? 0.0 : step(min(fx, cw - fx), 0.08));
	float deep = half_size.y * 0.56;
	wall = max(wall, corridor ? 0.0 : step(abs(abs(p.y) - deep), 0.05) * (1.0 - step(abs(fx - cw * 0.72), 0.42)));
	float id = h21(vec2(cell + 3.0, step(0.0, p.y) * 5.0 + step(deep, abs(p.y)) * 11.0));
	vec3 wood = mix(vec3(0.20, 0.13, 0.075), vec3(0.26, 0.19, 0.12), h21(vec2(floor(p.y / 0.16), floor(p.x / 1.1 + h21(vec2(floor(p.y / 0.16), 2.0))))));
	vec3 lino = mix(vec3(0.16, 0.17, 0.15), vec3(0.21, 0.19, 0.16), id);
	vec3 tiles = vec3(0.24, 0.24, 0.23) * (0.8 + 0.2 * step(0.04, fract(p.x / 0.3)) * step(0.04, fract(p.y / 0.3)));
	vec3 floor_col = corridor ? vec3(0.13, 0.13, 0.12) : (id < 0.45 ? wood : (id < 0.8 ? lino : tiles));
	ALBEDO = mix(floor_col * 0.62, vec3(0.030, 0.031, 0.034), wall);
	// Never a black hole at night
	EMISSION = floor_col * (1.0 - wall) * 0.016;
	ROUGHNESS = 0.9;
}
