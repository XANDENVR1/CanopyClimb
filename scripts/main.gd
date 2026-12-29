extends Node3D

const PLAYER_SCENE: PackedScene = preload("res://scenes/player.tscn")
var _rng := RandomNumberGenerator.new()
var _materials: Dictionary = {}

func _ready() -> void:
	_rng.seed = 8242026
	_create_environment()
	_create_ground()
	_create_forest()
	_create_training_area()
	_create_sign()
	_create_player()

func _create_player() -> void:
	var player := PLAYER_SCENE.instantiate() as CharacterBody3D
	player.name = "Player"
	player.position = Vector3(0.0, 0.0, 5.0)
	add_child(player)

	var openxr := XRServer.find_interface("OpenXR")
	var xr_ready := false
	if openxr != null:
		if not openxr.is_initialized():
			xr_ready = openxr.initialize()
		else:
			xr_ready = true
	if xr_ready:
		get_viewport().use_xr = true
		player.call("set_xr_enabled", true)
		print("Canopy Climb: OpenXR initialized.")
	else:
		player.call("set_xr_enabled", false)
		push_warning("OpenXR runtime unavailable; desktop preview controls active.")

func _create_environment() -> void:
	var world_env := WorldEnvironment.new()
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color(0.12, 0.28, 0.39)
	sky_material.sky_horizon_color = Color(0.62, 0.79, 0.78)
	sky_material.ground_bottom_color = Color(0.08, 0.16, 0.09)
	sky_material.ground_horizon_color = Color(0.40, 0.57, 0.37)
	sky.sky_material = sky_material
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.56, 0.66, 0.53)
	environment.ambient_light_energy = 0.78
	environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	world_env.environment = environment
	add_child(world_env)
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.rotation_degrees = Vector3(-48.0, -32.0, 0.0)
	sun.light_energy = 1.15
	sun.shadow_enabled = true
	add_child(sun)

func _create_ground() -> void:
	var body := StaticBody3D.new()
	body.name = "Ground"
	body.collision_layer = 1
	body.collision_mask = 0
	add_child(body)
	var mesh := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(64.0, 64.0)
	mesh.mesh = plane
	mesh.material_override = _material("ground", Color(0.25, 0.43, 0.22))
	mesh.position.y = -0.105
	body.add_child(mesh)
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(64.0, 0.2, 64.0)
	collision.shape = shape
	collision.position.y = -0.1
	body.add_child(collision)

func _create_forest() -> void:
	for index in range(26):
		var angle := TAU * float(index) / 26.0
		var radius := _rng.randf_range(10.0, 15.5)
		_create_tree(Vector3(cos(angle) * radius, 0.0, sin(angle) * radius), _rng.randf_range(0.85, 1.2))
	_create_tree(Vector3(-6.0, 0.0, -2.0), 0.85)
	_create_tree(Vector3(6.5, 0.0, -5.0), 1.0)
	_create_tree(Vector3(-7.0, 0.0, 6.0), 1.05)
	_create_tree(Vector3(8.0, 0.0, 4.0), 0.9)

func _create_tree(at: Vector3, tree_scale: float) -> void:
	var tree := Node3D.new()
	tree.position = at
	tree.scale = Vector3.ONE * tree_scale
	tree.name = "ForestTree"
	add_child(tree)
	var trunk := StaticBody3D.new()
	trunk.collision_layer = 1
	trunk.collision_mask = 0
	tree.add_child(trunk)
	var trunk_mesh := MeshInstance3D.new()
	var cylinder := CylinderMesh.new()
	cylinder.top_radius = 0.24
	cylinder.bottom_radius = 0.38
	cylinder.height = 3.2
	trunk_mesh.mesh = cylinder
	trunk_mesh.material_override = _material("bark", Color(0.29, 0.17, 0.09))
	trunk_mesh.position.y = 1.6
	trunk.add_child(trunk_mesh)
	var trunk_collision := CollisionShape3D.new()
	var trunk_shape := CylinderShape3D.new()
	trunk_shape.radius = 0.34
	trunk_shape.height = 3.2
	trunk_collision.shape = trunk_shape
	trunk_collision.position.y = 1.6
	trunk.add_child(trunk_collision)
	var colors := [Color(0.13, 0.34, 0.16), Color(0.18, 0.42, 0.19), Color(0.24, 0.47, 0.23)]
	for i in range(3):
		var canopy := MeshInstance3D.new()
		var sphere := SphereMesh.new()
		sphere.radius = 1.25 if i == 0 else 0.95
		sphere.height = sphere.radius * 2.0
		canopy.mesh = sphere
		canopy.material_override = _material("leaf_%s" % i, colors[i])
		canopy.position = Vector3(_rng.randf_range(-0.55, 0.55), 3.1 + float(i) * 0.45, _rng.randf_range(-0.45, 0.45))
		canopy.scale = Vector3(1.0, 0.9, 1.0)
		tree.add_child(canopy)

