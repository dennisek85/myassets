// Shared building cutaway: per-instance dissolve (indoors cutaway, camera inside a building).
// Usage in fragment(): if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) discard;
// The see-through ring round the player was removed for good on 3 Dec (round 8): a building that hides the player
// ghosts whole (CutawayService.GHOST_OUTSIDE, GeometryInstance3D.transparency) or, with an interior, stays solid.

instance uniform float instance_fade : hint_range(0.0, 1.0) = 0.0;
instance uniform float min_dissolve_y = 0.42;

global uniform vec3 occlusion_cam_pos;

bool bf_hidden(vec3 world_pos, vec3 view_pos, vec2 frag_xy) {
	// 1.0 only in the main camera pass (0.0 in shadow maps and reflection probes).
	float is_main_cam = 1.0 - step(0.45, distance(view_pos, occlusion_cam_pos));
	float above_plinth = smoothstep(min_dissolve_y - 0.04, min_dissolve_y + 0.06, world_pos.y);
	float dissolve = instance_fade * above_plinth * is_main_cam;
	float ign = fract(52.9829189 * fract(dot(frag_xy, vec2(0.06711056, 0.00583715))));
	return dissolve > ign + 0.005 || dissolve >= 0.999;
}
