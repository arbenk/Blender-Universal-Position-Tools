import math
import random

import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty,
                       IntProperty, PointerProperty, StringProperty)
from mathutils import Matrix, Vector


PAGES = [('PLACE','放置','落地、紧贴、碰撞、外贴合与内码齐'), ('ALIGN','对齐','对齐与分散'),
         ('STEP','变换','步进与匹配'), ('LOCATE','定位','锚点、游标与位置记录'),
         ('LAYOUT','排列','直线、网格、圆弧'), ('RANDOM','随机','可复现的随机变换')]
AXES = [(a,a,a) for a in 'XYZ']


# Store one length in Blender units. Changing the display unit never rewrites it.
LENGTH_UNITS = {
    'MM': ('毫米 (mm)', 0.001),
    'CM': ('厘米 (cm)', 0.01),
    'DM': ('分米 (dm)', 0.1),
    'M': ('米 (m)', 1.0),
    'KM': ('千米 (km)', 1000.0),
    'IN': ('英寸 (in)', 0.0254),
    'FT': ('英尺 (ft)', 0.3048),
    'YD': ('码 (yd)', 0.9144),
    'MI': ('英里 (mi)', 1609.344),
}


def units_per_bu(options):
    scene_units = options.id_data.unit_settings
    scale = scene_units.scale_length if scene_units.system != 'NONE' else 1.0
    return scale / LENGTH_UNITS.get(options.size_unit, ('', 1.0))[1]


def read_length(options):
    return options.size * units_per_bu(options)


def write_length(options, value):
    options.size = value / units_per_bu(options)


class UPT_Options(bpy.types.PropertyGroup):
    page: EnumProperty(items=PAGES)
    space: EnumProperty(items=[('WORLD','世界','世界轴'), ('LOCAL','局部','移动用自身轴，整体旋转用激活物体轴')])
    pivot: EnumProperty(name='支点', items=[('SELF','各自原点',''), ('CENTER','选区中心','原点平均值'),
        ('ACTIVE','激活物体',''), ('CURSOR','3D 游标','')])
    step: FloatProperty(name='步长', subtype='DISTANCE', default=.1, min=0)
    angle: FloatProperty(name='角度', subtype='ANGLE', default=math.pi/12, min=0)
    factor: FloatProperty(name='倍率', default=1.1, min=1.001)
    size: FloatProperty(name='指定长度', subtype='DISTANCE', default=1, min=1e-12)
    size_unit: EnumProperty(name='长度单位', description='只影响指定尺寸，不修改场景单位',
        items=[('SCENE', '跟随场景', '按 Blender 场景单位显示和输入')] +
              [(key, label, label) for key, (label, _) in LENGTH_UNITS.items()],
        default='SCENE')
    display_size: FloatProperty(name='指定长度', precision=6, min=0,
                                get=read_length, set=write_length)
    proportional: BoolProperty(name='等比缩放', default=True)
    anchor: EnumProperty(name='定位点', items=[('ORIGIN','原点',''), ('CENTER','包围盒中心',''),
        ('BOTTOM','底面中心','世界最低点高度'), ('TOP','顶面中心','世界最高点高度')])
    group: BoolProperty(name='保持相对位置',default=True)
    point: FloatVectorProperty(name='世界坐标',subtype='TRANSLATION')
    mode: EnumProperty(items=[('LINE','直线',''),('GRID','网格',''),('RING','圆弧','')])
    axis: EnumProperty(name='轴向',items=AXES)
    columns: IntProperty(name='每行数量',default=4,min=1)
    spacing: FloatProperty(name='间距',default=2, subtype='DISTANCE')
    rows: FloatProperty(name='行距',default=2, subtype='DISTANCE')
    radius: FloatProperty(name='半径',default=3,min=0, subtype='DISTANCE')
    arc: FloatProperty(name='圆心角',subtype='ANGLE',default=math.tau,min=-math.tau,max=math.tau)
    start: FloatProperty(name='起始角',subtype='ANGLE')
    reverse: BoolProperty(name='反向排序')
    from_record: BoolProperty(name="从记录重新随机", description="每次从已记录的变换开始，避免累积偏移")
    random_seed: BoolProperty(name="随机种子", default=False,
        description="每次点击随机变换时自动更换种子，取消勾选可固定当前种子")
    seed: IntProperty(name='种子',default=1,min=0)
    jitter: FloatVectorProperty(name='位置',default=(1,1,0),min=0,subtype='TRANSLATION')
    spin: FloatVectorProperty(name='旋转',default=(0,0,0),min=0,subtype='EULER')
    variation: FloatProperty(name='等比缩放 ±',subtype='PERCENTAGE',min=0,max=99,default=0)


