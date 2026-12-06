// Road step 24: how a hurt car looks, from its hp alone (CarDamageRules.look, DriftVehicle.show_damage). Shared by the
// car body (comic.gdshader) and its ink line (ink_line.gdshaderinc), so the line follows every dent.
// car_wear: x dents (0..5), y scratches and dirt (0..1), z seed (from the car's name: the same dents on every PC),
//           w bumper sag in metres, its sign the front's side in the model (+ for +Z).
// car_box_min/max: the body mesh's bounds (ComicLook sets them per model); left at 0 nothing moves (people, props).
// Slots 4 and 5: 0 and 1 are occluded_rim, instance_fade and min_dissolve_y, which share an instance with these (review).
instance uniform vec4 car_wear : instance_index(4) = vec4(0.0);
uniform vec3 car_box_min = vec3(0.0);
uniform vec3 car_box_max = vec3(0.0);

const float DENT_DEPTH = 0.04; // metres, at a dent's middle
const float DENT_RADIUS = 0.35; // metres

vec3 car_hash3(float n) {
	return fract(sin(vec3(n * 12.9898, n * 78.233 + 1.7, n * 37.719 + 4.3)) * 43758.5453);
}

// The vertex as the dents and the sagging bumper leave it. scale: how many metres one model unit is.
vec3 car_dent(vec3 v, float scale) {
	vec3 h = (car_box_max - car_box_min) * 0.5;
	if (h.x <= 0.0 || (car_wear.x < 0.5 && car_wear.w == 0.0)) {
		return v;
	}
	vec3 c = (car_box_max + car_box_min) * 0.5;
	float s = max(scale, 0.0001);
	int count = int(car_wear.x + 0.5);
	for (int i = 0; i < 5; i++) {
		if (i >= count) {
			break;
		}
		vec3 r = car_hash3(car_wear.z + float(i) * 7.13);
		vec3 p;
		if (r.x < 0.6) { // a side: doors and wings
			p = c + vec3((r.x < 0.3 ? -1.0 : 1.0) * h.x, mix(-0.2, 0.35, r.y) * h.y, mix(-0.85, 0.85, r.z) * h.z);
		} else { // a corner of the front or the back
			p = c + vec3(mix(-0.8, 0.8, r.y) * h.x, mix(-0.35, 0.15, r.z) * h.y, (r.x < 0.8 ? -1.0 : 1.0) * h.z);
		}
		float w = 1.0 - smoothstep(0.0, DENT_RADIUS, distance(v, p) * s);
		vec3 inward = c - v;
		inward.y = 0.0;
		v += normalize(inward + vec3(0.0001)) * (DENT_DEPTH * w * w / s);
	}
	if (car_wear.w != 0.0) { // the bumper's lower half at the front drops
		float front = sign(car_wear.w);
		float along = smoothstep(0.55, 1.0, (v.z - c.z) * front / max(h.z, 0.0001));
		float low = 1.0 - smoothstep(car_box_min.y, c.y, v.y);
		v.y -= abs(car_wear.w) / s * along * low;
	}
	return v;
}
