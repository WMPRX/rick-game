// Ricks toon shader for Godot 4.3+ (Forward+, Mobile and Compatibility renderers).
// - 2-band lambert with the lavender Ricks shade colour, soft rim
// - ink outline: the mesh carries an inverted hull whose vertex colour alpha is 0 -> drawn unlit in ink
// - face atlas: set is_face on the face material and pick the expression with face_tile
shader_type spatial;
render_mode cull_back, depth_draw_opaque, specular_disabled;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform bool is_face = false;
uniform int face_tile = 0;
uniform int face_tiles = 8;
uniform vec4 shade_color : source_color = vec4(0.725, 0.682, 0.796, 1.0);
uniform float shade_threshold : hint_range(-1.0, 1.0) = 0.06;
uniform float shade_softness : hint_range(0.0, 0.5) = 0.02;
uniform vec4 ink_color : source_color = vec4(0.169, 0.122, 0.176, 1.0);
uniform float rim_amount : hint_range(0.0, 1.0) = 0.10;
uniform float rim_threshold : hint_range(0.0, 1.0) = 0.72;

varying float v_ink;

void vertex() {
	v_ink = 1.0 - COLOR.a;
}

void fragment() {
	vec2 uv = UV;
	if (is_face) {
		uv.x += float(face_tile) / float(face_tiles);
	}
	vec3 c = texture(albedo_tex, uv).rgb;
	ROUGHNESS = 1.0;
	if (v_ink > 0.5) {
		ALBEDO = vec3(0.0);
		EMISSION = ink_color.rgb;
	} else {
		ALBEDO = c;
		float rim = step(rim_threshold, 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0));
		EMISSION = c * rim * rim_amount;
	}
}

void light() {
	float ndl = dot(NORMAL, LIGHT);
	float lit = smoothstep(shade_threshold - shade_softness, shade_threshold + shade_softness, ndl);
	// LIGHT_COLOR already holds energy * PI; ALBEDO is applied by the engine after light()
	if (LIGHT_IS_DIRECTIONAL) {
		lit *= smoothstep(0.35, 0.65, ATTENUATION);   // received shadows join the shade band
		DIFFUSE_LIGHT += mix(shade_color.rgb, vec3(1.0), lit) * LIGHT_COLOR / PI;
	} else {
		DIFFUSE_LIGHT += lit * ATTENUATION * LIGHT_COLOR / PI;  // omni / spot lights: plain toon add
	}
}
