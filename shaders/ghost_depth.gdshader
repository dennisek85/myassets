shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_always, cull_disabled, shadows_disabled, fog_disabled;
// Depth only, for a building while it ghosts (GeometryInstance3D.transparency, CutawayService): put on as its
// material_overlay with a lower render priority than everything else see-through, so it draws first and leaves the
// nearest face of the shell in the depth buffer. The building's own see-through pass then shows only that outer shell
// (inner floors, roofs and back walls fail the depth test whatever order they are drawn in), and the outline of a player
// behind it (player_outline_hull, inverted depth test) finds something in front. Draws no colour.

void fragment() {
	ALBEDO = vec3(0.0);
	ALPHA = 0.0;
}
