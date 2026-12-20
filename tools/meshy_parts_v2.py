"""Meshy の面を、折れ目で区切った塊(meshy_segments.py の結果)から、部品に割り当てる。
  折れ目 9° の塊 → 目印の点(シード)を含む塊 = その部品。胴体のほかの細部は、位置の規則(車輪・ハンドル・風防は meshy_stage2.py の結果)。
使い方: python -I -X utf8 tools/meshy_parts_v2.py        (work/meshy/stage1.npz・stage2.npz・seg_9.npz が要る)
出力: work/meshy/parts_v2.npz(pid = 各面の部品番号・names)
"""
import numpy as np
from scipy.spatial import cKDTree

import sys
sys.path.insert(0, "tools")
import meshy_stage2 as ms

d1 = np.load("work/meshy/stage1.npz"); v, t = d1["v"], d1["t"]
st2 = np.load("work/meshy/stage2.npz"); part, cls = st2["part"], st2["cls"]
seg = np.load("work/meshy/seg_9.npz")["seg"]
cen = v[t].mean(1)
x, y, z = cen[:, 0], cen[:, 1], cen[:, 2]
ax = np.abs(x)
r = np.hypot(y, z)
cnt = np.bincount(seg[seg >= 0])
valid = np.where(seg >= 0)[0]
tree = cKDTree(cen[valid])


def seg_at(p):
    """点 p にいちばん近い面の、塊の番号。"""
    _, i = tree.query(p)
    return int(seg[valid[i]])


NAMES = ["body", "tire", "rim_hub", "handlebars", "windscreen", "muffler_r", "muffler_l", "beak_upper", "beak_lower", "wing_r", "wing_l", "seat", "eye_r", "eye_l"]
ID = {n: i for i, n in enumerate(NAMES)}
pid = np.full(len(t), ID["body"], dtype=np.int16)
pid[part == ms.P_DROP] = -1

# --- 車輪(meshy_stage2 の結果。タイヤ = 車輪の中の、タイヤの塊 / あとは、リム・スポーク・ハブ・ディスク)---
w = part == ms.P_WHEEL
tire_seg = seg_at([0.0, 0.02, -0.31])
pid[w] = ID["rim_hub"]
pid[w & (seg == tire_seg)] = ID["tire"]
pid[w & (r >= 0.215) & (pid == ID["rim_hub"])] = ID["tire"]           # タイヤの取りこぼし(同じ半径の帯)は、タイヤへ

# --- ハンドル・風防(meshy_stage2 の結果)---
pid[part == ms.P_BARS] = ID["handlebars"]
pid[part == ms.P_SCREEN] = ID["windscreen"]

# --- 塊で決める部品 ---
free = (pid == ID["body"])
def take(name, seeds=None, cond=None, minsize=300):
    ids = set()
    for s_ in (seeds or []):
        ids.add(seg_at(s_))
    if cond is not None:
        for sid in np.unique(seg[free & (seg >= 0)]):
            if cnt[sid] >= minsize:
                m = seg == sid
                c = cen[m].mean(0)
                if cond(c):
                    ids.add(int(sid))
    big = max(cnt)
    for sid in ids:
        if cnt[sid] > 0.4 * big:                       # 胴体そのものの大きな塊は、部品にしない
            print(f"  ({name}: 塊 {sid} は大きすぎる({cnt[sid]} 面)ので、除く)")
            continue
        m = (seg == sid) & free
        pid[m] = ID[name]
    free[:] = (pid == ID["body"])
    print(f"  {name}: 塊 {sorted(ids)} → {(pid == ID[name]).sum()} 面")

take("muffler_r", seeds=[[0.15, -0.64, 0.34]])
take("muffler_l", seeds=[[-0.15, -0.64, 0.34]])
take("beak_upper", seeds=[[0.0, 0.67, 0.60]])
take("beak_lower", seeds=[[0.0, 0.66, 0.535]], minsize=60)
take("wing_r", cond=lambda c: c[0] > 0.27 and -0.30 < c[1] < 0.46 and 0.05 < c[2] < 0.46)
take("wing_l", cond=lambda c: c[0] < -0.27 and -0.30 < c[1] < 0.46 and 0.05 < c[2] < 0.46)
take("seat", cond=lambda c: abs(c[0]) < 0.18 and -0.60 < c[1] < -0.08 and c[2] > 0.42)
# --- 目: 頭の側面の、丸い出っぱり(中心から 0.048 以内)---
for nm, sx in (("eye_r", 1), ("eye_l", -1)):
    e = np.array([sx * 0.172, 0.50, 0.650])
    m = (pid == ID["body"]) & (np.linalg.norm(cen - e, axis=1) < 0.048) & (np.sign(x) == sx)
    pid[m] = ID[nm]
    print(f"  {nm}: {m.sum()} 面")

np.savez_compressed("work/meshy/parts_v2.npz", pid=pid, names=np.array(NAMES))
print("部品ごとの面の数:")
for i, n in enumerate(NAMES):
    print(f"  {n:12s} {(pid == i).sum()}")
print("捨てる:", (pid == -1).sum())
