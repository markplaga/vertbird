"""VertiBird tethered helicopter playset, modelled in Blender (bpy) and exported as vertibird.glb.

Run:  python build_vertibird.py  [out.glb]  [preview.png]
Units are metres. Blender axes: X = radial (out from the base along the arm), Y = forward
(the direction the copter flies round the circle), Z = up. glTF export turns this into Y-up.

Named nodes the simulator drives:
  VB_Turret       yaw about Z (the free-spinning turret on the base)
  VB_ArmPivot     elevation about Y (the 21-inch arm hinged inside the turret)
  VB_Heli         pitch about X (the pitch rod twists the copter about the arm)
  VB_Rotor        spins about Z     VB_TailRotor  spins about X
  VB_Hook         swings from the belly (the Skyhook)
  VB_LeverThrottle / VB_LeverPitch  tilt about X on the control unit
Materials whose names start with Set_ are recoloured per playset by the page.
"""
import bpy, bmesh, math, sys
from mathutils import Vector, Matrix

ARM_L = 0.5334          # 21 in
PIVOT_H = 0.150         # hinge height inside the turret
ROTOR_R = 0.152         # 12 in rotor
OUT = sys.argv[-2] if len(sys.argv) > 2 and sys.argv[-2].endswith('.glb') else '/tmp/vertibird.glb'
PNG = sys.argv[-1] if sys.argv[-1].endswith('.png') else None

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection

# ------------------------------------------------------------------ materials
MATS = {}
def mat(name, rgb, rough=0.38, metal=0.0, alpha=1.0, clear=0.0, trans=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if clear: b.inputs['Coat Weight'].default_value = clear
    if trans: b.inputs['Transmission Weight'].default_value = trans
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
    MATS[name] = m
    return m

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

M = dict(
    body=mat('Set_Body', srgb('#1d4fb8'), 0.32, clear=0.4),
    trim=mat('Set_Trim', srgb('#f2f0ea'), 0.34, clear=0.3),
    accent=mat('Set_Accent', srgb('#e8b213'), 0.36),
    canopy=mat('Canopy', srgb('#9fc6d8'), 0.05, alpha=0.38, trans=0.6),
    blade=mat('Set_Blade', srgb('#e8202a'), 0.42),
    rubber=mat('RubberTip', srgb('#151515'), 0.85),
    black=mat('BlackPlastic', srgb('#1a1a1c'), 0.5),
    grey=mat('GreyPlastic', srgb('#8a8d92'), 0.45),
    chrome=mat('Chrome', srgb('#d8dadd'), 0.18, metal=1.0),
    steel=mat('SteelRod', srgb('#b9bcc0'), 0.3, metal=1.0),
    base=mat('Set_Base', srgb('#f0c419'), 0.4, clear=0.25),
    baseDeck=mat('Set_BaseDeck', srgb('#25262a'), 0.55),
    turret=mat('Set_Turret', srgb('#d9dadc'), 0.3, clear=0.4),
    ctrl=mat('Set_Control', srgb('#2a2b2f'), 0.5),
    knobT=mat('KnobThrottle', srgb('#d42a20'), 0.35),
    knobP=mat('KnobPitch', srgb('#f0f0ea'), 0.35),
    conduit=mat('Conduit', srgb('#1c1c1e'), 0.6),
    decal=mat('Decal', srgb('#ffffff'), 0.5),
    card=mat('Cardboard', srgb('#c9a676'), 0.9),
    cardTop=mat('CardPlatformTop', srgb('#ffffff'), 0.85),
    cardPrint=mat('CardPrint', srgb('#ffffff'), 0.85),
    car=mat('CarBody', srgb('#2d2d30'), 0.3, clear=0.6),
    carWhite=mat('CarWhite', srgb('#f4f2ec'), 0.3, clear=0.5),
    tire=mat('Tire', srgb('#111111'), 0.9),
    red=mat('RedPlastic', srgb('#d6261c'), 0.38),
    orange=mat('OrangePlastic', srgb('#ff6a14'), 0.4),
    yellow=mat('YellowPlastic', srgb('#f6c616'), 0.4),
    white=mat('WhitePlastic', srgb('#f3f1ec'), 0.35),
    silver=mat('SilverPlastic', srgb('#c4c7cc'), 0.25, metal=0.6),
    olive=mat('OlivePlastic', srgb('#5d6b3a'), 0.5),
    wood=mat('CrateWood', srgb('#a47a44'), 0.7),
    battery=mat('Battery', srgb('#2a2a2a'), 0.4, metal=0.3),
    batteryCap=mat('BatteryCap', srgb('#c89b2c'), 0.3, metal=0.8),
)

# ------------------------------------------------------------------ helpers
def link(o):
    col.objects.link(o) if o.name not in col.objects else None
    return o

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.02
    link(o)
    if parent: o.parent = parent
    bpy.context.view_layer.update()
    o.matrix_world = Matrix.Translation(loc)
    return o

def finish(o, name, m, parent=None, smooth=False, bevel=0.0, subsurf=0):
    o.name = name; o.data.name = name
    o.data.materials.clear(); o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    if bevel:
        bm = o.modifiers.new('bev', 'BEVEL'); bm.width = bevel; bm.segments = 3; bm.limit_method = 'ANGLE'
    if subsurf:
        sm = o.modifiers.new('sub', 'SUBSURF'); sm.levels = subsurf; sm.render_levels = subsurf
    if parent:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_world = mw
    return o

def box(name, size, loc, m, parent=None, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object; o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, m, parent, bevel=bevel)

def cyl(name, r, depth, loc, m, parent=None, rot=(0, 0, 0), verts=32, r2=None, smooth=True, bevel=0.0):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.active_object
    finish(o, name, m, parent, bevel=bevel)
    if smooth:
        for p in o.data.polygons: p.use_smooth = abs(p.normal.z) < 0.9
    return o

def sphere(name, r, loc, m, parent=None, scale=(1, 1, 1), seg=40, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=rings)
    o = bpy.context.active_object; o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, m, parent, smooth=True)

