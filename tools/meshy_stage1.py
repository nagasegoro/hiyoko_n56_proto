"""Meshy の .glb → この車の座標に合わせ、外から見える面だけを残す(段階 1)。画面なしの Blender で動かす。
  座標: 前 = +Y・左 = -X・上 = +Z・原点 = 車輪の中心・車輪の半径 = 0.33 m(ゲームの bati と同じ)
  外から見える面 = 多くの方向から、平行な光線を当てて、最初に当たる面(+ そのまわり 2 周)。内がわの機械(エンジンなど)を捨てて、三角形を節約する。
使い方: blender -b -P tools/meshy_stage1.py -- <入力.glb> <出力.npz>
出力: v(頂点・変換ずみ)・t(三角形)・vis(外から見える面 = True)
"""
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

src, dst = Path(sys.argv[sys.argv.index("--") + 1]).resolve(), Path(sys.argv[sys.argv.index("--") + 2]).resolve()

WHEEL_CENTER = np.array([0.0, 0.026, -0.399])       # Meshy の座標(Blender に取り込み、前 = +Y に回したあと)での、車輪の中心(実測。円の当てはめ)
WHEEL_R_SRC = 0.420                                  # 同・タイヤの外側の半径
SCALE = 0.33 / WHEEL_R_SRC                           # 車輪の半径を 0.33 m に
CELL = 0.005                                         # 光線の間隔(m)
NDIR = 48                                            # 光線の方向の数

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=str(src))
ob = next(o for o in bpy.data.objects if o.type == "MESH")
me = ob.data
v = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get("co", v)
v = v.reshape(-1, 3)
me.calc_loop_triangles()
t = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
me.loop_triangles.foreach_get("vertices", t)
t = t.reshape(-1, 3)
v = np.stack([v[:, 1], -v[:, 0], v[:, 2]], axis=1)              # Meshy の顔(-x)→ +Y
v = ((v - WHEEL_CENTER) * SCALE).astype(np.float32)
print("頂点", len(v), "三角形", len(t), "bbox", v.min(0).round(3), v.max(0).round(3))

bvh = BVHTree.FromPolygons([tuple(p) for p in v], [tuple(f) for f in t])
ctr = (v.min(0) + v.max(0)) / 2
radius = float(np.linalg.norm(v.max(0) - v.min(0)) / 2) + 0.2
vis = np.zeros(len(t), dtype=bool)

golden = np.pi * (3 - np.sqrt(5))
t0 = time.time()
total = 0
for k in range(NDIR):
    z = 1 - 2 * (k + 0.5) / NDIR
    r = np.sqrt(1 - z * z)
    d = np.array([r * np.cos(golden * k), r * np.sin(golden * k), z])
    a = np.cross(d, [0, 0, 1.0])
    if np.linalg.norm(a) < 1e-3:
        a = np.cross(d, [1.0, 0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(d, a)
    pu, pw = (v - ctr) @ a, (v - ctr) @ b
    us = np.arange(pu.min() - 0.01, pu.max() + 0.01, CELL)
    ws = np.arange(pw.min() - 0.01, pw.max() + 0.01, CELL)
    dd = Vector(-d)
    base = ctr + d * radius
    for uu in us:
        for ww in ws:
            o = base + a * uu + b * ww
            hit = bvh.ray_cast(Vector(o), dd)
            total += 1
            if hit[2] is not None:
                vis[hit[2]] = True
    print(f"  方向 {k + 1}/{NDIR}: 光線 {len(us) * len(ws)}・見える面 {vis.sum()}・{time.time() - t0:.0f} 秒")

# 見える面のまわり 2 周も、残す(光線のすき間で、穴があかないように)
for _ in range(2):
    vm = np.zeros(len(v), dtype=bool)
    vm[t[vis].ravel()] = True
    vis = vm[t].any(axis=1)
print("外から見える面:", int(vis.sum()), "/", len(t), f"({100 * vis.sum() / len(t):.0f}%)  光線 {total}")
np.savez_compressed(dst, v=v, t=t, vis=vis)
print("書き出し:", dst)
