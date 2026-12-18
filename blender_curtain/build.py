import bpy, math, os, sys, time
from mathutils import Vector

MODE = os.environ.get('CURTAIN_MODE', 'preview')
ROOT = '/content/curtain'
FRAMES_DIR = os.path.join(ROOT, 'frames')
PREVIEW_DIR = os.path.join(ROOT, 'preview')
PHONE_DIR = os.path.join(ROOT, 'phone')
BLEND_PATH = os.path.join(ROOT, 'curtain.blend')
for _d in (ROOT, FRAMES_DIR, PREVIEW_DIR, PHONE_DIR):
    os.makedirs(_d, exist_ok=True)

# composition: visible frame at curtain plane is 8.0 m wide, two panels 0.54 each
FRAME_W = 8.0
PANEL_W = 4.32
Z_BOTTOM = -2.2
Z_TOP = 4.61
PANEL_H = Z_TOP - Z_BOTTOM
N_PLEATS = 4.5
NX, NZ = 64, 56
PRE = 36
OPEN_FRAMES = 60
HOLD = 12
F_START = 1
F_CLOSED = F_START + PRE
F_OPEN = F_CLOSED + OPEN_FRAMES
F_LAST = F_OPEN + HOLD
OPEN_IN = 4.95
OPEN_OUT = 8.8


def log(*a):
    print('LOG', ' '.join(str(x) for x in a), flush=True)


def clamp01(x):
    return max(0.0, min(1.0, x))


def smooth01(x):
    x = clamp01(x)
    return x * x * (3.0 - 2.0 * x)


def ease_io(t):
    t = clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1.0 - ((-2 * t + 2) ** 3) / 2.0


def point_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def setv(obj, name, val):
    if hasattr(obj, name):
        try:
            setattr(obj, name, val)
        except Exception as e:
            log('setv fail', name, e)
    else:
        log('no attr', type(obj).__name__, name)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    return scene


def setup_render(scene, res=(1280, 720), samples=64, exposure=-0.45):
    scene.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'CUDA'
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = (dev.type == 'CUDA')
        scene.cycles.device = 'GPU'
        log('devices', [(d.name, d.type, d.use) for d in prefs.devices])
    except Exception as e:
        log('GPU setup failed', e)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.fps = 25
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception as e:
        log('denoiser', e)
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 0
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 2
    try:
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False
    except Exception:
        pass
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 60
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    for look in ('AgX - High Contrast', 'AgX - Medium High Contrast', 'Medium High Contrast', 'AgX - Punchy'):
        try:
            scene.view_settings.look = look
            log('look', look)
            break
        except Exception:
            pass
    scene.view_settings.exposure = exposure


