import bpy
import types
import sys
import zipfile
from pathlib import Path

archive = Path(__file__).parent / "dist/drop_ground_align_tools.zip"
module = types.ModuleType("dga")
module.__path__ = [str(archive)]
module.__package__ = "dga"
sys.modules["dga"] = module
with zipfile.ZipFile(archive) as z:
    exec(z.read("__init__.py"), module.__dict__)
module.register()
ops = bpy.ops.object
ctx = bpy.context
ops.select_all(action="SELECT")
ops.delete()
objects = []
for z in [7, 3, 11]:
    bpy.ops.mesh.primitive_cube_add(location=(0,0,z))
    objects.append(ctx.object)
for o in objects:
    o.select_set(True)
settings = ctx.scene.dga_settings
settings.keep_relative = True
assert ops.dga_drop_to_ground() == {"FINISHED"}
assert [o.location.z for o in objects] == [5,1,9]
ops.dga_place_top()
assert [o.location.z for o in objects] == [-5,-9,-1]
settings.keep_relative = False
ops.dga_drop_to_ground()
assert all(o.location.z == 1 for o in objects)
objects[0].location.z = 7
ops.dga_place_top()
assert all(o.location.z == -1 for o in objects)
ops.delete()
bpy.ops.mesh.primitive_cube_add(location=(0,0,4))
target = ctx.object
ops.dga_drop_to_ground()
assert target.location.z == 1
target.location.z = 0
bpy.ops.mesh.primitive_cube_add()
source = ctx.object
target.select_set(True)
ctx.view_layer.objects.active = target
for k, axis in enumerate("XYZ"):
    settings.contact_x, settings.contact_y, settings.contact_z = [k == i for i in range(3)]
    for sign in [-1,1]:
        source.location = (0,0,0)
        source.location[k] = sign*5
        assert ops.dga_contact() == {"FINISHED"}
        assert source.location[k] == sign*2 and target.location.length == 0
source.location = (6,0,-8)
assert ops.dga_contact() == {"FINISHED"}
assert tuple(source.location) == (6,0,-2)
settings.contact_x = True
source.location = (6,0,-8)
ops.dga_contact()
assert tuple(source.location) == (2,0,-2)
settings.contact_z = False
target.rotation_euler.z = 1.57079632679
source.location = (0,7,0)
ops.dga_contact()
assert abs(source.location.y-2)<1e-5 and abs(source.location.x)<1e-5
settings.contact_x = False
settings.contact_z = True
ops.delete()
mesh = bpy.data.meshes.new("Bowl")
verts = [(x*r,y*r,h) for r,h in [(1,0),(3,3)] for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
mesh.from_pydata(verts, [], [(0,1,2,3)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)])
bowl = bpy.data.objects.new("Bowl",mesh)
ctx.collection.objects.link(bowl)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5,location=(0,0,8))
ball = ctx.object
bowl.select_set(True)
ctx.view_layer.objects.active = bowl
assert ops.dga_contact() == {"FINISHED"}
assert abs(ball.location.z-0.5)<1e-5, ball.location
bowl.select_set(False)
ctx.view_layer.objects.active = ball
ball.location.z = 8
assert ops.dga_axis_collision() == {"FINISHED"}
assert abs(ball.location.z-0.5)<1e-5
bowl.select_set(True)
print("PASS: group, single, XYZ +/-, miss, bowl")
ops.delete()
for z in [0, -6, 4, 9]:
    bpy.ops.mesh.primitive_cube_add(location=(0,0,z))
    if z == 0:
        target = ctx.object
ops.select_all(action="SELECT")
ctx.view_layer.objects.active = target
assert ops.dga_contact() == {"FINISHED"}
assert sorted(o.location.z for o in ctx.selected_objects) == [-2,0,2,2]
assert target.location.z == 0
print("PASS: independent contact, local axes, multi-axis, placement modes")
ops.delete()

def cube(x=0, y=0, z=0):
    bpy.ops.mesh.primitive_cube_add(location=(x,y,z))
    return ctx.object

obstacle = cube()
mover = cube()
for k, axis in enumerate("XYZ"):
    for sign in (-1, 1):
        mover.location = (0,0,0)
        mover.location[k] = -6 * sign
        settings.collision_direction = ("+" if sign > 0 else "-") + axis
        assert ops.dga_axis_collision() == {"FINISHED"}
        assert mover.location[k] == -2*sign
        assert ops.dga_axis_collision() == {"FINISHED"}
        assert mover.location[k] == -2*sign
        mover.location[k] = 6*sign
        assert ops.dga_axis_collision() == {"CANCELLED"}
        assert mover.location[k] == 6*sign
settings.collision_direction = "+X"
settings.collision_space = "LOCAL"
mover.rotation_euler.z = 1.57079632679
mover.location = (0,-8,0)
assert ops.dga_axis_collision() == {"FINISHED"}
assert abs(mover.location.y+2)<1e-5
settings.collision_space = "GLOBAL"
settings.collision_direction = "-Z"
mover.location = (0,0,12)
near = cube(z=4)
hidden = cube(z=7)
hidden.hide_set(True)
miss = cube(x=10,z=8)
mover.select_set(True)
assert ops.dga_axis_collision() == {"FINISHED"}
assert abs(mover.location.z-6)<1e-5 and miss.location.z == 8
print("PASS: axis collision, bowl, six directions, stationary, behind, local, nearest, hidden, multi")
module.unregister()

