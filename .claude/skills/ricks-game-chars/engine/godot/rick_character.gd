## Ricks character controller for Godot 4.3+.
## Put rick_toon.gdshader next to this script. Either set `model` to the imported .glb
## (the script instances it as a child) or make the .glb scene a child of this node yourself.
## Point `manifest` at the <name>.json written by build.py (faces, loop flags, face events).
class_name RickCharacter
extends Node3D

signal face_changed(face: String)

@export var model: PackedScene
@export_file("*.json") var manifest: String = ""
@export var toon_shader: Shader
@export var start_clip: String = "Idle"
@export var auto_blink: bool = true
@export var use_face_events: bool = true
@export_range(0.0, 1.0) var blend_time: float = 0.15

var faces: PackedStringArray = ["deadpan", "blink", "sus", "smug", "shock", "happy", "panic", "talk"]
var clips: Dictionary = {}
var anim: AnimationPlayer
var face: String = "deadpan"          # the face the character holds (blinks and talking return to it)

var _face_mats: Array[ShaderMaterial] = []
var _shown: String = ""
var _blink_left: float = 0.0
var _next_blink: float = 2.0
var _talk_left: float = 0.0
var _talk_clock: float = 0.0
var _events: Array = []
var _event_idx: int = -1
var _fps: float = 30.0

func _ready() -> void:
	_load_manifest()
	var root: Node = self
	if model:
		root = model.instantiate()
		add_child(root)
	if toon_shader == null:
		toon_shader = load(get_script().resource_path.get_base_dir().path_join("rick_toon.gdshader"))
	_apply_toon(root)
	anim = _find_anim(root)
	if anim:
		for c in clips:
			if anim.has_animation(c) and clips[c].get("loop", false):
				anim.get_animation(c).loop_mode = Animation.LOOP_LINEAR
		if start_clip != "" and anim.has_animation(start_clip):
			play(start_clip)
	_show(face)
	_next_blink = randf_range(1.5, 4.0)

## Play a clip by name ("Idle", "Walk", "Run", "Jump", "Wave", "Point", "Cheer", "Hit", "Talk").
func play(clip: String, blend: float = -1.0, speed: float = 1.0) -> void:
	if anim == null or not anim.has_animation(clip):
		push_warning("RickCharacter: no clip %s" % clip)
		return
	anim.play(clip, blend_time if blend < 0.0 else blend, speed)
	_events = clips.get(clip, {}).get("face_events", []) if use_face_events else []
	_event_idx = -1
	if clips.get(clip, {}).get("talk", false):
		say(anim.get_animation(clip).length)

## Hold an expression (one of `faces`).
func set_face(name: String) -> void:
	if not faces.has(name):
		push_warning("RickCharacter: unknown face %s" % name)
		return
	face = name
	if _talk_left <= 0.0 and _blink_left <= 0.0:
		_show(name)

## Flap the mouth for `seconds` (lines of dialogue).
func say(seconds: float) -> void:
	_talk_left = seconds
	_talk_clock = 0.0

func blink() -> void:
	if face in ["shock", "panic", "blink"]:
		return
	_blink_left = 0.12
	_show("blink")

func _process(delta: float) -> void:
	if use_face_events and anim and anim.is_playing() and not _events.is_empty():
		var frame := anim.current_animation_position * _fps
		var idx := -1
		for i in _events.size():
			if frame >= float(_events[i][0]):
				idx = i
		if idx != _event_idx and idx >= 0:
			_event_idx = idx
			set_face(String(_events[idx][1]))
	if _talk_left > 0.0:
		_talk_left -= delta
		_talk_clock += delta
		if _talk_left <= 0.0:
			_show(face)
		else:
			_show("talk" if int(_talk_clock / 0.11) % 2 == 0 else face)
		return
	if _blink_left > 0.0:
		_blink_left -= delta
		if _blink_left <= 0.0:
			_show(face)
	elif auto_blink:
		_next_blink -= delta
		if _next_blink <= 0.0:
			_next_blink = randf_range(2.0, 5.0)
			blink()

func _show(name: String) -> void:
	if name == _shown:
		return
	_shown = name
	var idx := faces.find(name)
	for m in _face_mats:
		m.set_shader_parameter("face_tile", max(idx, 0))
	face_changed.emit(name)

func _apply_toon(root: Node) -> void:
	for node in _all(root, "MeshInstance3D"):
		var mi := node as MeshInstance3D
		var mesh: Mesh = mi.mesh
		for s in mesh.get_surface_count():
			var src: Material = mi.get_active_material(s)
			var tex: Texture2D = null
			if src is BaseMaterial3D:
				tex = (src as BaseMaterial3D).albedo_texture
			var sm := ShaderMaterial.new()
			sm.shader = toon_shader
			sm.set_shader_parameter("albedo_tex", tex)
			var is_face := src != null and String(src.resource_name).ends_with("_face")
			sm.set_shader_parameter("is_face", is_face)
			sm.set_shader_parameter("face_tiles", faces.size())
			if is_face:
				_face_mats.append(sm)
			mi.set_surface_override_material(s, sm)

func _load_manifest() -> void:
	if manifest == "" or not FileAccess.file_exists(manifest):
		return
	var data = JSON.parse_string(FileAccess.get_file_as_string(manifest))
	if typeof(data) != TYPE_DICTIONARY:
		push_warning("RickCharacter: bad manifest %s" % manifest)
		return
	faces = PackedStringArray(data.get("faces", faces))
	clips = data.get("clips", {})
	_fps = float(data.get("fps", 30))

func _find_anim(root: Node) -> AnimationPlayer:
	var found := _all(root, "AnimationPlayer")
	return found[0] if found.size() > 0 else null

func _all(n: Node, cls: String) -> Array:
	var out: Array = []
	if n.is_class(cls):
		out.append(n)
	for c in n.get_children():
		out.append_array(_all(c, cls))
	return out
