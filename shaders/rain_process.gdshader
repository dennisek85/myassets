shader_type particles;

// Rain drop: falls, emits exactly one splash where it lands, then disappears.
// (ParticleProcessMaterial never fires its collision sub-emitter together with hide-on-contact.)
uniform vec3 extents = vec3(30.0, 0.5, 30.0);
uniform vec3 fall_dir = vec3(-0.08, -1.0, 0.05);
uniform float speed_min = 17.0;
uniform float speed_max = 21.0;
uniform float wobble = 0.0;
uniform float splash = 1.0;

float h(uint n) {
	n = (n << 13U) ^ n;
	n = n * (n * n * 15731U + 789221U) + 1376312589U;
	return float(n & 0x7fffffffU) / 2147483647.0;
}

void start() {
	uint s = NUMBER * 4U + RANDOM_SEED;
	TRANSFORM = mat4(1.0);
	TRANSFORM[3].xyz = EMISSION_TRANSFORM[3].xyz + (vec3(h(s), h(s + 1U), h(s + 2U)) * 2.0 - 1.0) * extents;
	VELOCITY = normalize(fall_dir) * mix(speed_min, speed_max, h(s + 3U));
	CUSTOM = vec4(0.0, 0.0, h(s + 1U) * 6.283, 0.0);
	if (h(s + 2U) > AMOUNT_RATIO) {
		ACTIVE = false;
	}
}

void process() {
	if (wobble > 0.0) {
		VELOCITY.xz += vec2(sin(TIME * 2.1 + CUSTOM.z), cos(TIME * 1.7 + CUSTOM.z * 1.3)) * wobble * DELTA;
	}
	if (COLLIDED) {
		if (splash > 0.5) {
			mat4 at = mat4(1.0);
			at[3].xyz = TRANSFORM[3].xyz + COLLISION_NORMAL * COLLISION_DEPTH;
			emit_subparticle(at, vec3(0.0), vec4(0.0), vec4(0.0), FLAG_EMIT_POSITION);
		}
		ACTIVE = false;
	}
}
