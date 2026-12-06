// The ink line: a shell of fixed thickness on the model, so it thins out with distance, within these pixel limits.
// Far away the shell sits a little behind the body, so fingers, lapels and arms in front of the chest get no line of their
// own (close up they keep it). FRINGE passes draw a faint border around the line.
uniform float thickness = 0.006;
uniform float px_min = 1.15;
uniform float px_max = 1.6;
uniform float extra = 0.0; // pixels outside the line
uniform float opacity = 1.0;
uniform float behind = 0.3; // metres, at game distance
uniform vec3 ink : source_color = vec3(0.035, 0.04, 0.06);
#include "res://shaders/include/car_dent.gdshaderinc"

void vertex() {
	VERTEX = car_dent(VERTEX, length(MODEL_MATRIX[0].xyz)); // the line follows a hurt car's dents (road step 24)
	vec3 vp = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec4 p = PROJECTION_MATRIX * vec4(vp, 1.0);
	vec2 n = (PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xy * VIEWPORT_SIZE;
	float px = clamp(thickness * abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y * 0.5 / p.w, px_min, px_max) + extra;
	p.xy += n / max(length(n), 0.0001) * px * 2.0 / VIEWPORT_SIZE * p.w;
	// Shoes keep their line: the ground is right behind them
	float back = behind * smoothstep(14.0, 32.0, p.w) * smoothstep(0.0, 0.5, VERTEX.y);
	vec4 q = PROJECTION_MATRIX * vec4(vp * (1.0 + back / length(vp)), 1.0);
	p.z = q.z / q.w * p.w;
	POSITION = p;
}

void fragment() {
	ALBEDO = ink;
#ifdef FRINGE
	ALPHA = opacity;
#endif
}
