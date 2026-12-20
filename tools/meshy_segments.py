"""折れ目(となりあう面の角度が大きい辺)を壁にして、Meshy の面を、塊(セグメント)に分ける。分析用。
使い方: python -I -X utf8 tools/meshy_segments.py <しきい値(度)> <出力.npz>
出力: seg(各面の塊の番号。見えない面は -1)・seg 番号ごとに、ランダムな色の確認用ファイル(<出力>_view.npz)
"""
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

tau = float(sys.argv[1])
dst = sys.argv[2]
d = np.load("work/meshy/stage1.npz")
v, t = d["v"], d["t"]
part = np.load("work/meshy/stage2.npz")["part"]
keep = np.where(part != -1)[0]
T = t[keep]
n = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]])
n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
F = np.tile(np.arange(len(T)), 3)
Es = np.sort(E, axis=1)
key = Es[:, 0].astype(np.int64) * (len(v) + 1) + Es[:, 1]
order = np.argsort(key, kind="stable")
key_s, F_s = key[order], F[order]
same = key_s[1:] == key_s[:-1]
fa, fb = F_s[:-1][same], F_s[1:][same]
ang = np.degrees(np.arccos(np.clip((n[fa] * n[fb]).sum(1), -1, 1)))
print("面 %d・となりあう組 %d・角度(度) 50%%=%.1f 90%%=%.1f 99%%=%.1f" % (len(T), len(fa), np.percentile(ang, 50), np.percentile(ang, 90), np.percentile(ang, 99)))
ok = ang < tau
g = coo_matrix((np.ones(ok.sum()), (fa[ok], fb[ok])), shape=(len(T), len(T)))
nc, lab = connected_components(g, directed=False)
cnt = np.bincount(lab)
print(f"しきい値 {tau}°: 塊 {nc}・面が 300 以上の塊 {(cnt >= 300).sum()}・最大 {cnt.max()}")
seg = np.full(len(t), -1, dtype=np.int32)
seg[keep] = lab
np.savez_compressed(dst, seg=seg)
rng = np.random.default_rng(3)
cols = rng.integers(60, 235, size=(nc, 3)).astype(np.uint8)
small = cnt < 300
cols[small] = (110, 110, 110)                     # 小さな塊は、灰色
fc = np.full((len(t), 3), 110, dtype=np.uint8)
fc[keep] = cols[lab]
np.savez_compressed(dst.replace(".npz", "_view.npz"), v=v, t=t, fc=fc, keepmask=(part != -1))
big = np.argsort(-cnt)[:40]
cen = v[T].mean(1)
print("大きい塊(番号・面・重心):")
for i in big:
    m = lab == i
    c = cen[m].mean(0)
    print(f"  {i:6d}: 面 {cnt[i]:6d}  重心 ({c[0]:+.2f}, {c[1]:+.2f}, {c[2]:+.2f})  範囲 x[{cen[m,0].min():+.2f},{cen[m,0].max():+.2f}] y[{cen[m,1].min():+.2f},{cen[m,1].max():+.2f}] z[{cen[m,2].min():+.2f},{cen[m,2].max():+.2f}]")
