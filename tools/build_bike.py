"""Hiyoko N56 Proto(アヒル型の 1 輪バイク)を Blender + Sollumz で作り、.yft.xml まで書き出す。
形 = Meshy で作った模型を、FiveM のバイクの部品に切り分け、元の四面図の色を付けたもの
  (tools/meshy_split_fivem.py → work/meshy/split_fivem.npz・tools/meshy_colors.py → work/meshy/colors.npz)。
ここでは、部品ごとに三角形を減らし(色の境目と縁は守る)、元の細かい面から法線を写して、材質・骨・ライト・当たり判定を付ける。
座標: 前 = +Y・左 = -X・上 = +Z・1 単位 = 1 m。原点 = 見た目の車輪(前輪 = wheel_lf)の中心。地面 = z -0.332。
使い方: blender -b -P tools/build_bike.py -- <出力フォルダ> [<blend の保存先>]
  出力: <出力フォルダ>/hiyoko_n56_proto.yft.xml (+ 確認用の .blend)

車輪について(この乗り物の肝):
  ゲームのバイクは、前輪 wheel_lf と後輪 wheel_lr の 2 つが要る。見た目の大きな車輪 = wheel_lf、
  wheel_lr = 物理のためだけの小さな車輪(タイヤのゴムの中に隠れる)。2 つの間の距離 = WHEEL_DY(doc/hiyoko_n56_proto.md)。
"""
import importlib
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = Path(ARGS[0]).resolve()
BLEND = Path(ARGS[1]).resolve() if len(ARGS) > 1 else None
OUT.mkdir(parents=True, exist_ok=True)
NAME = "hiyoko_n56_proto"
ROOT = Path(__file__).resolve().parent.parent
MESHY = ROOT / "work" / "meshy"

SZ = next(k for k in bpy.context.preferences.addons.keys() if k.endswith("sollumz"))


def mod(path):
    return importlib.import_module(SZ + "." + path)


props = mod("sollumz_properties")
SollumType = props.SollumType
bh = mod("tools.blenderhelper")
dh = mod("tools.drawablehelper")
LODLevel = mod("lods").LODLevel
shader_mod = mod("ydr.shader_materials")
mat_mod = mod("ydr.operators.materials")
colmats = mod("ybn.collision_materials")
boundhelper = mod("tools.boundhelper")
meshhelper = mod("tools.meshhelper")

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

# =============================================================================================
# 入力(切り分けと色)
# =============================================================================================
SPLIT = np.load(MESHY / "split_fivem.npz")
COLS = np.load(MESHY / "colors.npz")
V_ALL = SPLIT["v"].astype(np.float64)
CNAMES = [str(n) for n in COLS["names"]]


# 色の置きかえ(ユーザー 2026-12-20「ハンドルやマフラー、エンジンパーツなども、メタルっぽい色。黒くしたほうが無難」)
RECOLOR = {"chassis": {"mech": "black"}, "handlebars": {"silver": "black"}, "exhaust": {"silver": "black"}, "wheel": {"silver": "black", "gold": "black"}}   # 車輪の中も黒(ユーザー「タイヤの内側をいったん黒く」2026-12-20)
WHEEL_XSCALE = 0.6                   # タイヤの幅を細く(ユーザー「タイヤがやけに太い」)。車輪の部品を、車軸の向き(x)に縮める


def part(name, face_mask=None, force_cls=None):
    """部品の (頂点, 三角形, 色クラス名の一覧)。頂点は使う分だけに詰める。
    face_mask(三角形の中心 → bool)で、一部だけ取り出せる。force_cls で、全部の色を 1 つにできる(改造マフラー)。"""
    T = SPLIT["t_" + name]
    keep = np.ones(len(T), dtype=bool) if face_mask is None else face_mask(V_ALL[T].mean(1))
    T = T[keep]
    used, inv = np.unique(T, return_inverse=True)
    rc = RECOLOR.get(name, {})
    cls = [force_cls or rc.get(CNAMES[c], CNAMES[c]) for c in COLS["c_" + name][keep]]
    if name == "handlebars":                                     # ミラー(支柱の上・鏡)は金属の色(ユーザー「ミラーはメタルカラーにもどして」2026-12-20)
        hz = V_ALL[T].mean(1)[:, 2]
        cls = [("silver" if z > 0.80 else c) for c, z in zip(cls, hz)]
    v = V_ALL[used].copy()
    if name == "wheel":
        v[:, 0] *= WHEEL_XSCALE
    return v, inv.reshape(-1, 3), cls


def crease_verts(name, tris):
    """部品の「へりの線」の頂点(meshy_split_fivem.py の crease_<部品>。無ければ空)。"""
    key = "crease_" + name
    if key not in SPLIT.files:
        return np.zeros(0, dtype=np.int64)
    return np.unique(tris[SPLIT[key]])


# =============================================================================================
# 寸法(メートル)
# =============================================================================================
R, WW = 0.332, 0.254 * 0.6                 # 見た目の車輪(タイヤ)の半径・幅(Meshy の測定。tools/meshy_split_fivem.py)
GROUND = -R
WHEEL_DY = 0.45                      # 前輪(見た目)と、後輪(小さい・目立たない)の間の距離。後輪は y = -WHEEL_DY。2026-12-20: 0.10 → 0.45(ユーザー「走り出したら安定するように」。0.10 だと前のめり −20〜−30°)
RR, RW = 0.12, 0.06                  # 後輪(当たり判定の円板)の半径・幅
RZ = GROUND + RR                     # 後輪の中心の高さ(地面に接する)
TARGET = {"chassis": 50000, "wheel": 6000, "handlebars": 4000, "windscreen": 2200, "exhaust": 3000, "seat": 1200,
          "headlight_r": 400, "headlight_l": 400}                                         # 部品ごとの三角形の数(High LOD)
LOD_RATIO = {LODLevel.HIGH: 1.0, LODLevel.MEDIUM: 0.4, LODLevel.LOW: 0.15, LODLevel.VERYLOW: 0.05}

