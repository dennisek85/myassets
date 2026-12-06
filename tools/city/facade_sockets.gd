extends SceneTree

## Road step 26 (B2): measures each baked city block (assets/models/city/block_tNN.glb) into
## data/city_v1/facade_sockets.json: where the facade kit (FacadeKit) may put things, in the model's own space.
## Run:  godot --headless --path . -s res://art_src/city/facade_sockets.gd
## Rays against the model's triangles, on a grid per storey (2.8 m, BuildingAssembler.STOREY_H):
## - "wall": a flat bit of the street wall (-Z) under a window row: air-con units, dishes, flower boxes;
## - "balcony": a balcony floor (a slab at least 0.8 m out from the wall): bikes, plants, drying racks, a dish;
## - "back": the same on the back wall (+Z): air-con units;
## - "roof": flat roof (normal up) near the top: roof boxes;
## - "pipes": the two front corners [x, z, height]: drainpipes;
## - "door": the middle of the street front at the ground: the entry canopy (only where the wall is flat there);
## - "ground": road step 29, the ground storey's street wall where it is flat (3 cm) from 1.0 to 2.6 m over 0.5 m either side
##   ([x, z], every metre): wall life (tags, posters, wall lamps, intercoms, roll shutters).

const STOREY := 2.8
const STEP_X := 1.6
const MODELS := "res://assets/models/city/"
const OUT := "res://data/city_v1/facade_sockets.json"

var _tris: Array[TriangleMesh] = []
var _xforms: Array[Transform3D] = []

func _init() -> void:
	var out := {}
	var names: PackedStringArray = []
	for f in DirAccess.get_files_at(MODELS):
		if f.begins_with("block_t") and f.ends_with(".glb"):
			names.append(f.get_basename())
	names.sort()
	for n in names:
		var ps := load(MODELS + n + ".glb") as PackedScene
		if ps == null:
			push_error("facade_sockets: cannot load %s" % n)
			continue
		var top := ps.instantiate() as Node3D
		out[n] = _measure(top)
		top.free()
		print("FACADE_SOCKETS %s: wall %d, balcony %d, back %d, roof %d, ground %d, door %s" % [n, out[n]["wall"].size(), out[n]["balcony"].size(), out[n]["back"].size(), out[n]["roof"].size(), out[n]["ground"].size(), "yes" if not out[n]["door"].is_empty() else "no"])
	var fa := FileAccess.open(OUT, FileAccess.WRITE)
	fa.store_string(_compact(out))
	fa.close()
	print("FACADE_SOCKETS wrote %d models" % out.size())
	quit(0)