def velvet_material():
    mat = bpy.data.materials.new('MAT_Velvet_Ivory')
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (0.80, 0.72, 0.58, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.62
    bsdf.inputs['Specular IOR Level'].default_value = 0.25
    bsdf.inputs['Sheen Weight'].default_value = 1.0
    bsdf.inputs['Sheen Roughness'].default_value = 0.36
    bsdf.inputs['Sheen Tint'].default_value = (1.0, 0.93, 0.80, 1.0)

    tc = nodes.new('ShaderNodeTexCoord')
    # slow nap variation in colour
    n1 = nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 0.85
    n1.inputs['Detail'].default_value = 3.0
    n1.inputs['Roughness'].default_value = 0.55
    links.new(tc.outputs['Object'], n1.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[0].color = (0.46, 0.38, 0.27, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.76, 0.66, 0.50, 1.0)
    links.new(n1.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # fine weave bump
    n2 = nodes.new('ShaderNodeTexNoise')
    n2.inputs['Scale'].default_value = 420.0
    n2.inputs['Detail'].default_value = 2.0
    n2.inputs['Roughness'].default_value = 0.6
    links.new(tc.outputs['Object'], n2.inputs['Vector'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.16
    bump.inputs['Distance'].default_value = 0.012
    links.new(n2.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def backdrop_material():
    mat = bpy.data.materials.new('MAT_Backdrop_Dark')
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    em = nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = 1.0
    tc = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(tc.outputs['Object'], sep.inputs['Vector'])
    # dx = x / 4.6, dz = (z - 2.25) / 2.7
    m1 = nodes.new('ShaderNodeMath'); m1.operation = 'DIVIDE'; m1.inputs[1].default_value = 4.6
    links.new(sep.outputs['X'], m1.inputs[0])
    s1 = nodes.new('ShaderNodeMath'); s1.operation = 'SUBTRACT'; s1.inputs[1].default_value = 2.25
    links.new(sep.outputs['Z'], s1.inputs[0])
    m2 = nodes.new('ShaderNodeMath'); m2.operation = 'DIVIDE'; m2.inputs[1].default_value = 2.7
    links.new(s1.outputs[0], m2.inputs[0])
    q1 = nodes.new('ShaderNodeMath'); q1.operation = 'MULTIPLY'
    links.new(m1.outputs[0], q1.inputs[0]); links.new(m1.outputs[0], q1.inputs[1])
    q2 = nodes.new('ShaderNodeMath'); q2.operation = 'MULTIPLY'
    links.new(m2.outputs[0], q2.inputs[0]); links.new(m2.outputs[0], q2.inputs[1])
    ad = nodes.new('ShaderNodeMath'); ad.operation = 'ADD'
    links.new(q1.outputs[0], ad.inputs[0]); links.new(q2.outputs[0], ad.inputs[1])
    sq = nodes.new('ShaderNodeMath'); sq.operation = 'SQRT'
    links.new(ad.outputs[0], sq.inputs[0])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.014, 0.011, 0.012, 1.0)
    e = ramp.color_ramp.elements.new(0.32)
    e.color = (0.006, 0.005, 0.0055, 1.0)
    ramp.color_ramp.elements[-1].position = 0.85
    ramp.color_ramp.elements[-1].color = (0.0014, 0.0013, 0.0016, 1.0)
    links.new(sq.outputs[0], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], em.inputs['Color'])
    links.new(em.outputs['Emission'], out.inputs['Surface'])
    return mat


def make_panel(scene, side, phase, y0, mat):
    verts = []
    faces = []
    for j in range(NZ + 1):
        v = j / NZ
        z = Z_BOTTOM + v * PANEL_H
        amp_z = 0.125 + 0.05 * clamp01((2.0 - z) / 4.0)
        for i in range(NX + 1):
            u = i / NX
            x = side * u * PANEL_W
            seamf = 0.55 + 0.45 * smooth01((u - 0.015) / 0.16)
            a = amp_z * seamf
            ang = 2 * math.pi * N_PLEATS * u + phase + 0.45 * math.sin(2 * math.pi * 0.33 * v + phase * 0.7)
            fold = 0.80 * math.cos(ang) + 0.20 * math.cos(2 * math.pi * N_PLEATS * 1.93 * u + 1.3 + phase * 1.4)
            billow = 0.05 * math.sin(math.pi * min(1.0, u * 2.5)) * (0.3 + 0.7 * (1.0 - v))
            y = y0 + a * fold + billow
            verts.append((x, y, z))
    for j in range(NZ):
        for i in range(NX):
            a = j * (NX + 1) + i
            b = a + 1
            c = a + NX + 1
            d = c + 1
            if side > 0:
                faces.append((a, b, d, c))
            else:
                faces.append((a, c, d, b))
    tag = 'R' if side > 0 else 'L'
    mesh = bpy.data.meshes.new('MESH_Curtain_' + tag)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new('CURTAIN_' + tag, mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)

    g_pin = obj.vertex_groups.new(name='PIN')
    g_in = obj.vertex_groups.new(name='HIN')
    g_out = obj.vertex_groups.new(name='HOUT')
    base = NZ * (NX + 1)
    for i in range(NX + 1):
        vi = base + i
        t = i / NX
        g_pin.add([vi], 1.0, 'REPLACE')
        if t < 1.0:
            g_in.add([vi], 1.0 - t, 'REPLACE')
        if t > 0.0:
            g_out.add([vi], t, 'REPLACE')

    cm = obj.modifiers.new('Cloth', 'CLOTH')
    s = cm.settings
    setv(s, 'quality', 9)
    setv(s, 'mass', 0.5)
    setv(s, 'air_damping', 6.0)
    setv(s, 'tension_stiffness', 25.0)
    setv(s, 'compression_stiffness', 25.0)
    setv(s, 'shear_stiffness', 8.0)
    setv(s, 'bending_stiffness', 1.0)
    setv(s, 'tension_damp', 4.0)
    setv(s, 'compression_damp', 4.0)
    setv(s, 'shear_damp', 4.0)
    setv(s, 'bending_damp', 0.1)
    setv(s, 'vertex_group_mass', 'PIN')
    setv(s, 'pin_stiffness', 1.0)
    setv(s, 'use_self_collision', False)
    setv(s, 'use_pressure', False)

    try:
        cm.point_cache.frame_start = F_START
        cm.point_cache.frame_end = F_LAST
    except Exception as ex:
        log('pc range', ex)

    sm = obj.modifiers.new('Solidify', 'SOLIDIFY')
    sm.thickness = 0.012
    sm.offset = -1.0
    return obj, None, None


def make_backdrop(scene):
    verts = [(-16, 3.0, -3), (16, 3.0, -3), (16, 3.0, 9), (-16, 3.0, 9)]
    faces = [(0, 1, 2, 3)]
    mesh = bpy.data.meshes.new('MESH_Backdrop')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new('Backdrop', mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(backdrop_material())
    return obj


def add_area(scene, name, loc, target, energy, color, size=(2.5, 2.5)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.color = color
    ld.shape = 'RECTANGLE'
    ld.size = size[0]
    ld.size_y = size[1]
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.location = loc
    point_at(ob, target)
    return ob


def add_spot(scene, name, loc, target, energy, color, size=0.5, cone=1.0, blend=0.75):
    ld = bpy.data.lights.new(name, 'SPOT')
    ld.energy = energy
    ld.color = color
    ld.spot_size = cone
    ld.spot_blend = blend
    ld.shadow_soft_size = size
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.location = loc
    point_at(ob, target)
    return ob


def make_lights(scene):
    add_spot(scene, 'LGT_Key_Warm', (-6.0, -3.2, 4.8), (0.5, 0.0, 2.3), 2100, (1.0, 0.80, 0.55), 0.5, 1.05, 0.95)
    add_spot(scene, 'LGT_Rake_Top', (0.5, -2.0, 7.2), (0.0, 0.0, 2.8), 520, (1.0, 0.90, 0.72), 0.35, 0.9, 0.9)
    add_spot(scene, 'LGT_Key2_Right', (5.2, -4.6, 4.4), (0.0, 0.0, 2.3), 800, (1.0, 0.86, 0.66), 0.5, 1.05, 0.95)
    add_spot(scene, 'LGT_Fill_Cool', (5.2, -5.0, 2.4), (0.0, 0.0, 2.1), 110, (0.50, 0.62, 0.95), 0.8, 1.15, 0.95)
    add_area(scene, 'LGT_Foot_Warm', (0.0, -4.2, 0.25), (0.0, 0.0, 3.2), 35, (1.0, 0.72, 0.46), (4.0, 0.5))


def make_camera(scene, lens=50.0):
    cd = bpy.data.cameras.new('CAM_Stage')
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = 'HORIZONTAL'
    cd.dof.use_dof = False
    cam = bpy.data.objects.new('CAM_Stage', cd)
    scene.collection.objects.link(cam)
    cam.location = (0.35, -11.1, 2.45)
    point_at(cam, (0.0, 0.0, 2.25))
    scene.camera = cam
    return cam


def freeze_panels(scene, objs):
    scene.frame_set(F_CLOSED)
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        eo = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(eo)
        me.name = o.data.name + '_frozen'
        o.modifiers.clear()
        o.data = me
        o.vertex_groups.clear()
    log('frozen panels')


def animate_panels(scene, p_r, p_l):
    specs = ((p_r, +1, 0.0, 57.0), (p_l, -1, 2.0, 58.0))
    for obj, side, delay, dur in specs:
        for f in range(F_START, F_LAST + 1):
            e = ease_io((f - F_CLOSED - delay) / dur)
            sx = 1.0 - 0.58 * e
            tx = side * 4.35 * e
            obj.scale = (sx, 1.0, 1.0)
            obj.location = (tx, 0.0, 0.0)
            obj.keyframe_insert(data_path='scale', frame=f)
            obj.keyframe_insert(data_path='location', frame=f)
        if obj.animation_data and obj.animation_data.action:
            for fc in obj.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'


def run_simulation(scene, cloth_objs, last):
    t0 = time.time()
    scene.frame_start = F_START
    scene.frame_end = last
    ok = False
    try:
        for o in cloth_objs:
            for m in o.modifiers:
                if m.type == 'CLOTH':
                    m.point_cache.frame_start = F_START
                    m.point_cache.frame_end = last
    except Exception as ex:
        log('pc range fail', ex)
    try:
        bpy.context.view_layer.objects.active = cloth_objs[0]
        r = bpy.ops.ptcache.bake_all(bake=True)
        log('bake_all', r, round(time.time() - t0, 1))
        ok = all(m.point_cache.is_baked for o in cloth_objs for m in o.modifiers if m.type == 'CLOTH')
    except Exception as e:
        log('bake_all failed', e)
    if not ok:
        log('stepping sim manually')
        t1 = time.time()
        for f in range(F_START, last + 1):
            scene.frame_set(f)
            if (f - F_START) % 10 == 0 or f == last:
                log('sim', f, '/', last, 'elapsed', round(time.time() - t1, 1))
    log('sim done', round(time.time() - t0, 1), 'baked', ok)
    return ok


def render_still(scene, frame, path, res=None, samples=None):
    if res is not None:
        scene.render.resolution_x, scene.render.resolution_y = res
    if samples is not None:
        scene.cycles.samples = samples
    scene.frame_set(frame)
    scene.render.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    log('rendered', os.path.basename(path), 'frame', frame, round(time.time() - t0, 1), 's')


def main():
    log('mode', MODE)
    scene = reset()
    setup_render(scene)
    mat = velvet_material()
    make_backdrop(scene)
    p_r, in_r, out_r = make_panel(scene, +1, 0.35, -0.08, mat)
    p_l, in_l, out_l = make_panel(scene, -1, 2.05, 0.08, mat)
    make_lights(scene)
    make_camera(scene)
    cloth_objs = [p_r, p_l]
    baked = run_simulation(scene, cloth_objs, F_CLOSED + 2)
    freeze_panels(scene, cloth_objs)
    animate_panels(scene, p_r, p_l)
    try:
        for ff in (F_CLOSED, F_CLOSED + 30, F_OPEN):
            scene.frame_set(ff)
            dg = bpy.context.evaluated_depsgraph_get()
            row = []
            for o in cloth_objs:
                eo = o.evaluated_get(dg)
                me = eo.to_mesh()
                xs = [(eo.matrix_world @ v.co).x for v in me.vertices]
                row.append((o.name, round(min(xs), 2), round(max(xs), 2)))
                eo.to_mesh_clear()
            log('extent frame', ff, row)
    except Exception as ex:
        log('extent check failed', ex)

    if MODE == 'probe':
        render_still(scene, F_CLOSED, os.path.join(PREVIEW_DIR, 'probe_closed.png'), (640, 360), 24)
        return

    if MODE == 'preview':
        try:
            bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
            log('saved blend', round(os.path.getsize(BLEND_PATH) / 1e6, 2), 'MB')
        except Exception as e:
            log('save blend failed', e)
        render_still(scene, F_CLOSED, os.path.join(PREVIEW_DIR, 'full_closed.png'))
        render_still(scene, F_CLOSED + 30, os.path.join(PREVIEW_DIR, 'full_mid.png'), (640, 360), 32)
        render_still(scene, F_OPEN, os.path.join(PREVIEW_DIR, 'full_open.png'), (640, 360), 32)
        return

    if MODE == 'render':
        t_all = time.time()
        scene.render.resolution_x, scene.render.resolution_y = 1280, 720
        scene.cycles.samples = 64
        for idx in range(OPEN_FRAMES + 1):
            path = os.path.join(FRAMES_DIR, 'f%04d.png' % idx)
            if os.path.exists(path) and os.path.getsize(path) > 10000:
                continue
            render_still(scene, F_CLOSED + idx, path)
            log('progress', idx + 1, '/', OPEN_FRAMES + 1, 'total_elapsed', round(time.time() - t_all, 1))
        try:
            bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
            log('saved blend', round(os.path.getsize(BLEND_PATH) / 1e6, 2), 'MB')
        except Exception as e:
            log('save blend failed', e)
        # phone aspect stills: exact centre crop of the wide shot (same vertical FOV)
        cam = scene.camera
        old_lens = cam.data.lens
        old_fit = cam.data.sensor_fit
        cam.data.sensor_fit = 'AUTO'
        cam.data.lens = 88.9
        for idx in (0, 30, 60):
            path = os.path.join(PHONE_DIR, 'phone_f%03d.png' % idx)
            render_still(scene, F_CLOSED + idx, path, (720, 1560), 64)
        cam.data.lens = old_lens
        cam.data.sensor_fit = old_fit
        log('ALL DONE', round(time.time() - t_all, 1))
        return


main()
