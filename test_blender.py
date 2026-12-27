import bpy
import types
import sys
import zipfile
from pathlib import Path

archive = Path(__file__).parent / "dist/universal_position_tools.zip"
module = types.ModuleType("upt")
module.__path__ = [str(archive)]
module.__package__ = "upt"
sys.modules["upt"] = module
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
settings = ctx.scene.upt_settings
settings.keep_relative = True
assert ops.upt_drop_to_ground() == {"FINISHED"}
assert [o.location.z for o in objects] == [5,1,9]
ops.upt_place_top()
assert [o.location.z for o in objects] == [-5,-9,-1]
settings.keep_relative = False
ops.upt_drop_to_ground()
assert all(o.location.z == 1 for o in objects)
objects[0].location.z = 7
ops.upt_place_top()
assert all(o.location.z == -1 for o in objects)
ops.delete()
bpy.ops.mesh.primitive_cube_add(location=(0,0,4))
target = ctx.object
ops.upt_drop_to_ground()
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
        assert ops.upt_contact() == {"FINISHED"}
        assert source.location[k] == sign*2 and target.location.length == 0
source.location = (6,0,-8)
assert ops.upt_contact() == {"FINISHED"}
assert tuple(source.location) == (6,0,-2)
settings.contact_x = True
source.location = (6,0,-8)
ops.upt_contact()
assert tuple(source.location) == (2,0,-2)
settings.contact_z = False
target.rotation_euler.z = 1.57079632679
source.location = (0,7,0)
ops.upt_contact()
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
assert ops.upt_contact() == {"FINISHED"}
assert abs(ball.location.z-0.5)<1e-5, ball.location
bowl.select_set(False)
ctx.view_layer.objects.active = ball
ball.location.z = 8
assert ops.upt_axis_collision() == {"FINISHED"}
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
assert ops.upt_contact() == {"FINISHED"}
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
        assert ops.upt_axis_collision() == {"FINISHED"}
        assert mover.location[k] == -2*sign
        assert ops.upt_axis_collision() == {"FINISHED"}
        assert mover.location[k] == -2*sign
        mover.location[k] = 6*sign
        assert ops.upt_axis_collision() == {"CANCELLED"}
        assert mover.location[k] == 6*sign
settings.collision_direction = "+X"
settings.collision_space = "LOCAL"
mover.rotation_euler.z = 1.57079632679
mover.location = (0,-8,0)
assert ops.upt_axis_collision() == {"FINISHED"}
assert abs(mover.location.y+2)<1e-5
settings.collision_space = "GLOBAL"
settings.collision_direction = "-Z"
mover.location = (0,0,12)
near = cube(z=4)
hidden = cube(z=7)
hidden.hide_set(True)
miss = cube(x=10,z=8)
mover.select_set(True)
assert ops.upt_axis_collision() == {"FINISHED"}
assert abs(mover.location.z-6)<1e-5 and miss.location.z == 8
print("PASS: axis collision, bowl, six directions, stationary, behind, local, nearest, hidden, multi")
import math
from mathutils import Vector
ops.select_all(action="SELECT")
ops.delete()
a = cube()
b = cube(x=4)
a.select_set(True)
ctx.view_layer.objects.active = a
opt = ctx.scene.upt_options

def run(op, index=0, sign=1):
    assert ops.upt_action(action=op,index=index,sign=sign)=={'FINISHED'},op
    ctx.view_layer.update()

def check(obj,xyz):
    assert (obj.matrix_world.translation-Vector(xyz)).length<1e-4,(obj.location,xyz)

run('SAVE')
opt.step = .5
run('MOVE',2,-1)
check(b,(4,0,-.5))
run('RESTORE')
opt.pivot = 'CENTER'
opt.angle = math.pi/2
run('ROTATE',2)
check(a,(2,-2,0))
opt.space = 'LOCAL'
run('MOVE')
check(a,(2,-1.5,0))
run('RESTORE')
opt.factor = 2
run('SCALE')
check(b,(6,0,0))
run('RESTORE')
opt.size = 5
run('SIZE')
assert abs(a.dimensions.z-5)<1e-5
run('RESTORE')
units = ctx.scene.unit_settings
assert opt.size_unit == 'SCENE'
for scale in (1.0, 0.01):
    units.system = 'METRIC'
    units.scale_length = scale
    opt.size_unit = 'MM'
    opt.display_size = 304.8
    for key, value in [('CM',30.48), ('DM',3.048), ('M',.3048), ('KM',.0003048),
                       ('IN',12), ('FT',1), ('YD',1/3), ('MI',1/5280)]:
        opt.size_unit = key
        assert math.isclose(opt.display_size,value,rel_tol=1e-5)
    opt.size_unit = 'FT'
    opt.display_size = 2
    opt.proportional = False
    run('SIZE',1)
    assert math.isclose(a.dimensions.y, .6096/scale,rel_tol=1e-5)
    assert abs(a.dimensions.x-2)<1e-5
    run('RESTORE')
    assert units.system == 'METRIC' and math.isclose(units.scale_length,scale,rel_tol=1e-6)