class UPT_Record(bpy.types.PropertyGroup):
    saved: BoolProperty()
    values: FloatVectorProperty(size=16)


def anchor(obj, mode, graph):
    if mode == 'ORIGIN':
        return obj.matrix_world.translation
    ev = obj.evaluated_get(graph)
    if not ev.bound_box or all(c == -1 for v in ev.bound_box for c in v):
        return obj.matrix_world.translation
    pts = [ev.matrix_world @ Vector(v) for v in ev.bound_box]
    low = Vector(tuple(map(min,zip(*pts))))
    high = Vector(tuple(map(max,zip(*pts))))
    center = (low+high)/2
    if mode in {'TOP','BOTTOM'}:
        center.z = high.z if mode == 'TOP' else low.z
    return center


def depth(obj):
    n = 0
    while obj.parent:
        obj = obj.parent
        n += 1
    return n


def around(center, matrix):
    return Matrix.Translation(center) @ matrix @ Matrix.Translation(-center)


def axes_for(k):
    basis = Matrix.Identity(3)
    return basis[k].copy(), basis[(k+1)%3].copy()


class OBJECT_OT_upt_action(bpy.types.Operator):
    bl_idname = 'object.upt_action'
    bl_label = '万能位置工具'
    bl_options = {'REGISTER','UNDO'}
    action: StringProperty(options={'HIDDEN'})
    index: IntProperty(default=0,options={'HIDDEN'})
    sign: IntProperty(default=1,options={'HIDDEN'})

    @classmethod
    def poll(cls,context):
        return context.mode == 'OBJECT' and bool(context.selected_objects)

    def execute(self,context):
        s = context.scene.upt_options
        op, k = self.action, self.index
        objects = sorted(context.selected_objects,key=lambda o:o.name,reverse=s.reverse and op=='ARRANGE')
        active = context.active_object
        cursor = context.scene.cursor
        graph = context.evaluated_depsgraph_get()
        old = {o:o.matrix_world.copy() for o in objects}
        result = {}
        mean = sum((m.translation for m in old.values()),Vector())/len(objects)
        unit = Matrix.Identity(3)[k].copy()

        def warn(msg):
            self.report({'WARNING'},msg)
            return {'CANCELLED'}

        if op == 'RANDOM' and s.from_record:
            if any(not o.upt_record.saved for o in objects):
                return warn('请先为所有选中物体记录变换')
            for obj in objects:
                data = obj.upt_record.values
                old[obj] = Matrix([data[j:j+4] for j in range(0,16,4)])
        if op == 'RANDOM':
            if s.random_seed:
                # 从非零偏移中抽取，确保新种子与上一次不同。
                s.seed = (s.seed + random.randrange(1, 2**31)) % (2**31)
            rng = random.Random(s.seed)
        if op == 'SAVE':
            for o,m in old.items():
                o.upt_record.values = [v for row in m for v in row]
                o.upt_record.saved = True
            self.report({'INFO'},f'已记录 {len(objects)} 个物体的世界变换')
            return {'FINISHED'}
        if op == 'SWAP' and len(objects)!=2:
            return warn('请恰好选择两个物体')
        if op.startswith('MATCH') and (active not in old or len(objects)<2):
            return warn('请最后选择一个参照物体')
        if op in {'ROTATE','SCALE'} and s.pivot=='ACTIVE' and active not in old:
            return warn('请选中激活物体')
        if op in {'CURSOR','CUSTOM','ZERO','PICK','TO_CURSOR'}:
            anchors = {o:anchor(o,s.anchor,graph) for o in objects}
            center = sum(anchors.values(),Vector())/len(objects)
            if op == 'PICK':
                s.point = anchors.get(active,center)
                return {'FINISHED'}
            if op == 'TO_CURSOR':
                cursor.location = center
                return {'FINISHED'}
            dest = {'CURSOR':cursor.location,'ZERO':Vector(),'CUSTOM':Vector(s.point)}[op]
        if op == 'ARRANGE':
            axis = 'XYZ'.index(s.axis)
            u,v = axes_for(axis if s.mode=='LINE' else (axis+1)%3)
            base = old.get(active,old[objects[0]]).translation
            if active in objects:
                objects.remove(active)
                objects.insert(0,active)
        for i,o in enumerate(objects):
            m = old[o].copy()
            pos,rot,scale = m.decompose()
            if op == 'RESTORE':
                if not o.upt_record.saved:
                    continue
                data = o.upt_record.values
                m = Matrix([data[j:j+4] for j in range(0,16,4)])
            elif op == 'MOVE':
                direction = rot @ unit if s.space=='LOCAL' else unit
                m.translation += direction * (s.step*self.sign)
            elif op in {'ROTATE','SCALE'}:
                pivot = {'SELF':pos,'CENTER':mean,'CURSOR':cursor.location,
                         'ACTIVE':old.get(active,m).translation}[s.pivot]
                if op == 'ROTATE':
                    ref = rot if s.pivot=='SELF' else old.get(active,m).to_quaternion()
                    direction = ref @ unit if s.space=='LOCAL' else unit
                    transform = Matrix.Rotation(s.angle*self.sign,4,direction)
                else:
                    transform = Matrix.Scale(s.factor**self.sign,4)
                m = around(pivot,transform) @ m
            elif op == 'SIZE':
                if o.dimensions[k] <= 1e-9:
                    continue
                ratio = s.size/o.dimensions[k]
                for j in range(3):
                    if s.proportional or j==k:
                        m.col[j] *= ratio
            elif op.startswith('MATCH'):
                if o == active:
                    continue
                p,r,t = old[active].decompose()
                if op == 'MATCH_SIZE':
                    for j in range(3):
                        if o.dimensions[j]>1e-9:
                            m.col[j] *= active.dimensions[j]/o.dimensions[j]
                else:
                    m = Matrix.LocRotScale(p if op=='MATCH_POS' else pos,
                        r if op=='MATCH_ROT' else rot,t if op=='MATCH_SCALE' else scale)
            elif op == 'SWAP':
                m.translation = old[objects[1-i]].translation
            elif op in {'CURSOR','ZERO','CUSTOM'}:
                m.translation += dest - (center if s.group else anchors[o])
            elif op == 'SNAP':
                if s.step<=0:
                    return warn('网格步长必须大于零')
                m.translation = Vector(tuple(round(c/s.step)*s.step for c in pos))
            elif op == 'ARRANGE':
                if s.mode=='RING':
                    steps = len(objects) if math.isclose(abs(s.arc),math.tau,abs_tol=1e-5) else max(1,len(objects)-1)
                    a = s.start+i*s.arc/steps
                    m.translation = cursor.location+s.radius*(math.cos(a)*u+math.sin(a)*v)
                else:
                    row,col = divmod(i,s.columns) if s.mode=='GRID' else (0,i)
                    m.translation = base + u*(col*s.spacing)+v*(row*s.rows)
            elif op == 'RANDOM':
                pos += Vector(tuple(rng.uniform(-x,x) for x in s.jitter))
                for j,x in enumerate(s.spin):
                    rot = Matrix.Rotation(rng.uniform(-x,x),3,'XYZ'[j]).to_quaternion() @ rot
                scale *= 1+rng.uniform(-s.variation,s.variation)/100
                m = Matrix.LocRotScale(pos,rot,scale)
            else:
                return warn('未知操作')
            result[o] = m

        if not result:
            return warn('没有可用记录或该轴尺寸为零')
        for o in sorted(result,key=depth):
            if o.parent:
                context.view_layer.update()
            o.matrix_world = result[o]
        return {'FINISHED'}