func _measure(top: Node3D) -> Dictionary:
	_tris.clear()
	_xforms.clear()
	var box := AABB()
	var first := true
	for node in top.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		var xf := _xform_to(top, mi)
		_tris.append(mi.mesh.generate_triangle_mesh())
		_xforms.append(xf)
		var b := xf * mi.mesh.get_aabb()
		box = b if first else box.merge(b)
		first = false
	var x0 := box.position.x
	var x1 := box.end.x
	var z0 := box.position.z
	var z1 := box.end.z
	var top_y := box.end.y
	var floors := int(floor((top_y - 0.5) / STOREY))
	# the street wall: the commonest hit depth at mid-storey height
	var depths: Array[float] = []
	for f in range(1, floors):
		var x := x0 + 1.0
		while x < x1 - 1.0:
			var h := _ray(Vector3(x, f * STOREY + 1.4, z0 - 2.0), Vector3(0, 0, 1))
			if not h.is_empty():
				depths.append(snappedf((h["position"] as Vector3).z, 0.1))
			x += 0.5
	var wall_z := _mode(depths, z0)
	var back_depths: Array[float] = []
	for f in range(1, floors):
		var x := x0 + 1.0
		while x < x1 - 1.0:
			var h := _ray(Vector3(x, f * STOREY + 1.4, z1 + 2.0), Vector3(0, 0, -1))
			if not h.is_empty():
				back_depths.append(snappedf((h["position"] as Vector3).z, 0.1))
			x += 0.5
	var back_z := _mode(back_depths, z1)
	var wall: Array = []
	var balcony: Array = []
	var back: Array = []
	for f in range(1, floors):
		var y := f * STOREY
		var x := x0 + 1.2
		while x < x1 - 1.2:
			# under the window: 0.5 m over the storey's floor, and the wall flat for 0.9 m either side
			if _flat(x, y + 0.5, z0 - 2.0, 1.0, wall_z) and _flat(x, y + 1.6, z0 - 2.0, 1.0, wall_z):
				wall.append([snappedf(x, 0.01), snappedf(y + 0.5, 0.01), snappedf(wall_z, 0.01)])
			# a balcony: a slab that stands out from the wall, its floor found from above
			var front := _ray(Vector3(x, y + 0.6, z0 - 2.0), Vector3(0, 0, 1))
			if not front.is_empty():
				var fz: float = (front["position"] as Vector3).z
				if fz < wall_z - 0.8:
					var mid := (fz + wall_z) * 0.5
					var down := _ray(Vector3(x, y + 2.2, mid), Vector3(0, -1, 0))
					if not down.is_empty() and (down["normal"] as Vector3).y > 0.9:
						var fy: float = (down["position"] as Vector3).y
						if absf(fy - y) < 1.0 and _clear_up(x, fy + 0.05, mid, 1.6):
							balcony.append([snappedf(x, 0.01), snappedf(fy, 0.01), snappedf(mid, 0.01), snappedf(wall_z - fz, 0.01)])
			if _flat(x, y + 0.5, z1 + 2.0, -1.0, back_z) and _flat(x, y + 1.6, z1 + 2.0, -1.0, back_z):
				back.append([snappedf(x, 0.01), snappedf(y + 0.5, 0.01), snappedf(back_z, 0.01)])
			x += STEP_X
	var roof: Array = []
	var rx := x0 + 1.5
	while rx < x1 - 1.5:
		var rz := z0 + 1.5
		while rz < z1 - 1.5:
			var h := _ray(Vector3(rx, top_y + 2.0, rz), Vector3(0, -1, 0))
			if not h.is_empty() and (h["normal"] as Vector3).y > 0.97 and (h["position"] as Vector3).y > top_y - 3.0:
				var ok := true
				for o: Vector2 in [Vector2(1.0, 0.0), Vector2(-1.0, 0.0), Vector2(0.0, 1.0), Vector2(0.0, -1.0)]:
					var hh := _ray(Vector3(rx + o.x, top_y + 2.0, rz + o.y), Vector3(0, -1, 0))
					if hh.is_empty() or absf((hh["position"] as Vector3).y - (h["position"] as Vector3).y) > 0.05:
						ok = false
						break
				if ok:
					roof.append([snappedf(rx, 0.01), snappedf((h["position"] as Vector3).y, 0.01), snappedf(rz, 0.01)])
			rz += 2.5
		rx += 2.5
	var pipes: Array = []
	for cx: float in [x0 + 0.25, x1 - 0.25]:
		var h := _ray(Vector3(cx, STOREY * 1.5, z0 - 2.0), Vector3(0, 0, 1))
		if not h.is_empty():
			pipes.append([snappedf(cx, 0.01), snappedf((h["position"] as Vector3).z, 0.01), snappedf(top_y - 0.4, 0.01)])
	var ground: Array = []
	var gx := x0 + 0.8
	while gx < x1 - 0.8:
		var h := _ray(Vector3(gx, 1.0, z0 - 2.0), Vector3(0, 0, 1))
		if not h.is_empty():
			var gz: float = (h["position"] as Vector3).z
			# within 3 cm (under the decals' lift; review), at five heights
			var flat := true
			for gy: float in [1.0, 1.4, 1.8, 2.2, 2.6]:
				if not _flat(gx, gy, z0 - 2.0, 1.0, gz, 0.5, 0.03):
					flat = false
					break
			if flat:
				ground.append([snappedf(gx, 0.01), snappedf(gz, 0.01)])
		gx += 1.0
	var door: Array = []
	var cx0 := (x0 + x1) * 0.5
	if _flat(cx0, 2.6, z0 - 2.0, 1.0, wall_z) and _flat(cx0, 1.0, z0 - 2.0, 1.0, wall_z, 0.4):
		door = [snappedf(cx0, 0.01), 2.5, snappedf(wall_z, 0.01)]
	return {"min": [snappedf(x0, 0.01), 0.0, snappedf(z0, 0.01)], "max": [snappedf(x1, 0.01), snappedf(top_y, 0.01), snappedf(z1, 0.01)],
		"wall_z": snappedf(wall_z, 0.01), "back_z": snappedf(back_z, 0.01), "wall": wall, "balcony": balcony, "back": back, "roof": roof, "pipes": pipes, "door": door, "ground": ground}

## The wall at height y is at `want` (within 0.12 m) over `half` metres either side of x.
func _flat(x: float, y: float, from_z: float, dir: float, want: float, half: float = 0.9, tol: float = 0.12) -> bool:
	for dx: float in [-half, 0.0, half]:
		var h := _ray(Vector3(x + dx, y, from_z), Vector3(0, 0, dir))
		if h.is_empty() or absf((h["position"] as Vector3).z - want) > tol:
			return false
	return true

## Nothing over this spot for `up` metres (a balcony with room to stand things on).
func _clear_up(x: float, y: float, z: float, up: float) -> bool:
	var h := _ray(Vector3(x, y, z), Vector3(0, 1, 0))
	return h.is_empty() or (h["position"] as Vector3).y - y > up

func _ray(from: Vector3, dir: Vector3) -> Dictionary:
	var best := {}
	var best_d := INF
	for i in _tris.size():
		var inv := _xforms[i].affine_inverse()
		var r: Dictionary = _tris[i].intersect_ray(inv * from, (inv.basis * dir).normalized())
		if r.is_empty():
			continue
		var p: Vector3 = _xforms[i] * (r["position"] as Vector3)
		var d := from.distance_to(p)
		if d < best_d:
			best_d = d
			var n: Vector3 = (_xforms[i].basis * (r["normal"] as Vector3)).normalized()
			if n.dot(dir) > 0.0:
				n = -n
			best = {"position": p, "normal": n}
	return best

func _xform_to(top: Node3D, n: Node3D) -> Transform3D:
	var xf := Transform3D.IDENTITY
	var cur: Node = n
	while cur != null and cur != top:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf

func _mode(vals: Array[float], fallback: float) -> float:
	if vals.is_empty():
		return fallback
	var count := {}
	for v in vals:
		count[v] = int(count.get(v, 0)) + 1
	var best := fallback
	var bn := 0
	for v: float in count:
		if int(count[v]) > bn:
			bn = int(count[v])
			best = v
	return best

## One line per model, so the file stays readable and small.
func _compact(out: Dictionary) -> String:
	var lines: PackedStringArray = []
	for k: String in out:
		lines.append(' "%s": %s' % [k, JSON.stringify(out[k])])
	return "{\n" + ",\n".join(lines) + "\n}\n"
