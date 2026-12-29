extends CharacterBody3D

@export var gravity_strength := 9.8
@export var hand_push_gain := 0.82
@export var minimum_push_speed := 0.35
@export var maximum_move_speed := 6.0
@export var ground_friction := 1.5
@export var hand_contact_radius := 0.14

@onready var xr_origin: XROrigin3D = $XROrigin3D
@onready var xr_camera: XRCamera3D = $XROrigin3D/XRCamera3D
@onready var left_hand: XRController3D = $XROrigin3D/LeftHand
@onready var right_hand: XRController3D = $XROrigin3D/RightHand

var xr_enabled := false
var _hand_history: Dictionary = {}
var _hand_shape := SphereShape3D.new()
var _mouse_sensitivity := 0.0022
var _desktop_pitch := 0.0
var _left_arm_visual: MeshInstance3D
var _right_arm_visual: MeshInstance3D

func _ready() -> void:
	_hand_shape.radius = hand_contact_radius
	_hand_history["left"] = left_hand.global_position
	_hand_history["right"] = right_hand.global_position
	xr_camera.current = true
	_left_arm_visual = _create_arm_visual("LeftArm")
	_right_arm_visual = _create_arm_visual("RightArm")

func _create_arm_visual(arm_name: String) -> MeshInstance3D:
	var arm := MeshInstance3D.new()
	arm.name = arm_name
	var cylinder := CylinderMesh.new()
	cylinder.top_radius = 0.055
	cylinder.bottom_radius = 0.065
	cylinder.height = 1.0
	arm.mesh = cylinder
	var material := StandardMaterial3D.new()
	material.albedo_color = Color(0.24, 0.43, 0.58)
	material.roughness = 0.88
	arm.material_override = material
	xr_origin.add_child(arm)
	return arm

func _process(_delta: float) -> void:
	if xr_enabled:
		_update_arm_visual(_left_arm_visual, left_hand, Vector3(-0.22, 1.22, 0.0))
		_update_arm_visual(_right_arm_visual, right_hand, Vector3(0.22, 1.22, 0.0))
	else:
		_left_arm_visual.visible = false
		_right_arm_visual.visible = false

func _update_arm_visual(arm: MeshInstance3D, hand: XRController3D, shoulder: Vector3) -> void:
	if not hand.get_is_active():
		arm.visible = false
		return
	var wrist := xr_origin.to_local(hand.global_position)
	var segment := wrist - shoulder
	var arm_length := segment.length()
	if arm_length < 0.05:
		arm.visible = false
		return
	arm.visible = true
	arm.position = shoulder + segment * 0.5
	arm.scale = Vector3(1.0, arm_length, 1.0)
	arm.quaternion = Quaternion(Vector3.UP, segment.normalized())

func set_xr_enabled(enabled: bool) -> void:
	xr_enabled = enabled
	if enabled:
		xr_camera.position = Vector3.ZERO
		# Reset controller samples after OpenXR starts so the first tracked pose
		# cannot create a huge one-frame movement impulse.
		_hand_history["left"] = left_hand.global_position
		_hand_history["right"] = right_hand.global_position
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	else:
		xr_camera.position = Vector3(0, 1.65, 0)
		_left_arm_visual.visible = false
		_right_arm_visual.visible = false

func _physics_process(delta: float) -> void:
	if xr_enabled:
		_apply_hand_locomotion(delta)
	else:
		_apply_desktop_locomotion(delta)
	if not is_on_floor():
		velocity.y -= gravity_strength * delta
	elif velocity.y < 0.0:
		velocity.y = 0.0
	move_and_slide()

func _apply_hand_locomotion(delta: float) -> void:
	var pushed := false
	pushed = _try_hand_push(left_hand, "left", delta) or pushed
	pushed = _try_hand_push(right_hand, "right", delta) or pushed
	var horizontal := Vector2(velocity.x, velocity.z)
	if horizontal.length() > maximum_move_speed:
		horizontal = horizontal.normalized() * maximum_move_speed
		velocity.x = horizontal.x
		velocity.z = horizontal.y
	velocity.y = clampf(velocity.y, -maximum_move_speed, maximum_move_speed)
	if not pushed and is_on_floor():
		velocity.x = move_toward(velocity.x, 0.0, ground_friction * delta)
		velocity.z = move_toward(velocity.z, 0.0, ground_friction * delta)

func _hand_touches_surface(world_position: Vector3) -> bool:
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = _hand_shape
	query.transform = Transform3D(Basis.IDENTITY, world_position)
	query.collision_mask = 1
	query.collide_with_bodies = true
	query.collide_with_areas = false
	query.exclude = [get_rid()]
	return not get_world_3d().direct_space_state.intersect_shape(query, 1).is_empty()

func _try_hand_push(hand: XRController3D, hand_key: String, delta: float) -> bool:
	if not hand.get_is_active():
		_hand_history[hand_key] = hand.global_position
		return false
	var current_position: Vector3 = hand.global_position
	var previous_position: Vector3 = _hand_history.get(hand_key, current_position)
	_hand_history[hand_key] = current_position
	if delta <= 0.0:
		return false

	# Check the previous, current, and midpoint palm positions. This preserves a
	# planted-hand push even when the palm slides just clear of the surface.
	var midpoint := previous_position.lerp(current_position, 0.5)
	var touching := _hand_touches_surface(previous_position)
	if not touching:
		touching = _hand_touches_surface(midpoint)
	if not touching:
		touching = _hand_touches_surface(current_position)
	if not touching:
		return false

	var hand_velocity := (current_position - previous_position) / delta
	hand_velocity -= Vector3(velocity.x, velocity.y, velocity.z)
	if hand_velocity.length() < minimum_push_speed:
		return false
	var push_velocity := -hand_velocity * hand_push_gain
	velocity += push_velocity
	return true

func _apply_desktop_locomotion(delta: float) -> void:
	var input_vector := Vector2.ZERO
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		input_vector.x -= 1.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		input_vector.x += 1.0
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP):
		input_vector.y += 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN):
		input_vector.y -= 1.0
	input_vector = input_vector.normalized()
	var forward := -xr_camera.global_transform.basis.z
	forward.y = 0.0
	forward = forward.normalized()
	var right := xr_camera.global_transform.basis.x
	right.y = 0.0
	right = right.normalized()
	var direction := (right * input_vector.x + forward * input_vector.y).normalized()
	var target := direction * 3.0
	velocity.x = move_toward(velocity.x, target.x, 10.0 * delta)
	velocity.z = move_toward(velocity.z, target.z, 10.0 * delta)

func _unhandled_input(event: InputEvent) -> void:
	if xr_enabled:
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif event is InputEventKey and event.keycode == KEY_ESCAPE and event.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		xr_origin.rotate_y(-event.relative.x * _mouse_sensitivity)
		_desktop_pitch = clampf(_desktop_pitch - event.relative.y * _mouse_sensitivity, -1.15, 1.15)
		xr_camera.rotation.x = _desktop_pitch
