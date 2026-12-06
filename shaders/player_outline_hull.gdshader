shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, depth_test_inverted, cull_front, shadows_disabled, fog_disabled;
// Pass 2 of the outline through walls (round 7): the back faces pushed out by a fixed number of pixels on screen,
// drawn only outside the silhouette marked by pass 1 (stencil not 37) and only where something is in front
// (inverted depth test), so the line shows round the hidden parts and never as a fill.
stencil_mode read, compare_not_equal, 37;

uniform vec4 line_color : source_color = vec4(0.32, 0.92, 0.76, 0.95);
uniform float width_px = 2.5; // at 1080 pixels high; scales with the screen
uniform float toward_cam = 0.25; // metres: the soles' line must not show on the ground right in front of them
instance uniform float occluded_rim : hint_range(0.0, 1.0) = 0.0;

void vertex() {
	vec3 vp = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vp -= normalize(vp) * toward_cam;
	vec4 p = PROJECTION_MATRIX * vec4(vp, 1.0);
	vec2 n = (PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xy * VIEWPORT_SIZE;
	float px = width_px * VIEWPORT_SIZE.y / 1080.0;
	p.xy += n / max(length(n), 0.0001) * px * 2.0 / VIEWPORT_SIZE * p.w;
	POSITION = p;
}

void fragment() {
	if (occluded_rim < 0.01) {
		discard;
	}
	ALBEDO = line_color.rgb;
	ALPHA = line_color.a * occluded_rim;
}