# =============================================================================================
# 材質(シェーダー)
# =============================================================================================
SHARED = {  # 共用テクスチャ(ゲーム側。名前だけ呼ぶ)と、自作の 4 枚(hiyoko_n56_proto_*)
    "paint": ("vehicle_paint1.sps", {"DiffuseSampler": "vehicle_generic_smallspecmap", "DirtSampler": "vehicle_genericmud_car", "SpecSampler": "vehicle_generic_alloy_silver_spec"}),
    # 色のマスの部品 = vehicle_interior2(tameigo で実機確認済み)。vehicle_mesh にしたら、ゲームで、座席が金属の色・車輪の中が透けて見えた(2026-12-20)
    "parts": ("vehicle_interior2.sps", {"DiffuseSampler": "hiyoko_n56_proto_parts", "SpecSampler": "vehicle_generic_smallspecmap"}),
    "metal": ("vehicle_mesh.sps", {"DiffuseSampler": "hiyoko_n56_proto_metal", "DirtSampler": "vehicle_genericmud_car", "BumpSampler": "blank_normal", "SpecSampler": "hiyoko_n56_proto_metal"}),
    "glass": ("vehicle_vehglass.sps", {"DiffuseSampler": "hiyoko_n56_proto_glass", "DirtSampler": "vehicle_generic_glassdirt", "SpecSampler": "hiyoko_n56_proto_parts"}),
    "tire": ("vehicle_tire.sps", {"DiffuseSampler": "hiyoko_n56_proto_parts", "DirtSampler": "vehicle_genericmud_car", "BumpSampler": "blank_normal", "SpecSampler": "hiyoko_n56_proto_parts"}),
    "plate": ("vehicle_licenseplate.sps", {"DirtSampler": "vehicle_genericmud_car", "PlateBgSampler": "plate01", "PlateBgBumpSampler": "plate01_n",
                                           "FontSampler": "vehicle_generic_plate_font", "FontNormalSampler": "vehicle_generic_plate_font_n"}),
    "lights": ("vehicle_lightsemissive.sps", {"DiffuseSampler": "hiyoko_n56_proto_lights", "DirtSampler": "vehicle_genericmud_car", "SpecSampler": "vehicle_generic_smallspecmap"}),
}
VIEW_COLORS = {"paint": (0.96, 0.77, 0.19, 1), "parts": (0.3, 0.3, 0.3, 1), "metal": (0.76, 0.78, 0.78, 1), "glass": (0.78, 0.88, 0.92, 0.35),
               "tire": (0.17, 0.17, 0.18, 1), "lights": (1.0, 0.97, 0.86, 1), "plate": (0.92, 0.92, 0.92, 1)}
MATS = {}
for key, (shader_file, samplers) in SHARED.items():
    mat = shader_mod.create_shader(shader_file)
    mat.name = f"{NAME}_{key}"
    for node in mat.node_tree.nodes:
        if hasattr(node, "texture_properties"):
            node.texture_properties.embedded = False          # テクスチャは ytd / 共用(別ファイル)
    for sampler, tex in samplers.items():
        node = mat.node_tree.nodes.get(sampler)
        if node is None:
            print("  (ノード無し)", shader_file, sampler)
            continue
        img = bpy.data.images.get(tex) or bpy.data.images.new(tex, 4, 4)
        img.filepath = f"{tex}.dds"          # Sollumz は、画像のファイル名(拡張子なし)を、テクスチャの名前として書き出す
        node.image = img
    mat.diffuse_color = VIEW_COLORS[key]
    MATS[key] = mat

# 色クラス(tools/meshy_colors.py)→ (材質, 絵のマス (x, y)。make_texture.py の PARTS / LIGHTS と同じ番号)
CLASS_MAT = {
    "body": ("paint", None), "beak": ("paint", None),        # 体 = 塗装(ゲームの主の色で変わる)。くちばしも体の一部(ユーザー決定)
    "seat": ("parts", (0, 0)), "black": ("parts", (1, 0)), "gold": ("parts", (2, 0)), "mech": ("parts", (0, 1)),
    "tire": ("tire", (3, 0)), "silver": ("metal", None), "glass": ("glass", None), "lens": ("lights", (0, 0)),
}

CM_INDEX = {m.name: i for i, m in enumerate(colmats.collisionmats)}
COLMATS = {}


def col_material(name):
    if name not in COLMATS:
        COLMATS[name] = colmats.create_collision_material_from_index(CM_INDEX[name])
    return COLMATS[name]


def cell_uv(c):
    return ((c[0] + 0.5) / 4.0, 1.0 - (c[1] + 0.5) / 4.0)


# =============================================================================================
# メッシュ: Meshy の部品 → 三角形を減らす(色の境目・縁は守る)→ 元の面から法線を写す → UV・頂点の色
# =============================================================================================
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def raw_mesh(name, verts, tris, classes):
    mats = []
    for c in classes:
        m = CLASS_MAT[c][0]
        if m not in mats:
            mats.append(m)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], tris.tolist())
    for m in mats:
        me.materials.append(MATS[m])
    mi = np.array([mats.index(CLASS_MAT[c][0]) for c in classes], dtype=np.int32)
    me.polygons.foreach_set("material_index", mi)
    me.polygons.foreach_set("use_smooth", np.ones(len(tris), dtype=bool))
    cls_attr = me.attributes.new("cls", "INT", "FACE")
    cls_attr.data.foreach_set("value", np.array([list(CLASS_MAT).index(c) for c in classes], dtype=np.int32))
    me.update()
    return me


def guard_group(obj, tris, classes, crease=None):
    """色の境目の頂点 = 減らしても動かしたくない点(頂点グループ)。
    部品の縁(となりが無い辺)は守らない: 本体の、見えない所を捨てた穴の縁まで守ると、そこから細長い三角形が扇のように出て、しわに見えた。"""
    e = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    fc = np.tile(np.array([list(CLASS_MAT).index(c) for c in classes]), 3)
    key = e[:, 0].astype(np.int64) * (tris.max() + 1) + e[:, 1]
    o = np.argsort(key, kind="stable")
    ks, fcs, es = key[o], fc[o], e[o]
    starts = np.r_[0, np.where(ks[1:] != ks[:-1])[0] + 1]
    counts = np.diff(np.r_[starts, len(ks)])
    cmin = np.minimum.reduceat(fcs, starts)
    cmax = np.maximum.reduceat(fcs, starts)
    bad = (counts == 2) & (cmin != cmax)
    verts = np.unique(es[starts[bad]])
    vg = obj.vertex_groups.new(name="guard")
    vg.add(verts.tolist(), 1.0, "REPLACE")
    if crease is not None and len(crease):                       # へりの線(タンクのふちなど)も守る = くっきり残る(2026-12-20 ユーザー「ぼこぼこ。エッジをきれいに」)
        vg.add(crease.tolist(), 1.0, "REPLACE")
    return vg


def decimated(src, ratio, name, guard=True):
    """src(元の細かいメッシュの物)を、割合 ratio まで減らし、src から法線を写した、新しいメッシュ。"""
    obj = link(bpy.data.objects.new(name + "_tmp", src.data.copy()))
    if ratio < 0.999:
        dm = obj.modifiers.new("dec", "DECIMATE")
        dm.decimate_type = "COLLAPSE"
        dm.ratio = ratio
        dm.use_collapse_triangulate = True
        if guard and "guard" in obj.vertex_groups:                # 遠くの LOD は、境目を守らない(三角形を減らすのを優先)
            dm.vertex_group = "guard"
            dm.invert_vertex_group = True                         # 目印の「外」だけを減らす(境目・縁は、ほぼそのまま)
            dm.vertex_group_factor = 1.0
    dt = obj.modifiers.new("nrm", "DATA_TRANSFER")
    dt.object = src
    dt.use_loop_data = True
    dt.data_types_loops = {"CUSTOM_NORMAL"}
    dt.loop_mapping = "POLYINTERP_NEAREST"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.name = name
    bpy.data.objects.remove(obj)
    return me


