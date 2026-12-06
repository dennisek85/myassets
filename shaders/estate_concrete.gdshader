shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;
#include "res://shaders/include/wet_ground.gdshaderinc"
#include "res://shaders/include/building_fade.gdshaderinc"

// SLASK estate concrete: board-formed panels with cast seams, drip streaks, rust, efflorescence
// and moss, plus wet tar-gravel on roofs. Projected from object space, so no UVs are needed.
// Vertex colour (white when absent): rgb = tint and baked shade, a = panel number.
// Panel rows follow world height (2.8 m storeys); each panel samples its own patch of concrete.

uniform sampler2D tex_concrete : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_concrete_nor : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_concrete_arm : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_roof : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_roof_nor : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;

uniform vec3 tint : source_color = vec3(0.545, 0.541, 0.518); // #8B8A84
uniform float panel_w = 3.4;
uniform float storey_h = 2.8;
uniform float roof_from_y = 1000.0;
uniform float weathering : hint_range(0.0, 1.5) = 1.0;

const vec3 CONCRETE_AVG = vec3(0.205, 0.195, 0.175); // linear mean of tex_concrete

varying vec3 v_world_pos;
varying vec3 v_local_pos;
varying vec3 v_local_nrm;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_local_pos = VERTEX;
	v_local_nrm = NORMAL;
}