def button(row, label, action, index=0, sign=1):
    op = row.operator('object.upt_action', text=label)
    op.action, op.index, op.sign = action, index, sign


def draw_tabs(layout, context):
    s = context.scene.upt_options
    for group in (PAGES[:3], PAGES[3:]):
        row = layout.row(align=True)
        row.scale_y = 1.2
        for key,label,_ in group:
            row.prop_enum(s,'page',key,text=label)
    layout.separator()


def draw_section(layout, context, page):
    s = context.scene.upt_options
    if page == 'STEP':
        layout.row(align=True).prop(s,'space',expand=True)
        for field,action,label in [('step','MOVE','移动'),('angle','ROTATE','旋转')]:
            box = layout.box()
            if action=='ROTATE':
                box.prop(s,'pivot')
            box.prop(s,field,text=label)
            row = box.row(align=True)
            for i,axis in enumerate('XYZ'):
                button(row,'−'+axis,action,i,-1)
                button(row,'+'+axis,action,i)
        box.prop(s,'factor')
        row = box.row(align=True)
        button(row,'缩小','SCALE',sign=-1)
        button(row,'放大','SCALE')
        box = layout.box()
        box.label(text='指定物体尺寸')
        box.prop(s,'size_unit',text='单位')
        box.prop(s,'size' if s.size_unit == 'SCENE' else 'display_size')
        box.prop(s,'proportional')
        row = box.row(align=True)
        for i,a in enumerate('XYZ'):
            button(row,a,'SIZE',i)
        box = layout.box()
        box.label(text='匹配激活物体')
        row = box.row(align=True)
        for key,label in [('POS','位置'),('ROT','旋转'),('SCALE','缩放'),('SIZE','尺寸')]:
            button(row,label,'MATCH_'+key)
    elif page == 'LOCATE':
        box = layout.box()
        box.prop(s,'anchor')
        box.prop(s,'group')
        if s.group:
            box.label(text='以各定位点的平均值为基准')
        row = box.row(align=True)
        button(row,'到世界原点','ZERO')
        button(row,'到游标','CURSOR')
        button(box,'游标到定位点均值','TO_CURSOR')
        box.prop(s,'point')
        row = box.row(align=True)
        button(row,'读取激活点','PICK')
        button(row,'移到坐标','CUSTOM')
        box = layout.box()
        button(box,'交换两个物体的位置','SWAP')
        box.prop(s,'step',text='网格步长')
        button(box,'原点吸附到世界网格','SNAP')
        if len(context.selected_objects)==2:
            a,b = context.selected_objects
            d = (a.matrix_world.translation-b.matrix_world.translation).length
            box.label(text=f'原点距离  {d:.5g} BU')
    elif page == 'LAYOUT':
        layout.row(align=True).prop(s,'mode',expand=True)
        box = layout.box()
        box.prop(s,'axis',text='方向' if s.mode=='LINE' else '平面法线')
        if s.mode=='RING':
            box.label(text='以 3D 游标为圆心')
            for prop in ('radius','start','arc'):
                box.prop(s,prop)
        else:
            box.label(text='从激活物体原点开始')
            box.prop(s,'spacing')
            if s.mode=='GRID':
                box.prop(s,'columns')
                box.prop(s,'rows')
        box.prop(s,'reverse',text='其余物体按名称倒序')
        button(box,'排列选中物体','ARRANGE')
    elif page == 'RANDOM':
        box = layout.box()
        box.label(text='世界轴偏移范围（±）')
        for prop in ('jitter','spin','variation','random_seed','seed'):
            box.prop(s,prop)
        box.prop(s,'from_record')
        if not s.from_record:
            box.label(text='每次基于当前位置叠加')
        button(box,'随机变换','RANDOM')


def draw_records(layout, context):
    box = layout.box()
    n = sum(o.upt_record.saved for o in context.selected_objects)
    box.label(text=f'选中 {len(context.selected_objects)} 个 · 已记录 {n} 个')
    row = box.row(align=True)
    button(row,'记录变换','SAVE')
    sub = row.row(align=True)
    sub.enabled = n>0
    button(sub,'恢复变换','RESTORE')



def register():
    for cls in (UPT_Options,UPT_Record,OBJECT_OT_upt_action):
        bpy.utils.register_class(cls)
    bpy.types.Scene.upt_options = PointerProperty(type=UPT_Options)
    bpy.types.Object.upt_record = PointerProperty(type=UPT_Record)


def unregister():
    del bpy.types.Object.upt_record
    del bpy.types.Scene.upt_options
    for cls in (OBJECT_OT_upt_action,UPT_Record,UPT_Options):
        bpy.utils.unregister_class(cls)
