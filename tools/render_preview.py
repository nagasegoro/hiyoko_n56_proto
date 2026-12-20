"""build_bike.py が保存した .blend を開いて、確認用の画像(PNG)を何枚か描く(Workbench。GPU 不要)。
色は、各面が使う「絵のマス」(make_texture.py と同じ色)から決めて、頂点の色として描く(ゲームの見た目に近い)。
使い方: blender -b <hiyoko_n56_proto.blend> -P tools/render_preview.py -- <出力フォルダ> [--views iso,side,front,rear,top,rear34] [--res 1100x760] [--steer 0.0]
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import make_texture as mt  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = Path(ARGS[0]).resolve()
VIEWS = ["iso", "side", "front", "rear34", "top"]
RES = (1100, 760)
STEER = 0.0
NOWHEEL = "--nowheel" in ARGS              # 車輪(タイヤ・ホイール)を隠す(車輪のまわりの本体を見る)
MOD = None                                   # --mod hiyoko_n56_proto_exh_2 = その改造マフラーを付けた姿(元のマフラーと、ほかの改造は隠す)
i = 1
while i < len(ARGS):
    if ARGS[i] == "--views":
        VIEWS = ARGS[i + 1].split(",")
    elif ARGS[i] == "--res":
        RES = tuple(int(v) for v in ARGS[i + 1].lower().split("x"))
    elif ARGS[i] == "--nowheel":
        i -= 1
    elif ARGS[i] == "--mod":
        MOD = ARGS[i + 1]
    elif ARGS[i] == "--steer":
        STEER = float(ARGS[i + 1])
    i += 2
OUT.mkdir(parents=True, exist_ok=True)

PAINT_COLOR = (246, 197, 49)
GLASS_VIEW = (200, 225, 235)


def srgb(c):
    return tuple(v / 255.0 for v in c) + (1.0,)


def color_of(shader, uv, mname=""):
    cx, cy = int(uv[0] * 4) % 4, int((1.0 - uv[1]) * 4) % 4
    if mname.endswith("_parts"):                         # vehicle_mesh + hiyoko_n56_proto_parts(絵のマス)
        return mt.PARTS.get((cx, cy), mt.PARTS_DEFAULT)
    if "paint" in shader:
        return PAINT_COLOR
    if "interior2" in shader or "tire" in shader:
        return mt.PARTS.get((cx, cy), mt.PARTS_DEFAULT)
    if "lightsemissive" in shader:
        return mt.LIGHTS.get((cx, cy), (0, 0, 0))
    if "vehglass" in shader:
        return GLASS_VIEW
    if "vehicle_mesh" in shader:
        return mt.METAL_COLOR
    if "licenseplate" in shader:
        return (235, 235, 235)
    return (200, 0, 200)


scene = bpy.context.scene
for ob in scene.objects:
    if NOWHEEL and ob.type == "MESH" and ob.name.split(".")[0] in ("wheel", "wheel_lf", "wheel_lr"):
        ob.hide_render = True
        continue
    if ob.type == "MESH" and ob.sollum_type == "sollumz_drawable_model" and (
            (ob.name.startswith("hiyoko_n56_proto_exh_") and not (MOD and ob.name.split(".")[0] == MOD)) or (MOD and ob.name == "exhaust")):
        ob.hide_render = True
        continue
    if ob.type != "MESH" or ob.sollum_type != "sollumz_drawable_model":
        if ob.type in ("MESH", "ARMATURE") or ob.name.endswith(".col"):
            ob.hide_render = True
            ob.hide_viewport = True
        continue
    me = ob.data
    attr = me.color_attributes.new(name="pv", type="BYTE_COLOR", domain="CORNER")
    uvl = me.uv_layers[0]
    for poly in me.polygons:
        mat = me.materials[poly.material_index] if poly.material_index < len(me.materials) else None
        shader = mat.shader_properties.filename if mat is not None and hasattr(mat, "shader_properties") else ""
        for li in poly.loop_indices:
            attr.data[li].color = srgb(color_of(shader, uvl.data[li].uv, mat.name if mat is not None else ""))
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = list(me.color_attributes).index(attr)

# ステアリング(確認用): 前輪とフォークを、垂直軸のまわりに回す
if abs(STEER) > 1e-6:
    frag = next(o for o in scene.objects if o.type == "ARMATURE")
    bpy.context.view_layer.objects.active = frag
    frag.hide_viewport = False
    bpy.ops.object.mode_set(mode="POSE")
    pb = frag.pose.bones["forks_u"]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = (0, 0, STEER)
    pb2 = frag.pose.bones["handlebars"]
    pb2.rotation_mode = "XYZ"
    pb2.rotation_euler = (0, 0, STEER)
    bpy.ops.object.mode_set(mode="OBJECT")
    frag.hide_viewport = True
    bpy.context.view_layer.update()

scene.view_settings.view_transform = "Standard"          # 既定の AgX は、色がくすむ
scene.view_settings.exposure = 0.6                        # 確認用に、少し明るく(ゲームの中の色は、塗装の色番号で決まる)
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.film_transparent = False
sh = scene.display.shading
sh.light = "STUDIO"
sh.color_type = "VERTEX"
sh.show_object_outline = True
sh.object_outline_color = (0.05, 0.05, 0.05)
sh.show_cavity = False
sh.show_backface_culling = True                           # ゲームと同じく、面の裏は描かない(穴から中が透けるかを見る)
sh.background_type = "VIEWPORT"
sh.background_color = (0.86, 0.89, 0.93)
scene.world = scene.world or bpy.data.worlds.new("w")
scene.world.color = (0.86, 0.89, 0.93)

bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, -0.33))
ground = bpy.context.object
gm = bpy.data.materials.new("ground")
gm.diffuse_color = (0.62, 0.66, 0.62, 1)
ground.data.materials.append(gm)
ground.data.color_attributes.new(name="pv", type="BYTE_COLOR", domain="CORNER")
for d in ground.data.color_attributes[0].data:
    d.color = (0.55, 0.58, 0.55, 1)

cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam


def shoot(name, loc, target, ortho=None, lens=40):
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
    scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("画像:", scene.render.filepath)


CENTER = (0, 0.0, 0.33)
for v in VIEWS:
    if v == "iso":
        shoot("iso", (1.55, 2.15, 1.05), CENTER)                    # 右前 3/4(+X が右・+Y が前)
    elif v == "isoL":
        shoot("isoL", (-1.55, 2.15, 1.05), CENTER)
    elif v == "rear34":
        shoot("rear34", (-1.7, -2.1, 1.1), CENTER)
    elif v == "side":
        shoot("side", (-4.0, 0.0, 0.33), (0, 0, 0.33), ortho=1.9)    # 左から(前 = 画像の左)
    elif v == "front":
        shoot("front", (0, 4.0, 0.33), (0, 0, 0.33), ortho=1.5)
    elif v == "rear":
        shoot("rear", (0, -4.0, 0.33), (0, 0, 0.33), ortho=1.5)
    elif v == "closeR":                                             # 右の羽のつけね・首(確認用の近景)
        shoot("closeR", (1.15, 1.0, 0.75), (0.2, 0.1, 0.35), lens=45)
    elif v == "closeL":
        shoot("closeL", (-1.15, 0.6, 0.65), (-0.2, 0.0, 0.35), lens=45)
    elif v == "tank":                                               # ガソリンタンク・座席(上の斜めから)
        shoot("tank", (0.95, 0.55, 1.35), (0.0, -0.10, 0.50), lens=40)
    elif v == "tail":                                               # 尾の先(テールランプ)
        shoot("tail", (0.5, -1.6, 0.85), (0.0, -0.70, 0.52), lens=50)
    elif v == "under":                                              # 下の斜め前から(車輪のまわりの穴・中身)
        shoot("under", (0.9, 1.4, -0.15), (0.0, 0.0, 0.1), lens=35)
    elif v == "underR":
        shoot("underR", (0.7, -1.5, -0.1), (0.0, -0.1, 0.1), lens=35)
    elif v == "rearlow":                                            # 後ろの低い所から(タイヤの後ろ・上)
        shoot("rearlow", (0.25, -1.6, 0.25), (0.0, -0.2, 0.15), lens=45)
    elif v == "plate":                                              # ナンバー(後ろ斜め)
        shoot("plate", (0.5, -1.7, 0.75), (0.0, -0.7, 0.45), lens=50)
    elif v == "top":
        shoot("top", (0, 0.0, 4.0), (0, 0, 0), ortho=1.9)
