shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;
#include "res://shaders/include/building_fade.gdshaderinc"

// Backlit acrylic sign: tubes show through unevenly.
// emission_energy is driven by CityAtmosphere.register_window().

uniform float emission_energy = 1.0;
uniform vec3 sign_color : source_color = vec3(0.886, 0.220, 0.165); // Vesuvio Red
uniform float unevenness = 1.0;
varying vec3 v_world_pos;
varying vec3 v_local_pos;

float h11(float p) {
	return fract(sin(p * 91.345) * 47453.5);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_local_pos = VERTEX;
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	float tube = 0.5 + 0.5 * cos(v_local_pos.y * 21.0);
	float x = v_local_pos.x * 0.83;
	float bay = mix(h11(floor(x)), h11(floor(x) + 1.0), smoothstep(0.0, 1.0, fract(x)));
	float lit = mix(1.0, (0.72 + 0.28 * tube) * (0.78 + 0.34 * bay), unevenness);
	vec3 c = sign_color * COLOR.rgb;
	ALBEDO = c * 0.55;
	EMISSION = c * lit * emission_energy;
	ROUGHNESS = 0.22;
}