def finish_render_data(me, light_index=0):
    """UV(色のマスの真ん中 / 位置から)と、頂点の色(白。ライトは、透明度 = ライトの番号)。"""
    while len(me.uv_layers) < 3:
        me.uv_layers.new(name=f"UVMap {len(me.uv_layers)}")
    cls_attr = me.attributes.get("cls")
    cls = np.zeros(len(me.polygons), dtype=np.int32)
    if cls_attr is not None:
        cls_attr.data.foreach_get("value", cls)
    keys = list(CLASS_MAT)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    loop_poly = np.empty(len(me.loops), dtype=np.int64)
    for p in me.polygons:
        loop_poly[p.loop_start:p.loop_start + p.loop_total] = p.index
    uv = np.stack([co[lv, 0] * 0.5 + co[lv, 1] * 0.5, co[lv, 2] * 0.5], axis=1)       # 単色の材質: 位置から
    for k, c in enumerate(keys):
        cell = CLASS_MAT[c][1]
        if cell is not None:
            m = cls[loop_poly] == k
            uv[m] = cell_uv(cell)
    for layer in me.uv_layers:
        layer.data.foreach_set("uv", uv.astype(np.float32).ravel())
    ca = me.color_attributes.new(name="Color 1", type="BYTE_COLOR", domain="CORNER")
    col = np.tile(np.array([1.0, 1.0, 1.0 if light_index == 0 else 0.0, 1.0 if light_index == 0 else light_index / 255.0], dtype=np.float32), len(me.loops))
    ca.data.foreach_set("color", col)
    if cls_attr is not None:
        me.attributes.remove(cls_attr)
    me.update()
    return me


