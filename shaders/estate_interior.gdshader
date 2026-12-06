shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, unshaded;
#include "res://shaders/include/building_fade.gdshaderinc"

// Room geometry behind shop glass. Light is baked into vertex colour, so it needs no lamps.
// emission_energy is driven by CityAtmosphere.register_window().

uniform float emission_energy = 1.0;
uniform vec3 light_color : source_color = vec3(1.0, 0.80, 0.52);
uniform float day_level = 0.10;
varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	ALBEDO = COLOR.rgb * (light_color * emission_energy + vec3(0.8, 0.9, 1.0) * day_level);
}
