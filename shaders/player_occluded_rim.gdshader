shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, depth_test_disabled, cull_back, shadows_disabled, fog_disabled;
// Pass 1 of the outline through walls (round 7): marks the whole silhouette in the stencil, nothing visible.
// Pass 2 (player_outline_hull.gdshader, this material's next_pass) draws a few pixels wider, only outside the mark.
// Both are transparent passes (ALPHA written): only those can read the stencil. 37 is this outline's stencil value.
stencil_mode write, compare_always, 37;

// Set per person and per car by CutawayService on each PC (looks only); 0 = no outline, the passes cost nothing.
instance uniform float occluded_rim : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	if (occluded_rim < 0.01) {
		discard;
	}
	ALBEDO = vec3(0.0);
	ALPHA = 0.0;
}
