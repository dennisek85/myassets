shader_type canvas_item;
render_mode blend_premul_alpha, unshaded;

// Draws tyre tracks and footprints into the track map (scripts/world/track_map.gd): a SubViewport with HDR 2D
// (RGBA16F), never cleared, drawn only on frames that bring new marks.
//
// What a texel holds, premultiplied by how much of it is covered (c, soft at the edges):
//   R = c * when (snow fallen when trodden, relative to the map's base), G = c * kind (1 tyre, 0 foot), A = c.
// Premultiplied blending (ONE, ONE_MINUS_SRC_ALPHA on colour and alpha alike) lays a new mark over the old ones:
// newest wins where it covers fully, a soft edge mixes. Every channel is a coverage-weighted sum, so bilinear filtering
// in the ground shader is exact: when = R / A, kind = G / A. Clears use track_clear.gdshader (no blending, writes 0).

uniform float now_rel = 0.0;
uniform float kind = 1.0;
uniform int shape = 0; // 0 tyre line (UV.x = metres across), 1 print (UV = metres across, along), 2 clear
uniform vec2 inner = vec2(0.05, 0.0); // tyre: full depth up to inner.x metres off the middle
uniform vec2 outer = vec2(0.13, 0.0); // tyre: nothing from outer.x; print: the oval's half size (across, along)

void fragment() {
	if (shape == 2) {
		COLOR = vec4(0.0, 0.0, 0.0, 1.0);
	} else {
		float c;
		if (shape == 0) {
			c = 1.0 - smoothstep(inner.x, outer.x, abs(UV.x));
		} else {
			c = 1.0 - smoothstep(0.45, 1.0, length(UV / outer));
		}
		COLOR = vec4(now_rel * c, kind * c, 0.0, c);
	}
}
