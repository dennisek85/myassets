shader_type canvas_item;
render_mode blend_disabled, unshaded;

// Empties strips of the track map (scripts/world/track_map.gd) when its window moves: writes plain zero, no coverage.
// It cannot be a shape of track_stamp.gdshader: under premultiplied blending a clear needs alpha 1, which would read as
// a full-coverage mark made at time 0 (a grey band in fresh snow).

void fragment() {
	COLOR = vec4(0.0);
}
