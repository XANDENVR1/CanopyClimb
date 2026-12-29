extends Node3D

const PLAYER_SCENE: PackedScene = preload("res://scenes/player.tscn")

var _openxr_interface: XRInterface
var _player: CharacterBody3D
var _xr_start_error := ""


func _ready() -> void:
	print("Canopy Climb: starting scene.")
	var xr_started := _start_openxr()

	_create_environment()
	_create_ground()
	_create_player(xr_started)

	if xr_started:
		print("Canopy Climb: immersive world created; waiting for tracked controllers.")
	else:
		_show_xr_fallback_message()
		print("Canopy Climb: preview mode started because OpenXR did not initialize.")


func _start_openxr() -> bool:
	_openxr_interface = XRServer.find_interface("OpenXR")
	if _openxr_interface == null:
		_xr_start_error = "The OpenXR interface is missing from this application."
		push_error(_xr_start_error)
		get_viewport().use_xr = false
		return false

	# This project uses the OpenGL Compatibility renderer. Godot permits
	# OpenXR to be initialized at runtime for non-Vulkan renderers.
	if not _openxr_interface.is_initialized():
		print("Canopy Climb: initializing OpenXR at runtime.")
		if not _openxr_interface.initialize():
			_xr_start_error = "OpenXR initialization failed on this headset."
			push_error(_xr_start_error)
			get_viewport().use_xr = false
			return false

	if not _openxr_interface.is_initialized():
		_xr_start_error = "OpenXR returned without entering the initialized state."
		push_error(_xr_start_error)
		get_viewport().use_xr = false
		return false

	XRServer.primary_interface = _openxr_interface
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	get_viewport().use_xr = true
	print("Canopy Climb: OpenXR initialized and XR viewport enabled.")
	return true


func _create_environment() -> void:
	var world_env := WorldEnvironment.new()
	world_env.name = "WorldEnvironment"

	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color(0.16, 0.43, 0.88, 1.0)
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.34, 0.47, 0.72, 1.0)
	environment.ambient_light_energy = 0.55
	world_env.environment = environment
	add_child(world_env)


func _create_ground() -> void:
	var ground := StaticBody3D.new()
	ground.name = "BlackFloor"
	ground.collision_layer = 1
	ground.collision_mask = 0
	add_child(ground)

	var floor_mesh := MeshInstance3D.new()
	floor_mesh.name = "FloorMesh"
	var plane := PlaneMesh.new()
	plane.size = Vector2(100.0, 100.0)
	floor_mesh.mesh = plane

	var floor_material := StandardMaterial3D.new()
	floor_material.albedo_color = Color(0.008, 0.008, 0.012, 1.0)
	floor_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	floor_material.roughness = 1.0
	floor_mesh.material_override = floor_material
	ground.add_child(floor_mesh)

	var floor_collision := CollisionShape3D.new()
	floor_collision.name = "FloorCollision"
	var floor_shape := BoxShape3D.new()
	floor_shape.size = Vector3(100.0, 0.5, 100.0)
	floor_collision.shape = floor_shape
	floor_collision.position.y = -0.25
	ground.add_child(floor_collision)


func _create_player(xr_active: bool) -> void:
	_player = PLAYER_SCENE.instantiate() as CharacterBody3D
	_player.name = "Player"
	_player.position = Vector3.ZERO
	add_child(_player)
	_player.call("set_xr_enabled", xr_active)


func _show_xr_fallback_message() -> void:
	var overlay := CanvasLayer.new()
	overlay.name = "XRStartupDiagnostic"
	add_child(overlay)

	var message := Label.new()
	message.name = "StartupMessage"
	message.position = Vector2(28.0, 28.0)
	message.size = Vector2(1180.0, 220.0)
	message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	message.add_theme_font_size_override("font_size", 28)
	message.add_theme_color_override("font_color", Color(1.0, 0.92, 0.55, 1.0))
	message.text = "Canopy Climb opened in preview mode.\nOpenXR did not start, so headset tracking is not active.\n" + _xr_start_error
	overlay.add_child(message)
