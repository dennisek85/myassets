shader_type spatial;
render_mode blend_add, depth_draw_never, cull_back, unshaded;

uniform vec4 beam_color : source_color = vec4(0.62, 0.88, 1.0, 0.10);
uniform float cone_height = 13.0;
uniform float proximity_fade_dist = 2.6;
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_nearest;

varying float v_along; // 0.0 at headlight origin (+Y top of CylinderMesh), 1.0 at far wide end (-Y bottom)

void vertex() {
	v_along = clamp(0.5 - (VERTEX.y / max(0.1, cone_height)), 0.0, 1.0);
}

void fragment() {
	float axial_fade = smoothstep(0.0, 0.12, v_along) * pow(1.0 - smoothstep(0.08, 0.98, v_along), 2.2);

	// Soft grazing-angle fade so cylinder silhouette edges vanish completely
	float ndv = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float edge_soft = pow(clamp(ndv, 0.0, 1.0), 2.8);

	// Wide depth intersection feathering so road contact has zero geometric seam
	float depth_raw = texture(depth_tex, SCREEN_UV).r;
	vec4 upos = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, depth_raw, 1.0);
	float scene_z = -upos.z / upos.w;
	float frag_z = -VERTEX.z;
	float prox = smoothstep(0.0, proximity_fade_dist, scene_z - frag_z);

	ALBEDO = beam_color.rgb;
	ALPHA = beam_color.a * axial_fade * edge_soft * prox;
}