def torus(name, R, r, loc, m, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot, major_segments=40, minor_segments=12)
    o = bpy.context.active_object
    return finish(o, name, m, parent, smooth=True)

def tube(name, pts, r, m, parent=None, res=10):
    """A plastic tube or wire along a smooth curve through pts."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = r; cu.bevel_resolution = 4; cu.resolution_u = res; cu.use_fill_caps = True
    sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    sp.use_endpoint_u = True; sp.order_u = min(4, len(pts))
    o = bpy.data.objects.new(name, cu); link(o)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o = bpy.context.active_object
    return finish(o, name, m, parent, smooth=True)

def plane(name, w, h, loc, rot, m, parent=None):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object; o.scale = (w, h, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, m, parent)

def deselect():
    for o in bpy.context.selected_objects: o.select_set(False)

R90 = math.pi / 2

# ================================================================== BASE (motor + 4 D cells)
root = empty('VertiBird')
base = empty('VB_Base', parent=root)
# oval shell: a squashed, bevelled cylinder
o = cyl('BaseShell', 0.16, 0.07, (0, 0, 0.035), M['base'], verts=64, bevel=0.012)
o.scale = (1.0, 0.74, 1); bpy.context.view_layer.objects.active = o; o.select_set(True)
bpy.ops.object.transform_apply(scale=True); o.parent = base
for p in o.data.polygons: p.use_smooth = True
o = cyl('BaseDeck', 0.142, 0.006, (0, 0, 0.073), M['baseDeck'], verts=64)
o.scale = (1.0, 0.72, 1); bpy.context.view_layer.objects.active = o; deselect(); o.select_set(True)
bpy.ops.object.transform_apply(scale=True); o.parent = base
# rubber feet
for sx in (-1, 1):
    for sy in (-1, 1):
        cyl('BaseFoot', 0.012, 0.006, (sx * 0.11, sy * 0.07, 0.003), M['black'], base, verts=16)
# battery hatch on the outer rim (4 x D cells live underneath) + decal
box('BatteryHatch', (0.09, 0.004, 0.04), (0, -0.117, 0.036), M['baseDeck'], base, bevel=0.002)
plane('BaseDecal', 0.15, 0.03, (0, -0.1195, 0.058), (R90, 0, 0), M['decal'], base)
# 4 D cells drawn as a cut-away inside the base (hidden by the shell, shown in the "inside" view)
for i in range(4):
    x = -0.051 + i * 0.034
    cyl('DCell', 0.0165, 0.061, (x, 0.0, 0.03), M['battery'], base, rot=(R90, 0, 0), verts=24)
    cyl('DCellCap', 0.0045, 0.004, (x, -0.032, 0.03), M['batteryCap'], base, rot=(R90, 0, 0), verts=12)
# motor housing (centre) visible through the cut-away too
cyl('Motor', 0.022, 0.04, (0, 0.0, 0.052), M['silver'], base, verts=24)

# ================================================================== TURRET (free-spinning)
turret = empty('VB_Turret', (0, 0, 0.076), root)
cyl('TurretRing', 0.062, 0.012, (0, 0, 0.082), M['grey'], turret, verts=48, bevel=0.002)
cyl('TurretBody', 0.048, 0.07, (0, 0, 0.123), M['turret'], turret, verts=48, bevel=0.004)
sphere('TurretDome', 0.048, (0, 0, 0.158), M['turret'], turret, scale=(1, 1, 0.55))
# slot the arm swings in
box('TurretSlot', (0.06, 0.016, 0.075), (0.03, 0, 0.14), M['black'], turret, bevel=0.003)
# hinge yoke and pin
for sy in (-1, 1):
    box('Yoke', (0.022, 0.004, 0.03), (0.036, sy * 0.011, PIVOT_H), M['grey'], turret, bevel=0.001)
cyl('HingePin', 0.004, 0.03, (0.036, 0, PIVOT_H), M['chrome'], turret, rot=(R90, 0, 0), verts=16)
# control ring at the foot of the turret (the pitch rod and drive spring pass through it)
torus('ControlRing', 0.054, 0.003, (0, 0, 0.09), M['chrome'], turret)

# ================================================================== ARM (21 in "straw")
pivot = empty('VB_ArmPivot', (0.036, 0, PIVOT_H), turret)
# The arm runs along +X from the hinge; the copter hangs on its tip.
arm_len = ARM_L - 0.036
cyl('ArmTube', 0.0042, arm_len, (0.036 + arm_len / 2, 0, PIVOT_H), M['steel'], pivot, rot=(0, R90, 0), verts=20)
cyl('ArmCollar', 0.0075, 0.03, (0.06, 0, PIVOT_H), M['black'], pivot, rot=(0, R90, 0), verts=20)
cyl('ArmTail', 0.006, 0.03, (0.02, 0, PIVOT_H), M['black'], pivot, rot=(0, R90, 0), verts=16)   # short stub behind the hinge
cyl('ArmTipCollar', 0.007, 0.022, (ARM_L - 0.016, 0, PIVOT_H), M['black'], pivot, rot=(0, R90, 0), verts=20)

# ================================================================== HELICOPTER
heli = empty('VB_Heli', (ARM_L, 0, PIVOT_H), pivot)
HX, HZ = ARM_L + 0.026, PIVOT_H          # fuselage centre line: the arm enters the left (inner) side
def H(x, y, z): return (HX + x, y, HZ + z)
# cabin: a teardrop pod
o = sphere('Fuselage', 0.05, H(0, 0.004, 0.0), M['body'], heli, scale=(0.56, 1.25, 0.82))
# belly pan + engine deck
o = sphere('EngineDeck', 0.03, H(0, -0.02, 0.036), M['body'], heli, scale=(0.75, 1.5, 0.55))
box('Doghouse', (0.026, 0.05, 0.016), H(0, -0.012, 0.047), M['trim'], heli, bevel=0.005)
# bubble canopy, front
sphere('Canopy', 0.041, H(0, 0.03, 0.006), M['canopy'], heli, scale=(0.72, 1.05, 0.9))
# canopy frame hoop
torus('CanopyFrame', 0.03, 0.0018, H(0, 0.018, 0.012), M['trim'], heli, rot=(R90, 0, 0)).scale = (0.98, 1, 1.15)
# stripe band round the pod
o = cyl('BellyStripe', 0.029, 0.012, H(0, -0.01, -0.018), M['trim'], heli, rot=(R90, 0, 0), verts=32)
o.scale = (1, 1, 1)
# tail boom, tapering backwards (-Y)
cyl('TailBoom', 0.012, 0.15, H(0, -0.115, 0.012), M['body'], heli, rot=(R90, 0, 0), r2=0.0055, verts=24)
cyl('TailBoomStripe', 0.0108, 0.02, H(0, -0.075, 0.0125), M['accent'], heli, rot=(R90, 0, 0), r2=0.0095, verts=24)
# fins
box('TailFin', (0.004, 0.032, 0.045), H(0, -0.182, 0.032), M['body'], heli, bevel=0.003, rot=(-0.35, 0, 0))
box('Stabilizer', (0.06, 0.018, 0.0035), H(0, -0.165, 0.014), M['trim'], heli, bevel=0.0015)
for sx in (-1, 1):
    box('StabTip', (0.004, 0.018, 0.018), H(sx * 0.03, -0.165, 0.014), M['accent'], heli, bevel=0.0015)
# skids: two tubes with curled toes, two cross tubes
for sx in (-1, 1):
    tube('Skid', [H(sx * 0.03, -0.045, -0.072), H(sx * 0.03, 0.0, -0.072), H(sx * 0.03, 0.04, -0.071),
                  H(sx * 0.03, 0.055, -0.064), H(sx * 0.03, 0.06, -0.056)], 0.0026, M['black'], heli)
for sy in (-0.03, 0.025):
    tube('SkidStrut', [H(-0.03, sy, -0.072), H(-0.026, sy, -0.05), H(-0.012, sy, -0.035),
                       H(0.012, sy, -0.035), H(0.026, sy, -0.05), H(0.03, sy, -0.072)], 0.0022, M['black'], heli)
# arm socket on the inner side
cyl('ArmSocket', 0.0085, 0.016, H(-0.026, 0, 0), M['black'], heli, rot=(0, R90, 0), verts=20)
# side decal panels (the page paints the playset name onto these)
plane('DecalL', 0.06, 0.022, H(-0.0283, 0.004, -0.004), (R90, 0, -R90), M['decal'], heli)
plane('DecalR', 0.06, 0.022, H(0.0283, 0.004, -0.004), (R90, 0, R90), M['decal'], heli)
plane('DecalBoom', 0.05, 0.012, H(0.0095, -0.12, 0.012), (R90, 0, R90), M['decal'], heli)

# mast + main rotor
cyl('Mast', 0.004, 0.03, H(0, 0, 0.068), M['chrome'], heli, verts=16)
rotor = empty('VB_Rotor', H(0, 0, 0.085), heli)
cyl('RotorHub', 0.011, 0.012, H(0, 0, 0.085), M['black'], rotor, verts=24, bevel=0.002)
sphere('HubCap', 0.007, H(0, 0, 0.092), M['blade'], rotor)
for s in (-1, 1):
    # blade: thin aerofoil plank with a gentle twist, then a soft rubber safety tip
    L0, L1 = 0.012, ROTOR_R - 0.02
    o = box('Blade', (L1 - L0, 0.026, 0.0028), (HX + s * (L0 + L1) / 2, 0, HZ + 0.087), M['blade'], rotor, bevel=0.001)
    o.rotation_euler = (s * 0.07, 0, 0)
    o = box('BladeTip', (0.022, 0.028, 0.006), (HX + s * (ROTOR_R - 0.01), 0, HZ + 0.087), M['rubber'], rotor, bevel=0.0025)
    o.rotation_euler = (s * 0.07, 0, 0)

# tail rotor (spins about X, on the right side of the fin)
trot = empty('VB_TailRotor', H(0.008, -0.192, 0.036), heli)
cyl('TailHub', 0.004, 0.008, H(0.008, -0.192, 0.036), M['black'], trot, rot=(0, R90, 0), verts=12)
for s in (-1, 1):
    box('TailBlade', (0.0025, 0.008, 0.036), H(0.011, -0.192, 0.036 + s * 0.018), M['blade'], trot, bevel=0.0008)

# Skyhook: a wire hook on a short drop-link under the belly; origin = swing point
hook = empty('VB_Hook', H(0, 0.0, -0.042), heli)
cyl('HookLink', 0.0012, 0.05, H(0, 0, -0.067), M['chrome'], hook, verts=8)
tube('HookWire', [H(0, 0, -0.092), H(0, 0, -0.104), H(0, 0.006, -0.112), H(0, 0.013, -0.106), H(0, 0.012, -0.098)],
     0.0016, M['chrome'], hook)
sphere('HookEye', 0.003, H(0, 0, -0.092), M['chrome'], hook)
empty('VB_HookTip', H(0, 0.0065, -0.111), hook)

# ================================================================== CONTROL UNIT (two levers, conduit to base)
CY = -0.78
ctrl = empty('VB_Control', (0, CY, 0), root)
box('CtrlBox', (0.15, 0.09, 0.055), (0, CY, 0.0275), M['ctrl'], ctrl, bevel=0.009)
box('CtrlFace', (0.136, 0.076, 0.003), (0, CY, 0.0555), M['baseDeck'], ctrl, bevel=0.002)
plane('CtrlDecal', 0.132, 0.072, (0, CY, 0.0572), (0, 0, 0), M['decal'], ctrl)
for x in (-0.04, 0.04):
    box('LeverSlot', (0.012, 0.05, 0.004), (x, CY, 0.0568), M['black'], ctrl, bevel=0.0015)
for nm, x, km in (('VB_LeverThrottle', -0.04, M['knobT']), ('VB_LeverPitch', 0.04, M['knobP'])):
    lv = empty(nm, (x, CY, 0.04), ctrl)
    cyl('LeverStick', 0.0035, 0.07, (x, CY, 0.075), M['chrome'], lv, verts=12)
    sphere('LeverKnob', 0.012, (x, CY, 0.114), km, lv, scale=(1, 1, 1.25))
    box('LeverBoot', (0.014, 0.014, 0.006), (x, CY, 0.059), M['black'], lv, bevel=0.003)
# the plastic conduit with its two control cables, lying on the floor to the base
tube('ConduitTube', [(0, CY + 0.045, 0.012), (0.02, CY + 0.12, 0.004), (0.06, -0.45, 0.004), (0.03, -0.22, 0.005),
                     (0.0, -0.13, 0.012), (0.0, -0.105, 0.02)], 0.0045, M['conduit'], ctrl, res=16)

# ================================================================== LANDING PLATFORM (punch-out cardboard)
plat = empty('VB_Platform', (0, 0, 0), root)
PW, PH = 0.15, 0.055
plane('PlatformTop', PW, PW, (0, 0, PH), (0, 0, 0), M['cardTop'], plat)
for i, (dx, dy, rz) in enumerate(((0, -PW / 2, 0), (0, PW / 2, math.pi), (-PW / 2, 0, -R90), (PW / 2, 0, R90))):
    plane('PlatformSide', PW, PH, (dx, dy, PH / 2), (R90, 0, rz), M['cardPrint'], plat)
box('PlatformCore', (PW - 0.004, PW - 0.004, PH - 0.002), (0, 0, PH / 2), M['card'], plat)

# ================================================================== ACCESSORIES (each has a loop the Skyhook can catch)
def loop(name, loc, parent, r=0.009, m=None, rot=(0, 0, 0)):
    torus(name, r, 0.0016, loc, m or M['chrome'], parent, rot=(R90, 0, rot[2]))
    empty(parent.name + '_Loop', loc, parent)

def acc(name):
    return empty(name, (0, 0, 0), root)

# -- Air Police: getaway car and road barricade
a = acc('ACC_Car')
box('CarBody', (0.045, 0.085, 0.018), (0, 0, 0.016), M['car'], a, bevel=0.006)
box('CarCabin', (0.038, 0.042, 0.016), (0, -0.006, 0.031), M['car'], a, bevel=0.006)
box('CarGlass', (0.039, 0.036, 0.011), (0, -0.006, 0.032), M['canopy'], a, bevel=0.004)
box('CarStripe', (0.046, 0.06, 0.004), (0, 0.004, 0.02), M['carWhite'], a, bevel=0.001)
for sx in (-1, 1):
    for sy in (-0.026, 0.026):
        cyl('CarWheel', 0.0085, 0.008, (sx * 0.021, sy, 0.0085), M['tire'], a, rot=(0, R90, 0), verts=20)
loop('CarLoop', (0, -0.006, 0.048), a)
cyl('CarLoopPost', 0.0015, 0.008, (0, -0.006, 0.04), M['chrome'], a, verts=8)

a = acc('ACC_Barricade')
box('BarBoard', (0.07, 0.004, 0.014), (0, 0, 0.026), M['white'], a, bevel=0.001)
plane('BarDecal', 0.068, 0.012, (0, -0.0022, 0.026), (R90, 0, 0), M['decal'], a)
for sx in (-1, 1):
    box('BarLegA', (0.004, 0.004, 0.034), (sx * 0.028, 0.008, 0.016), M['white'], a, rot=(0.35, 0, 0))
    box('BarLegB', (0.004, 0.004, 0.034), (sx * 0.028, -0.008, 0.016), M['white'], a, rot=(-0.35, 0, 0))
loop('BarLoop', (0, 0, 0.043), a)
cyl('BarLoopPost', 0.0015, 0.01, (0, 0, 0.035), M['chrome'], a, verts=8)

# -- Original 1971 Rescue Mission: Apollo-style capsule, skill rings on posts
a = acc('ACC_Capsule')
cyl('CapsuleCone', 0.032, 0.04, (0, 0, 0.026), M['silver'], a, r2=0.011, verts=40)
cyl('CapsuleShield', 0.033, 0.006, (0, 0, 0.004), M['black'], a, verts=40, bevel=0.002)
cyl('CapsuleNose', 0.011, 0.008, (0, 0, 0.05), M['silver'], a, verts=24)
box('CapsuleWindow', (0.01, 0.004, 0.008), (0, -0.022, 0.028), M['black'], a, rot=(0.6, 0, 0))
loop('CapsuleLoop', (0, 0, 0.064), a)

for i in range(3):
    a = acc('ACC_Ring%d' % i)
    torus('SkillRing', 0.016, 0.0028, (0, 0, 0.012), (M['red'], M['yellow'], M['orange'])[i], a, rot=(R90, 0, 0))
    empty(a.name + '_Loop', (0, 0, 0.026), a)
    s = acc('SCN_RingPost%d' % i)
    cyl('Post', 0.003, 0.03, (0, 0, 0.015), M['white'], s, verts=12)
    cyl('PostFoot', 0.014, 0.004, (0, 0, 0.002), M['white'], s, verts=24)

# -- Airborne Rescue: life raft and stretcher
a = acc('ACC_Raft')
torus('RaftTube', 0.028, 0.009, (0, 0, 0.009), M['orange'], a).scale = (1, 1.35, 1)
box('RaftFloor', (0.044, 0.064, 0.003), (0, 0, 0.003), M['orange'], a, bevel=0.002)
for sx in (-1, 1):
    tube('RaftRope', [(sx * 0.03, -0.02, 0.009), (sx * 0.015, 0, 0.045), (0, 0, 0.055)], 0.0011, M['white'], a)
loop('RaftLoop', (0, 0, 0.058), a)

a = acc('ACC_Stretcher')
box('StrBed', (0.03, 0.08, 0.004), (0, 0, 0.012), M['olive'], a, bevel=0.0015)
for sx in (-1, 1):
    cyl('StrPole', 0.0018, 0.096, (sx * 0.016, 0, 0.012), M['silver'], a, rot=(R90, 0, 0), verts=8)
    for sy in (-0.035, 0.035):
        cyl('StrLeg', 0.0016, 0.01, (sx * 0.016, sy, 0.005), M['silver'], a, verts=8)
sphere('StrPatient', 0.009, (0, 0.025, 0.019), M['white'], a, scale=(1, 1, 0.8))
box('StrBlanket', (0.024, 0.05, 0.008), (0, -0.01, 0.017), M['red'], a, bevel=0.003)
for sx in (-1, 1):
    for sy in (-1, 1):
        tube('StrSling', [(sx * 0.016, sy * 0.04, 0.012), (sx * 0.008, sy * 0.02, 0.04), (0, 0, 0.055)], 0.0009, M['white'], a)
loop('StrLoop', (0, 0, 0.058), a)

# -- Polar Adventure: supply crate and dog sled
a = acc('ACC_Crate')
box('Crate', (0.04, 0.04, 0.034), (0, 0, 0.017), M['wood'], a, bevel=0.002)
for z in (0.006, 0.028):
    box('CrateBand', (0.042, 0.042, 0.004), (0, 0, z), M['red'], a)
plane('CrateDecal', 0.03, 0.016, (0, -0.0206, 0.017), (R90, 0, 0), M['decal'], a)
loop('CrateLoop', (0, 0, 0.044), a)
cyl('CrateLoopPost', 0.0015, 0.008, (0, 0, 0.037), M['chrome'], a, verts=8)

a = acc('ACC_Sled')
box('SledDeck', (0.034, 0.075, 0.004), (0, 0, 0.014), M['wood'], a, bevel=0.0015)
for sx in (-1, 1):
    tube('SledRunner', [(sx * 0.016, -0.04, 0.002), (sx * 0.016, 0.03, 0.002), (sx * 0.016, 0.045, 0.01), (sx * 0.016, 0.04, 0.02)],
         0.0016, M['silver'], a)
    for sy in (-0.025, 0.02):
        cyl('SledPost', 0.0014, 0.012, (sx * 0.016, sy, 0.008), M['silver'], a, verts=8)
box('SledLoad', (0.028, 0.04, 0.016), (0, -0.008, 0.024), M['red'], a, bevel=0.004)
for sx in (-1, 1):
    tube('SledSling', [(sx * 0.014, -0.03, 0.016), (sx * 0.007, -0.01, 0.045), (0, 0, 0.055)], 0.0009, M['black'], a)
loop('SledLoop', (0, 0, 0.058), a)

# ================================================================== CARDBOARD SCENERY (punch-out buildings)
def building(name, w, d, h, roof=None):
    s = acc(name)
    box(name + '_Core', (w - 0.002, d - 0.002, h - 0.001), (0, 0, h / 2), M['card'], s)
    plane(name + '_Front', w, h, (0, -d / 2, h / 2), (R90, 0, 0), M['cardPrint'], s)
    plane(name + '_Back', w, h, (0, d / 2, h / 2), (R90, 0, math.pi), M['card'], s)
    plane(name + '_SideL', d, h, (-w / 2, 0, h / 2), (R90, 0, -R90), M['card'], s)
    plane(name + '_SideR', d, h, (w / 2, 0, h / 2), (R90, 0, R90), M['card'], s)
    plane(name + '_Roof', w, d, (0, 0, h), (0, 0, 0), M['card'], s)
    return s
building('SCN_PoliceStation', 0.2, 0.09, 0.13)
building('SCN_Hospital', 0.22, 0.09, 0.15)
building('SCN_IceStation', 0.18, 0.1, 0.1)
s = building('SCN_LaunchTower', 0.07, 0.07, 0.24)
building('SCN_Jail', 0.12, 0.07, 0.09)
# ice floe for Polar Adventure
s = acc('SCN_IceFloe')
o = cyl('Floe', 0.07, 0.01, (0, 0, 0.005), M['white'], s, verts=9, bevel=0.003)
o.scale = (1.3, 1, 1)

# ================================================================== export
deselect()
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_yup=True,
                          export_extras=False, export_cameras=False, export_lights=False,
                          export_draco_mesh_compression_enable=False)
print('wrote', OUT)

# ------------------------------------------------------------------ optional preview render (Cycles, CPU)
if PNG:
    for o in list(col.objects):
        if o.name.startswith(('SCN_', 'ACC_')) and o.type == 'EMPTY':
            o.location = (9, 9, -9)
    # put the car and platform near the copter for the picture
    bpy.data.objects['ACC_Car'].location = (ARM_L + 0.03, 0.18, 0)
    bpy.data.objects['VB_Platform'].location = (ARM_L + 0.02, -0.25, 0)
    bpy.data.objects['VB_ArmPivot'].rotation_euler = (0, -0.25, 0)
    bpy.data.objects['VB_Heli'].rotation_euler = (0.12, 0, 0)
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(mat('Floor', srgb('#7a5a3a'), 0.95))
    cam = bpy.data.cameras.new('cam'); cam.lens = 40
    co = bpy.data.objects.new('cam', cam); link(co)
    co.location = (1.15, -1.05, 0.62)
    d = Vector((0.3, 0.0, 0.12)) - co.location
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = co
    for loc, e in (((1.5, -1.0, 2.0), 600), ((-1.5, 0.8, 1.6), 250)):
        ld = bpy.data.lights.new('l', 'AREA'); ld.energy = e; ld.size = 1.5
        lo = bpy.data.objects.new('l', ld); link(lo); lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.world = bpy.data.worlds.new('w'); scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.4
    scene.render.engine = 'CYCLES'; scene.cycles.samples = 48; scene.cycles.device = 'CPU'
    scene.render.resolution_x, scene.render.resolution_y = 1200, 750
    scene.render.filepath = PNG
    bpy.ops.render.render(write_still=True)
    print('rendered', PNG)
