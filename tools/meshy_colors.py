"""切り分けた Meshy の部品(split_fivem.npz)に、元の四面図に合わせた色を付ける(色のクラス)。確認用の絵も出す。
色の場所: くちばし・座席・マフラー・目 = 折れ目の塊(meshy_parts_v2.py)と位置の規則(meshy_stage2.py)/ 車輪 = 中心からの距離 / ハンドル = 位置。
使い方: python -I -X utf8 tools/meshy_colors.py   → work/meshy/colors.npz(各部品の三角形ごとの色クラス)・work/meshy/view_color.npz
"""
import sys

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, "tools")
import meshy_stage2 as ms  # noqa: E402

# 色(元の四面図から)
COLORS = {
    "body": (246, 197, 49), "beak": (247, 145, 58), "seat": (90, 58, 42), "tire": (43, 43, 45), "gold": (212, 164, 58), "silver": (195, 198, 200),
    "blush": (247, 165, 160), "eye": (42, 33, 28), "red": (217, 54, 58), "black": (58, 59, 62), "glass": (200, 225, 235), "mech": (154, 156, 159), "lens": (255, 247, 220),
}
NAMES = list(COLORS)
CID = {n: i for i, n in enumerate(NAMES)}

d1 = np.load("work/meshy/stage1.npz")
v0, t0 = d1["v"], d1["t"]
cen0 = v0[t0].mean(1)
st2 = np.load("work/meshy/stage2.npz")
pv2 = np.load("work/meshy/parts_v2.npz")
pid, pnames = pv2["pid"], list(pv2["names"])
P = {n: pid == i for i, n in enumerate(pnames)}

# ---- 元の面ごとの色(本体の分)----
x, y, z = cen0[:, 0], cen0[:, 1], cen0[:, 2]
ax = np.abs(x)
c0 = np.full(len(t0), CID["body"], dtype=np.int8)
c0[P["muffler_r"] | P["muffler_l"]] = CID["silver"]
# マフラーの先(出口の口金。マフラーの塊とは別の塊になっている)
c0[(y < -0.70) & (ax > 0.085) & (ax < 0.23) & (z > 0.27) & (z < 0.46)] = CID["silver"]
hd = ms.head_d(cen0)
# 下がわの機械(スイングアーム・ハブのカバーのまわり): 羽より下・車輪のまわり。小さな部品の塊だけ
seg = np.load("work/meshy/seg_9.npz")["seg"]
scount = np.bincount(seg[seg >= 0])
small_seg = (seg >= 0) & (scount[np.maximum(seg, 0)] < 2500)
mech = (z < 0.20) & (z > -0.06) & (y > -0.45) & (y < 0.25) & (ax > 0.10) & small_seg & (c0 == CID["body"])
# 羽の、羽根の線(溝)は小さな塊になるが、羽の一部 = 黄色。羽の塊から 1 cm 以内は、機械にしない
_wing = P["wing_r"] | P["wing_l"]
_dw, _ = cKDTree(cen0[_wing]).query(cen0[mech])
mech[np.where(mech)[0][_dw < 0.010]] = False
c0[mech] = CID["mech"]
# ボルト(風防の付け根): 頭の上で、まわり(半径 2.5 cm)の平均より、外へ 4 mm 以上出ている、丸いかたまり(1.2〜4 cm・30 面以上)
n0 = np.cross(v0[t0[:, 1]] - v0[t0[:, 0]], v0[t0[:, 2]] - v0[t0[:, 0]])
n0 /= np.maximum(np.linalg.norm(n0, axis=1, keepdims=True), 1e-12)
top = np.where((z > 0.70) & (y > 0.28) & (hd < 1.20) & (ax < 0.20))[0]
_tt = cKDTree(cen0[top])
_nb = _tt.query_ball_point(cen0[top], r=0.025)
hgt = np.array([np.dot(cen0[i] - cen0[top[b_]].mean(0), n0[i]) for i, b_ in zip(top, _nb)])
cand = top[hgt > 0.004]
bolt0 = np.zeros(len(t0), dtype=bool)
from scipy.cluster.hierarchy import fcluster, linkage
lab = fcluster(linkage(cen0[cand], "single"), 0.008, "distance")
for k in np.unique(lab):
    q = cand[lab == k]
    ext = np.ptp(cen0[q], 0).max()
    if len(q) >= 30 and 0.012 < ext < 0.04:
        cc = cen0[q].mean(0)
        bolt0[top[np.linalg.norm(cen0[top] - cc, axis=1) < ext * 0.55]] = True
        print(f"  ボルト: ({cc[0]:+.3f}, {cc[1]:.3f}, {cc[2]:.3f}) 大きさ {ext:.3f}")
c0[bolt0] = CID["silver"]
print("ボルトの面:", int(bolt0.sum()))


tree = cKDTree(cen0)
d = np.load("work/meshy/split_fivem.npz")
V = d["v"]
out, fcs, tris = {}, [], []
for part in ("chassis", "wheel", "handlebars", "windscreen", "headlight_r", "headlight_l", "beak", "seat", "exhaust"):
    T = d["t_" + part]
    if len(T) == 0:                                                         # くちばしは本体に戻した(ユーザー決定)= 空
        continue
    cen = V[T].mean(1)
    if part == "chassis":
        _, idx = tree.query(cen)
        cls = c0[idx]
    elif part == "wheel":
        r = np.hypot(cen[:, 1], cen[:, 2])
        cls = np.where(r >= 0.215, CID["tire"], np.where(r >= 0.06, CID["gold"], CID["silver"])).astype(np.int8)
    elif part == "handlebars":
        a = np.abs(cen[:, 0])
        cls = np.full(len(T), CID["silver"], dtype=np.int8)
        cls[(a > 0.30) & (cen[:, 2] < 0.76)] = CID["black"]               # グリップ
        cls[cen[:, 2] > 0.80] = CID["black"]                                # ミラー・支柱の上
    elif part == "windscreen":
        cls = np.full(len(T), CID["glass"], dtype=np.int8)
        dd, idx = tree.query(cen)                                           # ガラスの下にボルトがある所は、ボルト(金属)の色
        cls[(dd < 0.012) & bolt0[idx]] = CID["silver"]
    elif part.startswith("headlight"):
        cls = np.full(len(T), CID["lens"], dtype=np.int8)
    elif part == "beak":
        cls = np.full(len(T), CID["beak"], dtype=np.int8)
    elif part == "exhaust":
        cls = np.full(len(T), CID["silver"], dtype=np.int8)
    else:
        cls = np.full(len(T), CID["seat"], dtype=np.int8)
    out["c_" + part] = cls
    tris.append(T)
    fcs.append(np.array([COLORS[NAMES[c]] for c in cls], dtype=np.uint8))
np.savez_compressed("work/meshy/colors.npz", names=np.array(NAMES), **out)
np.savez_compressed("work/meshy/view_color.npz", v=V, t=np.vstack(tris), fc=np.vstack(fcs))
for k, c in out.items():
    print(k, {NAMES[i]: int((c == i).sum()) for i in np.unique(c)})