units.system = 'IMPERIAL'
opt.size_unit = 'CM'
opt.display_size = 5
opt.proportional = True
run('SIZE',2)
assert all(abs(v-5)<1e-5 for v in a.dimensions)
run('RESTORE')
units.scale_length = 1
units.system = 'METRIC'
opt.size_unit = 'SCENE'
print('PASS: 9 custom units, scene scale, imperial, proportional and single axis')
run('SWAP')
check(a,(4,0,0))
run('RESTORE')
opt.anchor = 'BOTTOM'
opt.point = (1,2,3)
run('CUSTOM')
check(a,(-1,2,4))
run('TO_CURSOR')
assert (ctx.scene.cursor.location-Vector((1,2,3))).length<1e-5
run('RESTORE')
opt.group = False
run('CURSOR')
check(b,(1,2,4))
run('ZERO')
check(a,(0,0,1))
run('RESTORE')
a.scale.x=3
ctx.view_layer.update()
run('MATCH_SIZE')
assert abs(b.dimensions.x-6)<1e-5
run('MATCH_ROT')
run('MATCH_SCALE')
run('MATCH_POS')
check(b,(0,0,0))
run('RESTORE')
run('ARRANGE')
check(b,(2,0,0))
opt.mode='GRID'
opt.axis='Z'
opt.columns=1
run('ARRANGE')
check(b,(0,2,0))
opt.mode='RING'
run('ARRANGE')
check(a,(4,2,3))
check(b,(-2,2,3))
run('RESTORE')
opt.spin=(.1,.2,.3)
opt.variation=30
run('RANDOM')
sample=b.matrix_world.copy()
run('RESTORE')
run('RANDOM')
assert b.matrix_world==sample
opt.from_record = True
opt.seed = 2
run('RANDOM')
assert b.matrix_world != sample
opt.seed = 1
run('RANDOM')
assert b.matrix_world == sample
assert not opt.random_seed and opt.seed == 1
opt.random_seed = True
for _ in range(12):
    previous = opt.seed
    run('RANDOM')
    assert 0 <= opt.seed < 2**31 and opt.seed != previous
last = opt.seed
sample = b.matrix_world.copy()
run('SNAP')
assert opt.seed == last
opt.random_seed = False
run('RANDOM')
assert opt.seed == last and b.matrix_world == sample
print('PASS: automatic seed changes, fixed seed replay')
print('PASS: steps, pivots, sizes, match, swap, anchors, cursor, layout, random, restore')
ops.select_all(action='SELECT')
ops.delete()
target = cube()
target.scale = (3,3,3)
left, right = cube(x=-9), cube(x=9)
ops.select_all(action='SELECT')
ctx.view_layer.objects.active = target
settings.align_space = 'GLOBAL'
settings.align_x, settings.align_y, settings.align_z = True, False, False
for action, expected in [(ops.upt_touch_align,4), (ops.upt_inner_align,2)]:
    left.location.x, right.location.x = -9, 9
    for side in [1,-1,1]:
        assert action() == {'FINISHED'}
        check(left,(-side*expected,0,0))
        check(right,(side*expected,0,0))
        check(target,(0,0,0))
right.select_set(False)
left.scale.x = 5
left.location.x = 12
for expected in [-2,2,-2]:
    ops.upt_inner_align()
    check(left,(expected,0,0))
left.scale.x = 3
ops.upt_inner_align()
ops.upt_inner_align()
check(left,(0,0,0))
settings.align_space = 'LOCAL'
settings.align_z = True
left.scale.x = 1
target.rotation_euler.z = math.pi/2
for action, distance in [(ops.upt_touch_align,4),(ops.upt_inner_align,2)]:
    left.location = (0,10,-8)
    for side in [1,-1,1]:
        action()
        check(left,(0,side*distance,-side*distance))
        check(target,(0,0,0))
print('PASS: alternating ends, multiple objects, equal and oversized sources, local multi-axis')
module.unregister()