void fragment() {
	if (bf_hidden(v_world_pos, INV_VIEW_MATRIX[3].xyz, FRAGCOORD.xy)) {
		discard;
	}
	vec3 n = normalize(v_local_nrm);
	float y = v_world_pos.y;
	bool is_wall = abs(n.y) < 0.6;
	bool side_x = abs(n.x) > abs(n.z);
	float h = side_x ? v_local_pos.z : v_local_pos.x;

	vec3 t_axis = (is_wall && side_x) ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);
	vec3 b_axis = is_wall ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, -1.0);
	vec2 uv = is_wall ? vec2(h, -y) : v_local_pos.xz;
	vec3 col;
	vec3 tn;
	float rough;
	float wet;
	vec3 slope = vec3(0.0);

	if (!is_wall && n.y > 0.0 && y > roof_from_y) {
		// Flat roof: tar and gravel with standing water
		vec3 a = texture(tex_roof, uv / 2.6).rgb;
		float big = wg_noise(v_world_pos.xz * 0.21) * 0.65 + wg_noise(v_world_pos.xz * 0.83) * 0.35;
		col = a * mix(1.25, 1.9, big);
		tn = texture(tex_roof_nor, uv / 2.6).rgb * 2.0 - 1.0;
		float pool = smoothstep(0.46, 0.60, big) * wetness;
		// Felt laps every metre
		float lap = 1.0 - smoothstep(0.0, 0.05, abs(fract(v_local_pos.x) - 0.5));
		col *= 1.0 - lap * 0.18;
		col *= mix(1.0, 0.62, wetness * (0.5 + 0.5 * pool));
		rough = mix(mix(0.92, 0.36, wetness), 0.07, pool);
		tn.xy *= mix(0.55, 0.03, pool);
		vec2 rip = wg_ripples(v_world_pos.xz, world_time, rain_amount) * pool * 0.3;
		slope = vec3(rip.x, 0.0, rip.y);
	} else {
		vec2 cell = vec2(floor(h / panel_w + 0.5), floor(y / storey_h + 0.001));
		vec2 pid = is_wall ? cell + (side_x ? 31.0 : 0.0) + (n.x + n.z) * 7.0 : vec2(3.0);
		pid.x += floor(COLOR.a * 32.0 + 0.1) * 3.0; // modelled blocks number their cast panels
		vec2 rnd = wg_hash22(pid + 0.5);
		// Every cast panel gets its own patch; gradients come from the unbroken coordinate.
		vec2 suv = uv / 2.9;
		vec2 puv = suv + rnd * vec2(1.0, 0.7);
		vec2 dx = dFdx(suv);
		vec2 dy = dFdy(suv);
		vec3 a = textureGrad(tex_concrete, puv, dx, dy).rgb;
		vec3 arm = textureGrad(tex_concrete_arm, puv, dx, dy).rgb;
		tn = textureGrad(tex_concrete_nor, puv, dx, dy).rgb * 2.0 - 1.0;

		vec3 detail = a / CONCRETE_AVG;
		col = tint * COLOR.rgb * mix(vec3(1.0), detail, 0.95) * (0.88 + 0.24 * rnd.x);
		rough = clamp(arm.g * 1.05, 0.45, 0.95);
		float ao = arm.r;

		if (is_wall) {
			float fx = abs(fract(h / panel_w + 0.5) - 0.5);
			float dh = (0.5 - fx) * panel_w;
			float fy = fract(y / storey_h + 0.001);
			float dv = min(fy, 1.0 - fy) * storey_h;
			float aa = max(fwidth(h) + fwidth(y), 0.004);
			float seam = 1.0 - smoothstep(0.016, 0.016 + aa, min(dh, dv));
			float seam_soft = 1.0 - smoothstep(0.0, 0.22, min(dh, dv));

			// Rain tracks run down from each storey joint
			float tracks = wg_noise(vec2(h * 2.1 + rnd.y * 9.0, y * 0.22)) * wg_noise(vec2(h * 7.3, y * 0.45 + 4.0));
			float track_m = smoothstep(0.20, 0.52, tracks) * mix(0.25, 1.0, fy) * weathering;
			float broad = wg_noise(vec2(h * 0.33, y * 0.21) + pid * 0.13);
			col *= 1.0 - 0.27 * track_m;
			col *= mix(0.86, 1.08, broad);
			col *= 1.0 - 0.11 * seam_soft * weathering;

			// Lime bloom under some joints
			float lime = smoothstep(0.62, 0.9, wg_noise(vec2(h * 1.4, y * 0.8) + 17.0)) * smoothstep(0.55, 1.0, fy);
			col = mix(col, vec3(0.42, 0.42, 0.40), lime * 0.35 * weathering);

			// Rust from drains and rebar, narrow and rare
			float rid = floor(h / 1.15);
			float has_rust = step(0.84, wg_hash21(vec2(rid, pid.y * 3.1 + 2.0)));
			float rx = abs(fract(h / 1.15) - 0.5 + (wg_noise(vec2(y * 2.0, rid)) - 0.5) * 0.12);
			float rust = has_rust * (1.0 - smoothstep(0.02, 0.11, rx)) * smoothstep(0.30, 1.0, fy);
			col = mix(col, vec3(0.20, 0.085, 0.03), rust * 0.62 * weathering);

			// Moss and splash dirt at the base
			float base = smoothstep(1.5, 0.05, y + (wg_noise(vec2(h * 1.7, y)) - 0.5) * 0.9);
			col = mix(col, vec3(0.055, 0.060, 0.038), base * 0.62 * weathering);

			col *= 1.0 - 0.62 * seam;
			tn.xy *= 1.0 - seam;
			// Wind-driven rain soaks walls unevenly, most along the tracks and near the ground
			wet = wetness * clamp(0.30 + 0.45 * track_m + 0.5 * base + 0.25 * broad, 0.0, 1.0);
		} else {
			wet = wetness * (n.y > 0.0 ? 1.0 : 0.25);
		}
		col *= mix(1.0, 0.58, wet);
		rough = mix(rough, n.y > 0.6 ? 0.24 : 0.40, wet * 0.85);
		AO = ao;
		AO_LIGHT_AFFECT = 0.3;
	}

	// Snow on roofs, balcony slabs and sills (night plan 4, W1): only faces looking up; nothing when snow.x is 0.
	if (snow.x > 0.001 && n.y > 0.6) {
		float sn = wg_noise(v_world_pos.xz * 1.3);
		float amt = smoothstep(0.2, 0.6, snow.x * 1.2 + (sn - 0.5) * 0.5);
		col = mix(col, wg_snow_col(snow.y, 0.0, sn), amt);
		rough = mix(rough, 0.88, amt);
		slope *= 1.0 - amt;
		tn.xy *= 1.0 - amt * 0.8;
	}
	vec3 nl = normalize(t_axis * tn.x * 1.1 + b_axis * tn.y * 1.1 + n + slope);
	vec3 nw = normalize(mat3(MODEL_MATRIX) * nl);
	if (!FRONT_FACING) {
		nw = -nw;
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
	ALBEDO = col;
	ROUGHNESS = clamp(rough, 0.06, 0.97);
	SPECULAR = 0.45;
}