func _create_training_area() -> void:
	_add_platform(Vector3(0, 0.22, 1.2), Vector3(2.5, 0.44, 1.6), Color(0.42, 0.30, 0.18), "StartPad")
	_add_platform(Vector3(-1.7, 0.28, -1.1), Vector3(1.6, 0.56, 1.5), Color(0.47, 0.34, 0.20), "StepPadA")
	_add_platform(Vector3(1.6, 0.48, -2.6), Vector3(1.7, 0.96, 1.6), Color(0.50, 0.36, 0.21), "StepPadB")
	_add_platform(Vector3(0, 0.25, -4.8), Vector3(3, 0.5, 1.4), Color(0.43, 0.30, 0.17), "LandingPad")
	_create_tree(Vector3(0, 0, -8.2), 1.45)
	_add_rock(Vector3(-3.7, 0.55, -3.2), Vector3(1.25, 1.1, 1.25))
	_add_rock(Vector3(3.6, 0.6, -5.0), Vector3(1.35, 1.2, 1.15))
	_add_rock(Vector3(4.3, 0.42, 0.5), Vector3(1.1, 0.84, 1.0))
	_add_marker(Vector3(-1.7, 1.15, -1.1), Color(0.95, 0.77, 0.28))
	_add_marker(Vector3(1.6, 1.45, -2.6), Color(0.33, 0.83, 0.73))
	_add_marker(Vector3(0, 0.95, -4.8), Color(0.84, 0.52, 0.25))

func _add_platform(at: Vector3, size: Vector3, color: Color, node_name: String) -> void:
	var body := StaticBody3D.new()
	body.name = node_name
	body.position = at
	body.collision_layer = 1
	body.collision_mask = 0
	add_child(body)
	var mesh := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = size
	mesh.mesh = box
	mesh.material_override = _material("platform_" + node_name, color)
	body.add_child(mesh)
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	body.add_child(collision)

func _add_rock(at: Vector3, size: Vector3) -> void:
	var body := StaticBody3D.new()
	body.name = "MossyRock"
	body.position = at
	body.collision_layer = 1
	body.collision_mask = 0
	add_child(body)
	var mesh := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.5
	sphere.height = 1.0
	mesh.mesh = sphere
	mesh.scale = size
	mesh.material_override = _material("rock", Color(0.31, 0.37, 0.28))
	body.add_child(mesh)
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size * Vector3(0.9, 0.8, 0.9)
	collision.shape = shape
	body.add_child(collision)

func _add_marker(at: Vector3, color: Color) -> void:
	var marker := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.11
	sphere.height = 0.22
	marker.mesh = sphere
	marker.position = at
	marker.material_override = _material("marker_" + str(at), color, 0.28, true)
	add_child(marker)

func _create_sign() -> void:
	var sign := Label3D.new()
	sign.name = "WelcomeSign"
	sign.text = "CANOPY CLIMB\nOPENXR MOVEMENT TEST\n\nPlace a hand against a surface, then sweep it backward to push away.\n\nDesktop preview: WASD + mouse."
	sign.font_size = 48
	sign.outline_size = 9
	sign.modulate = Color(1, 0.96, 0.82)
	sign.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sign.position = Vector3(0, 2.35, -6.2)
	sign.pixel_size = 0.0025
	add_child(sign)

func _material(key: String, color: Color, roughness: float = 0.9, emission: bool = false) -> StandardMaterial3D:
	if _materials.has(key):
		return _materials[key]
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = roughness
	if emission:
		material.emission_enabled = true
		material.emission = color * 0.35
	_materials[key] = material
	return material