def taubin(verts, tris, classes, iters, lam=0.5, mu=-0.53, crease=None):
    """Meshy の面の、細かいさざ波(=しわに見える)を、ならす。縮めて(λ)ふくらます(μ)を交互に = 体積がほとんど減らない。
    動かすのは、体(塗装)の面だけに囲まれた点。部品の縁・ほかの色(ボルト・機械・座席)にふれる点は、動かさない。"""
    v = verts.copy()
    body = np.array([CLASS_MAT[c][0] == "paint" for c in classes])
    movable = np.ones(len(v), dtype=bool)
    movable[np.unique(tris[~body])] = False
    if crease is not None:
        movable[crease] = False                                                              # へりの線は、ならさない(丸めない)
    e = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    key = e[:, 0].astype(np.int64) * len(v) + e[:, 1]
    uk, cnt = np.unique(key, return_counts=True)
    movable[np.unique(np.stack([uk[cnt == 1] // len(v), uk[cnt == 1] % len(v)]))] = False   # 縁(となりが無い辺)
    a, b = uk // len(v), uk % len(v)
    deg = np.bincount(np.concatenate([a, b]), minlength=len(v)).astype(np.float64)[:, None]
    for _ in range(iters):
        for f in (lam, mu):
            s = np.zeros_like(v)
            np.add.at(s, a, v[b])
            np.add.at(s, b, v[a])
            avg = s / np.maximum(deg, 1)
            v[movable] += f * (avg[movable] - v[movable])
    print(f"  ならし: {iters} 回・動かした点 {int(movable.sum())} / {len(v)}・最大の移動 {np.linalg.norm(v - verts, axis=1).max() * 1000:.1f} mm")
    return v


SMOOTH_ITERS = {"chassis": 40}


def double_sided(me, mask, force_cls=None):
    """mask(三角形の中心 → bool)の三角形に、裏向きの写しを足す(法線も逆)。どちらから見ても見える。
    車輪の中(ホイール・ハブ)は、Meshy の面が 1 枚で、向きが内向きの所もあり、ゲームでは裏が描かれず、透けて見えた(2026-12-20 実機)。"""
    nv, npoly = len(me.vertices), len(me.polygons)
    co = np.empty(nv * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    tri = np.empty(npoly * 3, dtype=np.int64)
    me.polygons.foreach_get("vertices", tri)
    tri = tri.reshape(-1, 3)
    cn = np.array([c.vector[:] for c in me.corner_normals]).reshape(-1, 3, 3)
    mi = np.empty(npoly, dtype=np.int32)
    me.polygons.foreach_get("material_index", mi)
    cls = np.zeros(npoly, dtype=np.int32)
    me.attributes["cls"].data.foreach_get("value", cls)
    sel = mask(co[tri].mean(1))
    tri2 = np.vstack([tri, tri[sel][:, ::-1]])
    cn2 = np.vstack([cn, -cn[sel][:, ::-1]])
    out = bpy.data.meshes.new(me.name)
    out.from_pydata(co.tolist(), [], tri2.tolist())
    for m in me.materials:
        out.materials.append(m)
    out.polygons.foreach_set("material_index", np.concatenate([mi, mi[sel]]))
    out.polygons.foreach_set("use_smooth", np.ones(len(tri2), dtype=bool))
    if force_cls is not None:                                        # 裏の写しの色を 1 つに(本体の内張り = 黒)
        fk = list(CLASS_MAT).index(force_cls)
        mname = CLASS_MAT[force_cls][0]
        if MATS[mname].name not in [m.name for m in out.materials]:
            out.materials.append(MATS[mname])
        mslot = [m.name for m in out.materials].index(MATS[mname].name)
        out.polygons.foreach_set("material_index", np.concatenate([mi, np.full(int(sel.sum()), mslot, dtype=np.int32)]))
        add_cls = np.full(int(sel.sum()), fk, dtype=np.int32)
    else:
        add_cls = cls[sel]
    a = out.attributes.new("cls", "INT", "FACE")
    a.data.foreach_set("value", np.concatenate([cls, add_cls]))
    out.normals_split_custom_set(cn2.reshape(-1, 3).tolist())
    out.update()
    bpy.data.meshes.remove(me)
    return out


HOLE_LINING_R = 0.12                                               # 穴の縁から、この距離(m)までの面に、内張りを付ける


def near_holes(me, radius):
    """me の穴(となりの無い辺)の頂点から radius 以内に中心がある三角形 → bool の関数。"""
    from mathutils import kdtree
    e = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    tri = np.empty(len(me.polygons) * 3, dtype=np.int64)
    me.polygons.foreach_get("vertices", tri)
    tri = tri.reshape(-1, 3)
    key = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
    k = key[:, 0] * len(me.vertices) + key[:, 1]
    u, c = np.unique(k, return_counts=True)
    bv = np.unique(np.concatenate([u[c == 1] // len(me.vertices), u[c == 1] % len(me.vertices)]))
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    kd = kdtree.KDTree(len(bv))
    for i, v in enumerate(bv):
        kd.insert(co[v], i)
    kd.balance()

    def mask(cen):
        return np.array([kd.find(tuple(p))[2] < radius for p in cen])
    return mask


WHEEL_INNER = lambda c: np.hypot(c[:, 1], c[:, 2]) < 0.212         # noqa: E731  車輪の中(タイヤより内がわ)


def meshy_lods(name, pname, light_index=0, face_mask=None, force_cls=None, target=None):
    """Meshy の部品 → LOD ごとのメッシュ {LODLevel: mesh}。"""
    verts, tris, classes = part(pname, face_mask, force_cls)
    crease = crease_verts(pname, tris) if face_mask is None else np.zeros(0, dtype=np.int64)
    if SMOOTH_ITERS.get(pname):
        verts = taubin(verts, tris, classes, SMOOTH_ITERS[pname], crease=crease)
    src = link(bpy.data.objects.new(name + "_src", raw_mesh(name + "_src", verts, tris, classes)))
    guard_group(src, tris, classes, crease)
    base = min(1.0, (target or TARGET[pname]) / max(len(tris), 1))
    out = {}
    for lv, r in LOD_RATIO.items():
        me = decimated(src, base * r, f"{name}_{lv.name.lower()}", guard=(r >= 0.99))
        if pname == "wheel":
            me = double_sided(me, WHEEL_INNER)
        if pname == "chassis":                                       # 本体の穴(車輪のまわり・車軸の所など)のまわりに、黒い内張り(ユーザー「ボディの中身を埋めて」)
            me = double_sided(me, near_holes(me, HOLE_LINING_R), force_cls="black")
        out[lv] = finish_render_data(me, light_index)
    print(f"  {name}: 元の三角形 {len(tris)} → High {len(out[LODLevel.HIGH].polygons)}・Very low {len(out[LODLevel.VERYLOW].polygons)}")
    me_src = src.data
    bpy.data.objects.remove(src)
    bpy.data.meshes.remove(me_src)
    return out


# =============================================================================================
# 位置(Meshy の測定。tools/meshy_split_fivem.py の出力から)
# =============================================================================================
def centroid(pname, mask=None):
    v, t, _ = part(pname)
    c = v[t].mean(1)
    if mask is not None:
        c = c[mask(c)]
    return c.mean(0)


EYE = SPLIT["eye_c"]                                            # [右(+X), 左(-X)]
_grip_mask = lambda s: (lambda c: (np.sign(c[:, 0]) == s) & (np.abs(c[:, 0]) > 0.30) & (c[:, 2] < 0.76))  # noqa: E731
GRIP_R, GRIP_L = centroid("handlebars", _grip_mask(1)), centroid("handlebars", _grip_mask(-1))
_ev, _et, _ = part("exhaust")
_ec = _ev[_et].mean(1)
EXH = {}
for s in (1, -1):
    e = _ec[np.sign(_ec[:, 0]) == s]
    EXH[s] = e[e[:, 1] < e[:, 1].min() + 0.015].mean(0)       # マフラーの出口(煙の出る所)
SEAT = centroid("seat")
SCREEN = centroid("windscreen")
_cv, _ct, _ = part("chassis")
CH_C = _cv[_ct].mean(1)
_cn = np.cross(_cv[_ct[:, 1]] - _cv[_ct[:, 0]], _cv[_ct[:, 2]] - _cv[_ct[:, 0]])
CH_N = _cn / (np.linalg.norm(_cn, axis=1, keepdims=True) + 1e-12)


def surface(target, axis, sign, tol=0.012):
    """target の近く(ほかの 2 つの軸で tol 以内)で、axis の向き(sign)にいちばん外の、本体の表面の点と、外向きの法線。"""
    o = [i for i in range(3) if i != axis]
    m = (np.abs(CH_C[:, o[0]] - target[o[0]]) < tol) & (np.abs(CH_C[:, o[1]] - target[o[1]]) < tol) & (CH_N[:, axis] * sign > 0.2)
    idx = np.where(m)[0]
    k = idx[np.argmax(CH_C[idx, axis] * sign)]
    near = idx[np.linalg.norm(CH_C[idx] - CH_C[k], axis=1) < tol * 1.5]
    n = CH_N[near].mean(0)
    return Vector(CH_C[k]), Vector(n).normalized()


LIGHT_SPOTS = {  # 名前: (表面を探す点, 軸, 向き, 半径, 色のマス)。尾の横 = 後ろのウインカー、羽の前 = 前のウインカー
    "indicator_lr": ((0.0, -0.63, 0.50), 0, -1, 0.018, (2, 0)),
    "indicator_rr": ((0.0, -0.63, 0.50), 0, 1, 0.018, (2, 0)),
    "indicator_lf": ((0.0, 0.47, 0.57), 0, -1, 0.018, (2, 0)),   # ほっぺ(目の下・口の角のうしろ。ユーザー 2026-12-20「前のウインカーを、ほっぺに」)
    "indicator_rf": ((0.0, 0.47, 0.57), 0, 1, 0.018, (2, 0)),
}
LIGHT_POS = {}
for nm, (tg, ax, sg, rad, cell) in LIGHT_SPOTS.items():
    LIGHT_POS[nm] = surface(tg, ax, sg)
    print(f"  {nm}: 表面 {tuple(round(x, 3) for x in LIGHT_POS[nm][0])}・向き {tuple(round(x, 2) for x in LIGHT_POS[nm][1])}")

# テールランプ = 尾の先に、横長の 1 つ(ユーザー指示 2026-12-20)。中身は、左半分 = taillight_l・右半分 = taillight_r(ゲームは左右のテールが要る)
TAIL_P, _ = surface((0.0, 0.0, 0.555), 1, -1)
TAIL_N = Vector((0.0, -1.0, 0.0))
TAIL_R = (0.042, 0.013, 0.016)                      # 横の半径・縦の半径・奥行き(半分は本体にうまる)
print(f"  テールランプ: 尾の先 {tuple(round(x, 3) for x in TAIL_P)}")

# =============================================================================================
# 骨 (名前, 親, 位置, 物理)。位置は世界の座標(原点 = 前輪の中心)
# =============================================================================================
BONES = [
    ("chassis", None, (0.0, 0.0, 0.0), True),
    ("seat_f", "chassis", (0.0, float(SEAT[1]), 0.52), False),
    ("engine", "chassis", (0.0, -0.05, -0.02), False),
    ("exhaust", "chassis", tuple(EXH[1]), False),
    ("exhaust_2", "chassis", tuple(EXH[-1]), False),
    ("misc_a", "chassis", (0.0, -0.55, 0.30), False),                       # マフラーの模型(改造で取りかえるとき、この骨ごと消す)
    ("petroltank", "chassis", (0.0, 0.10, 0.45), False),
    ("handlebars", "chassis", (0.0, float((GRIP_R[1] + GRIP_L[1]) / 2), float((GRIP_R[2] + GRIP_L[2]) / 2)), False),
    ("hbgrip_l", "handlebars", tuple(GRIP_L), False),
    ("hbgrip_r", "handlebars", tuple(GRIP_R), False),
    ("forks_u", "chassis", (0.0, 0.0, 0.25), False),
    ("forks_l", "forks_u", (0.0, 0.0, 0.25), False),
    ("wheel_lf", "forks_l", (0.0, 0.0, 0.0), True),
    ("bikedisc_f", "wheel_lf", (0.0, 0.0, 0.0), False),                     # 本物のバイクと同じ(子の骨があると、車輪の骨に Unk0 が付く)
    ("swingarm", "chassis", (0.0, -0.42, -0.04), False),
    ("wheel_lr", "swingarm", (0.0, -WHEEL_DY, RZ), True),
    ("bikedisc_r", "wheel_lr", (0.0, -WHEEL_DY, RZ), False),
    ("windscreen", "chassis", tuple(SCREEN), True),
    ("headlight_l", "chassis", tuple(EYE[1]), False),
    ("headlight_r", "chassis", tuple(EYE[0]), False),
    ("taillight_l", "chassis", tuple(TAIL_P + Vector((-0.025, 0.0, 0.0))), False),
    ("taillight_r", "chassis", tuple(TAIL_P + Vector((0.025, 0.0, 0.0))), False),
] + [(nm, "chassis", tuple(LIGHT_POS[nm][0]), False) for nm in LIGHT_SPOTS] + [
    ("chassis_dummy", "chassis", (0.0, 0.0, 0.0), True),
]
BONE_POS = {n: Vector(p) for n, _, p, _ in BONES}
LIGHT_INDEX = {   # 頂点の色の「透明度」= ライトの番号(ゲームの本物の車の頂点を読んで確認した値)
    "headlight_l": 1, "headlight_r": 2, "taillight_l": 3, "taillight_r": 4,
    "indicator_lf": 5, "indicator_rf": 6, "indicator_lr": 7, "indicator_rr": 8,
}

arm_data = bpy.data.armatures.new(f"{NAME}.skel")
frag = bh.create_blender_object(SollumType.FRAGMENT, NAME, arm_data)
bpy.context.view_layer.objects.active = frag
bpy.ops.object.mode_set(mode="EDIT")
for name, parent, pos, physics in BONES:
    b = arm_data.edit_bones.new(name)
    b.head = pos
    b.tail = (pos[0], pos[1] + 0.05, pos[2])
    b.roll = 0.0
    if parent:
        b.parent = arm_data.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")
for name, parent, pos, physics in BONES:
    bone = arm_data.bones[name]
    bone.sollumz_use_physics = physics
    dh.set_recommended_bone_properties(bone)

# 本物のバイク(bati)の forks_u / forks_l は、移動と拡大縮小もできる(サスペンションの縮み)。Sollumz の表には無いので足す
for name in ("forks_u", "forks_l"):
    have = {f.name for f in arm_data.bones[name].bone_properties.flags}
    for flag_name in ("TransX", "TransY", "TransZ", "ScaleX", "ScaleY", "ScaleZ"):
        if flag_name not in have:
            arm_data.bones[name].bone_properties.flags.add().name = flag_name

drawable = bh.create_empty_object(SollumType.DRAWABLE, f"{NAME}.mesh")
drawable.parent = frag
composite = bh.create_empty_object(SollumType.BOUND_COMPOSITE, f"{NAME}.col")
composite.parent = frag


def add_model(name, lods, bone=None, copy_to=None, frag_obj=None, drawable_obj=None):
    frag_o = frag_obj or frag
    if not isinstance(lods, dict):
        lods = {lv: lods for lv in LOD_RATIO}
    me = lods[LODLevel.HIGH]
    obj = bh.create_blender_object(SollumType.DRAWABLE_MODEL, name, me)
    for lv, m in lods.items():
        obj.sz_lods.get_lod(lv).mesh = m
    obj.sz_lods.active_lod_level = LODLevel.HIGH
    obj.parent = drawable_obj or drawable
    for mat in me.materials:
        mat_mod.post_create_shader_update_object(obj, mat)
    if copy_to:
        obj.sollumz_is_physics_child_mesh = True                  # 車輪の見た目(これが無いと、車輪の絵が書き出されない)
        bh.add_child_of_bone_constraint(obj, frag_o, copy_to)     # 車輪: 骨の動きをそのまま写す
    else:
        for lv, m in lods.items():                                # どの LOD のメッシュも、同じ頂点グループ名で、骨に付ける
            obj.sz_lods.active_lod_level = lv
            obj.vertex_groups.clear()                             # 減らすときの目印(guard)を消す
            vg = obj.vertex_groups.new(name=bone)
            vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
        obj.sz_lods.active_lod_level = LODLevel.HIGH
        bh.add_armature_modifier(obj, frag_o)
    return obj


# =============================================================================================
# 小さな部品: ライトのドーム(テール・ウインカー)・後輪(隠れる)
# =============================================================================================
def frame_from_z(z):
    z = Vector(z).normalized()
    x = Vector((0, 0, 1)).cross(z)
    if x.length < 1e-6:
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed()


def dome_mesh(name, p, nrm, radius, cell, light_index, n=16):
    """表面の点 p に、外向き nrm の、ドーム形のレンズ(奥の 40% は本体にうまる)。"""
    F = frame_from_z(nrm)
    bm = bmesh.new()
    prof = [(-0.4, 1.0), (0.0, 1.0), (0.25, 0.93), (0.45, 0.72), (0.55, 0.40)]
    rings = []
    for h, q in prof:
        rings.append([bm.verts.new(p + F @ Vector((radius * q * math.cos(2 * math.pi * k / n), radius * q * math.sin(2 * math.pi * k / n), h * radius))) for k in range(n)])
    apex = bm.verts.new(p + F @ Vector((0, 0, 0.6 * radius)))
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(n):
            bm.faces.new([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]])
    for k in range(n):
        bm.faces.new([rings[-1][k], rings[-1][(k + 1) % n], apex])
    bm.faces.new(rings[0][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(MATS["lights"])
    finish_render_data(me, light_index)
    for layer in me.uv_layers:
        layer.data.foreach_set("uv", np.tile(np.array(cell_uv(cell), dtype=np.float32), len(me.loops)))
    return me


def tail_half_mesh(name, side, light_index, nlon=32, nlat=12):
    """横長のテールレンズ(平たいだ円体。中心は表面より少し奥)の、左(side=-1)か右(+1)の半分。2 つ合わせて 1 つのレンズ。"""
    a, b, c = TAIL_R
    C = TAIL_P - TAIL_N * (c * 0.4)
    bm = bmesh.new()
    rings = []
    for k in range(1, nlat):
        lat = math.pi / 2 - math.pi * k / nlat
        rings.append([bm.verts.new(C + Vector((a * math.cos(lat) * math.cos(2 * math.pi * j / nlon), -c * math.sin(lat),
                                                b * math.cos(lat) * math.sin(2 * math.pi * j / nlon)))) for j in range(nlon)])
    top, bot = bm.verts.new(C + Vector((0, -c, 0))), bm.verts.new(C + Vector((0, c, 0)))
    faces = []
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for j in range(nlon):
            faces.append([r0[j], r0[(j + 1) % nlon], r1[(j + 1) % nlon], r1[j]])
    for j in range(nlon):
        faces.append([top, rings[0][(j + 1) % nlon], rings[0][j]])
        faces.append([bot, rings[-1][j], rings[-1][(j + 1) % nlon]])
    for f in faces:
        cx = sum(v.co.x for v in f) / len(f) - C.x
        if cx * side > 0:
            bm.faces.new(f)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(MATS["lights"])
    finish_render_data(me, light_index)
    for layer in me.uv_layers:
        layer.data.foreach_set("uv", np.tile(np.array(cell_uv((1, 0)), dtype=np.float32), len(me.loops)))
    return me


WELL_HUB = 0.0                                        # 壁の内がわの端(車軸から)
WELL_R, WELL_W = 0.35, 0.15                           # タイヤハウス: 半径(タイヤ 0.332 + すき間)・半分の幅(細いタイヤ ±0.076 + すき間)


def shell_radius(x0, phi_deg, tol_x=0.025, tol_deg=2.5, rmin=WELL_R + 0.005, rmax=0.55):
    """車軸から見て、角度 phi(0 = 前・90 = 真上)の向き・横の位置 x0 で、いちばん近い本体の殻までの距離(無ければ None)。"""
    r = np.hypot(CH_C[:, 1], CH_C[:, 2])
    ang = np.degrees(np.arctan2(CH_C[:, 2], CH_C[:, 1]))
    d = np.abs((ang - phi_deg + 180) % 360 - 180)
    m = (np.abs(CH_C[:, 0] - x0) < tol_x) & (d < tol_deg) & (r > rmin) & (r < rmax)
    return float(r[m].min()) if m.any() else None


def wheelhouse_mesh(step=3.0):
    """車輪を包む、黒いアーチ(屋根)と左右の壁(ユーザー 2026-12-20「タイヤが無い状態の中身を埋めて」)。
    角度ごとに本体の殻までの距離を測り、殻がある角度だけアーチを張り、壁は殻の 1 cm 手前まで(本体の外にはみ出さない)。両面(頂点は別)。"""
    phis = np.arange(-30.0, 210.0 + 1e-6, step)
    cover = []
    for ph in phis:
        rc = shell_radius(0.0, ph, tol_x=WELL_W)
        rl, rr = shell_radius(-WELL_W, ph), shell_radius(WELL_W, ph)
        if rc is not None and rl is not None and rr is not None:
            cover.append((ph, rl, rr))
    V, F = [], []

    def quad(a, b, c, d):
        o = len(V)
        V.extend([a, b, c, d])
        F.extend([(o, o + 1, o + 2), (o, o + 2, o + 3)])
        o = len(V)
        V.extend([a, b, c, d])                                     # 裏(頂点は別 = 光の当たり方が混ざらない)
        F.extend([(o, o + 2, o + 1), (o, o + 3, o + 2)])

    def pt(x, r, ph):
        return (x, r * math.cos(math.radians(ph)), r * math.sin(math.radians(ph)))
    for (p0, l0, r0), (p1, l1, r1) in zip(cover[:-1], cover[1:]):
        if p1 - p0 > step * 1.5:                                     # 殻が切れている所はつながない
            continue
        quad(pt(-WELL_W, WELL_R, p0), pt(WELL_W, WELL_R, p0), pt(WELL_W, WELL_R, p1), pt(-WELL_W, WELL_R, p1))            # アーチ
        for sx, a0, a1 in ((-1, l0, l1), (1, r0, r1)):                                                                         # 壁
            h0, h1 = min(max(a0 - 0.01, WELL_R), WELL_R + 0.12), min(max(a1 - 0.01, WELL_R), WELL_R + 0.12)   # 壁は最大 12 cm
            # 壁は、車軸(中心)から殻まで 1 枚(タイヤの左右を囲うカバー。ユーザー「タイヤの周りがカバーになるように、ボディに壁を」)
            quad(pt(sx * WELL_W, WELL_HUB, p0), pt(sx * WELL_W, h0, p0), pt(sx * WELL_W, h1, p1), pt(sx * WELL_W, WELL_HUB, p1))
    print(f"  タイヤハウス: 角度 {cover[0][0]:.0f}〜{cover[-1][0]:.0f} 度・{len(F)} 三角形")
    me = raw_mesh("wheelhouse", np.array(V), np.array(F, dtype=np.int64), ["black"] * len(F))
    me.polygons.foreach_set("use_smooth", np.zeros(len(F), dtype=bool))
    return finish_render_data(me)


PLATE_Y, PLATE_HW, PLATE_Z = -0.705, 0.085, (0.405, 0.475)   # ナンバー: 尾の先の下・テールランプの下(ユーザー 2026-12-20)。幅 ±0.085 = マフラーの先(x ±0.09〜)に当たらない


def plate_mesh():
    """ナンバープレート(後ろ向き)+ 1 mm うしろに黒い裏板。UV は bati のナンバーをまねた(UV0 = 四隅・UV1 = 文字の場所)。"""
    x0, x1, z0, z1, y = -PLATE_HW, PLATE_HW, PLATE_Z[0], PLATE_Z[1], PLATE_Y
    # 後ろ(−y)から見ると、左 = −x。表(ナンバー)は、後ろから見て 左下 → 右下 → 右上 → 左上(反時計回り)= 面が後ろ向き。
    # 2026-12-20: はじめ逆順にして、面が前向き = 後ろから見えず、ゲームのナンバーが出なかった(書き出した法線 (0, +1, 0) で確認)
    V = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1),
         (x1, y + 0.001, z0), (x0, y + 0.001, z0), (x0, y + 0.001, z1), (x1, y + 0.001, z1)]   # 裏板(前向き)
    me = bpy.data.meshes.new("plate")
    me.from_pydata(V, [], [(0, 1, 2, 3), (4, 5, 6, 7)])
    me.materials.append(MATS["plate"])
    me.materials.append(MATS["parts"])
    me.polygons[1].material_index = 1
    for poly in me.polygons:
        poly.use_smooth = False
    me.update()
    finish_render_data(me)
    uv0 = [(0, 0), (1, 0), (1, 1), (0, 1)]
    uv1 = [(0.283, 0.4161), (0.4145, 0.4161), (0.4145, 0.4932), (0.283, 0.4932)]
    for li, layer in enumerate(me.uv_layers):
        for k, loop in enumerate(me.polygons[0].loop_indices):
            layer.data[loop].uv = uv1[k] if li == 1 else uv0[k]
        for loop in me.polygons[1].loop_indices:
            layer.data[loop].uv = cell_uv((1, 0))                         # 裏板 = 黒
    return me


def wheel_rear_mesh():
    """後輪(物理のためだけ)。ごく小さな部品(半径 6 mm)。骨の位置はタイヤのゴムの中なので、見えない。"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.006, radius2=0.006, depth=0.02,
                          matrix=Matrix.Translation((0.0, -WHEEL_DY, RZ)) @ Matrix.Rotation(math.radians(90), 4, "Y"))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("wheel_lr.child")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS["tire"])
    finish_render_data(me)
    for layer in me.uv_layers:
        layer.data.foreach_set("uv", np.tile(np.array(cell_uv((3, 0)), dtype=np.float32), len(me.loops)))
    return me


# =============================================================================================
# 作る
# =============================================================================================
add_model("chassis", meshy_lods("chassis", "chassis"), bone="chassis")
add_model("seat", meshy_lods("seat", "seat"), bone="chassis")
add_model("exhaust", meshy_lods("exhaust", "exhaust"), bone="misc_a")
add_model("windscreen", meshy_lods("windscreen", "windscreen"), bone="windscreen")
add_model("handlebars", meshy_lods("handlebars", "handlebars"), bone="handlebars")
add_model("headlight_l", meshy_lods("headlight_l", "headlight_l", LIGHT_INDEX["headlight_l"]), bone="headlight_l")
add_model("headlight_r", meshy_lods("headlight_r", "headlight_r", LIGHT_INDEX["headlight_r"]), bone="headlight_r")
for nm, (tg, ax, sg, rad, cell) in LIGHT_SPOTS.items():
    p, nrm = LIGHT_POS[nm]
    add_model(nm, dome_mesh(nm, p, nrm, rad, cell, LIGHT_INDEX[nm]), bone=nm)
add_model("taillight_l", tail_half_mesh("taillight_l", -1, LIGHT_INDEX["taillight_l"]), bone="taillight_l")
add_model("taillight_r", tail_half_mesh("taillight_r", 1, LIGHT_INDEX["taillight_r"]), bone="taillight_r")
# 車輪: ゲームのバイク(bati)と同じ作り(2026-12-20 実機で、車輪の子の部品のホイールが描かれなかった)
#   ホイール + ハブ = 体の部品(skinned)を、骨 bikedisc_f(車輪と一緒に回る)に付ける(子に入れると、ゲームで描かれなかった)
#   タイヤ = 車輪の子(wheel_lf.child)だけ(実機で描かれた。体にもタイヤを入れると、2 つ重なって、まだらになった)
add_model("wheel", meshy_lods("wheel", "wheel", face_mask=lambda c: np.hypot(c[:, 1], c[:, 2]) < 0.212, target=4000), bone="bikedisc_f")
add_model("wheelhouse", wheelhouse_mesh(), bone="chassis")
add_model("plate", plate_mesh(), bone="chassis")
add_model("wheel_lf.child", meshy_lods("wheel_lf.child", "wheel", face_mask=lambda c: np.hypot(c[:, 1], c[:, 2]) >= 0.212, target=4000), copy_to="wheel_lf")
add_model("wheel_lr.child", wheel_rear_mesh(), copy_to="wheel_lr")


# =============================================================================================
# 当たり判定(骨ごと。形は、骨の位置を原点にした座標)
# =============================================================================================
def add_bound(name, sollum_type, me, bone, mass, local_done=False):
    if not local_done:
        me.transform(Matrix.Translation(-BONE_POS[bone]))
    obj = bh.create_blender_object(sollum_type, name, me)
    obj.parent = composite
    bh.add_child_of_bone_constraint(obj, frag, bone)
    obj.child_properties.mass = mass
    return obj


def boxes_mesh(name, boxes, mat):
    bm = bmesh.new()
    for x0, x1, y0, y1, z0, z1 in boxes:
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal(((x1 - x0), (y1 - y0), (z1 - z0), 1)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = False
    return me


def region_box(c, mask, inset):
    q = c[mask]
    lo, hi = np.percentile(q, 1, axis=0) + inset, np.percentile(q, 99, axis=0) - inset
    return (float(lo[0]), float(hi[0]), float(lo[1]), float(hi[1]), float(lo[2]), float(hi[2]))


CM, CG_W = col_material("CAR_METAL"), col_material("CAR_GLASS_WEAK")
C = CH_C
_hd = (((C - np.array([0.0, 0.388, 0.644])) / np.array([0.215, 0.225, 0.225])) ** 2).sum(1) ** 0.5   # 頭のだ円体(meshy_stage2.HEAD_C / HEAD_R)
chassis_boxes = [
    region_box(C, (C[:, 1] > -0.40) & (C[:, 1] < 0.60) & (C[:, 2] < 0.62) & (np.abs(C[:, 0]) < 0.28), 0.02),     # 胴体
    region_box(C, _hd < 1.10, 0.02),                                                                         # 頭
    region_box(C, (C[:, 1] < -0.42) & (np.abs(C[:, 0]) < 0.12) & (C[:, 2] > 0.25), 0.01),                     # 尾
]
for s in (-1, 1):                                                                                            # 羽
    x0, x1, y0, y1, z0, z1 = region_box(C, (C[:, 0] * s > 0.26) & (C[:, 2] > 0.05) & (C[:, 2] < 0.62) & (C[:, 1] > -0.30) & (C[:, 1] < 0.55), 0.01)
    chassis_boxes.append((min(x0, x1), max(x0, x1), y0, y1, z0, z1))
for b in chassis_boxes:
    print("  当たり判定の箱:", tuple(round(x, 3) for x in b))
add_bound("chassis.col", SollumType.BOUND_GEOMETRY, boxes_mesh("chassis.col", chassis_boxes, CM), "chassis", 160.0)
_sv, _st, _ = part("windscreen")
_sc = _sv[_st].mean(1)
add_bound("windscreen.col", SollumType.BOUND_GEOMETRY, boxes_mesh("windscreen.col", [region_box(_sc, _sc[:, 2] > 0.80, 0.0)], CG_W), "windscreen", 1.0)

for w, rad, wid, mass in (("wheel_lf", R, WW, 22.0), ("wheel_lr", RR, RW, 11.0)):
    me = bpy.data.meshes.new(w + ".col")
    me.materials.append(col_material("DEFAULT"))
    obj = add_bound(w + ".col", SollumType.BOUND_DISC, me, w, mass, local_done=True)
    create_disc = getattr(boundhelper, "create_disc", None) or getattr(meshhelper, "create_disc", None)
    create_disc(obj.data, radius=rad, length=wid)

lo, hi = C.min(0), C.max(0)
add_bound("chassis_dummy.col", SollumType.BOUND_BOX, boxes_mesh("chassis_dummy.col", [(-0.30, 0.30, float(lo[1]) + 0.02, float(hi[1]) - 0.02, -0.05, 0.60)], CM),
          "chassis_dummy", 380.0)

# =============================================================================================
# 保存と書き出し
# =============================================================================================
tri_total = 0
for o in bpy.data.objects:
    if o.type == "MESH" and o.sollum_type == SollumType.DRAWABLE_MODEL:
        t = sum(len(p.vertices) - 2 for p in o.sz_lods.get_lod(LODLevel.HIGH).mesh.polygons)
        tri_total += t
        print(f"  モデル {o.name}: 三角形 {t}")
print(f"三角形の合計(High LOD): {tri_total}")

if BLEND:
    BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    print("BLEND:", BLEND)

es = bpy.context.preferences.addons[SZ].preferences.export_settings
es.target_versions = {"GEN8"}
es.target_formats = {"CWXML"}
es.limit_to_selected = True
es.exclude_skeleton = False
bpy.ops.object.select_all(action="DESELECT")
frag.select_set(True)
bpy.context.view_layer.objects.active = frag
print("EXPORT:", bpy.ops.sollumz.export_assets(directory=str(OUT)))


# =============================================================================================
# 改造マフラー(ユーザー「マフラーをカスタムできるように」2026-12-20)
#   改造の部品 = 別の .yft(体と同じ骨組み + マフラーの形を chassis の骨に付けたもの)。data/carcols.meta の改造キットが、名前で呼ぶ。
#   付けると、元のマフラー(骨 misc_a)は消える(carcols.meta の turnOffBones)。
# =============================================================================================
CAN_A, CAN_B = 0.155, (-0.44, 0.252)                 # 元のマフラーの筒: 中心の x・始まり (y, z)。後ろへ行くほど上がる
CAN_DIR = Vector((0.0, -0.95, 0.31)).normalized()    # 筒の向き(元の筒: y -0.45 → -0.74 で、z 0.25 → 0.35)


def frustum(p0, p1, r0, r1, cls, n=24):
    """p0 → p1 の、ふたつきの円すい台(頂点・三角形・色)。"""
    p0, p1 = Vector(p0), Vector(p1)
    ax = (p1 - p0).normalized()
    u = ax.orthogonal().normalized()
    w = ax.cross(u)
    ring = lambda c, r: [c + (u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * r for k in range(n)]  # noqa: E731
    vs = ring(p0, r0) + ring(p1, r1) + [p0, p1]
    tr = []
    for k in range(n):
        k2 = (k + 1) % n
        tr += [(k, k2, n + k2), (k, n + k2, n + k), (2 * n, k2, k), (2 * n + 1, n + k, n + k2)]
    return np.array([tuple(v) for v in vs]), np.array(tr, dtype=np.int64), [cls] * len(tr)


def proc_mesh(name, pieces):
    """部品(頂点・三角形・色)を合わせて、1 つのメッシュに(全 LOD 共用)。"""
    V, T, C, off = [], [], [], 0
    for v, t, c in pieces:
        V.append(v)
        T.append(t + off)
        C += c
        off += len(v)
    me = raw_mesh(name, np.vstack(V), np.vstack(T), C)
    # 外向きにそろえる(円すい台の向きは、作り方で決まらないので)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    return finish_render_data(me)


def can_pieces(kind):
    out = []
    for s in (1, -1):
        p0 = Vector((s * CAN_A, CAN_B[0], CAN_B[1]))
        if kind == "short":                                         # 短い黒い筒 + 銀の口
            p1 = p0 + CAN_DIR * 0.17
            out.append(frustum(p0, p1, 0.050, 0.050, "black"))
            out.append(frustum(p1, p1 + CAN_DIR * 0.025, 0.044, 0.042, "silver"))
        else:                                                       # メガホン(金。先が広がる)
            p1 = p0 + CAN_DIR * 0.36
            out.append(frustum(p0, p1, 0.034, 0.078, "gold"))
            out.append(frustum(p1 - CAN_DIR * 0.004, p1 + CAN_DIR * 0.002, 0.070, 0.070, "black"))
    return out


PIPE_ONLY = lambda c: c[:, 1] > -0.45                               # noqa: E731  元のマフラーの「管」の所(筒の前)
MODS = [
    ("hiyoko_n56_proto_exh_1", "Chrome Exhaust", "chrome"),
    ("hiyoko_n56_proto_exh_2", "Short Exhaust", "short"),
    ("hiyoko_n56_proto_exh_3", "Megaphone Exhaust", "mega"),
]
BUILD_EXHAUST_MODS = False                                          # ユーザー「マフラーの改造は、いったんなし」(2026-12-20)。戻すときは True + doc の手順
for mod_name, label, kind in (MODS if BUILD_EXHAUST_MODS else []):
    if kind == "chrome":
        lods = meshy_lods(mod_name, "exhaust", force_cls="silver")
    else:
        pipe_lods = meshy_lods(mod_name + "_pipe", "exhaust", face_mask=PIPE_ONLY, force_cls="black", target=1500)
        can = proc_mesh(mod_name + "_can", can_pieces(kind))
        lods = {}
        for lv, pm in pipe_lods.items():                             # 管(Meshy)+ 筒(作った形)を、LOD ごとに 1 つに
            o1 = link(bpy.data.objects.new("t1", pm.copy()))
            o2 = link(bpy.data.objects.new("t2", can.copy()))
            bpy.ops.object.select_all(action="DESELECT")
            o1.select_set(True)
            o2.select_set(True)
            bpy.context.view_layer.objects.active = o1
            bpy.ops.object.join()
            lods[lv] = o1.data
            lods[lv].name = f"{mod_name}_{lv.name.lower()}"
            bpy.data.objects.remove(o1)
    arm_m = arm_data.copy()
    arm_m.name = f"{mod_name}.skel"
    frag_m = bh.create_blender_object(SollumType.FRAGMENT, mod_name, arm_m)
    draw_m = bh.create_empty_object(SollumType.DRAWABLE, f"{mod_name}.mesh")
    draw_m.parent = frag_m
    add_model(mod_name, lods, bone="chassis", frag_obj=frag_m, drawable_obj=draw_m)
    bpy.ops.object.select_all(action="DESELECT")
    frag_m.select_set(True)
    bpy.context.view_layer.objects.active = frag_m
    print(f"EXPORT {mod_name} ({label}):", bpy.ops.sollumz.export_assets(directory=str(OUT)))
if BLEND:                                                            # 改造マフラーも入った確認用の .blend(render_preview.py --mod で見る)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND.with_name(BLEND.stem + "_mods.blend")))
