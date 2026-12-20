"""Meshy メッシュを、FiveM のバイクに必要な部品の単位で切り分ける(精度版)。
部品: chassis(動かない本体)/ wheel(回る: タイヤ・リム・スポーク・ハブ)/ handlebars(ハンドルと動く: グリップ・レバー・ミラー)/ windscreen(ガラス)
      + headlight_r / headlight_l(目)・beak(くちばし = 副の色)・seat・exhaust(マフラー = 改造で取りかえ)
切り方: 境目の面(だ円体の頭の表面など)で、三角形そのものを切る(切り口がなめらかな線になる)。
使い方: python -I -X utf8 tools/meshy_split_fivem.py   → work/meshy/split_fivem.npz(v と、部品ごとの三角形 t_<部品>)
"""
import sys

import numpy as np

sys.path.insert(0, "tools")
import meshy_stage2 as ms  # noqa: E402

d = np.load("work/meshy/stage1.npz")
v, t, vis = d["v"].astype(np.float64), d["t"], d["vis"]
island = np.load("work/meshy/island_label_face.npy")


def clip(V, T, f):
    """頂点ごとの値 f で、三角形を切る。f < 0 の側(neg)と f >= 0 の側(pos)に分ける。切り口の新しい頂点は、となりの三角形と共有(すき間ができない)。"""
    V = list(V)
    s = f < 0
    cnt = s[T].sum(1)
    neg, pos = [T[cnt == 3]], [T[cnt == 0]]
    cache = {}

    def mid(a, b):
        k = (min(a, b), max(a, b))
        if k not in cache:
            u = f[a] / (f[a] - f[b])
            V.append(V[a] + (V[b] - V[a]) * u)
            cache[k] = len(V) - 1
        return cache[k]
    N, P = [], []
    for i in np.where((cnt > 0) & (cnt < 3))[0]:
        tri = list(T[i])
        flags = [bool(s[j]) for j in tri]
        lone_in = cnt[i] == 1
        k = flags.index(True) if lone_in else flags.index(False)
        p, q, r = tri[k:] + tri[:k]
        m1, m2 = mid(p, q), mid(p, r)
        A, B = [(p, m1, m2)], [(m1, q, r), (m1, r, m2)]
        if lone_in:
            N += A
            P += B
        else:
            P += A
            N += B
    neg.append(np.array(N, dtype=np.int64).reshape(-1, 3))
    pos.append(np.array(P, dtype=np.int64).reshape(-1, 3))
    return np.array(V), np.vstack(neg), np.vstack(pos)


def fields(V):
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    return x, y, z, np.abs(x), np.hypot(y, z), ms.head_d(V)


BEAK_HD = 1.02
cen = v[t].mean(1)
x, y, z = cen[:, 0], cen[:, 1], cen[:, 2]
ax, r = np.abs(x), np.hypot(y, z)
n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)

# ---- 1) 車輪: 筒の中の、(a) リムより内側 か (b) 軸のまわりの回転体の面(タイヤ)。隠れた面も捨てない(タイヤに欠けを作らない)----
band = (ax <= 0.125) & (r <= 0.335)
tang = np.stack([np.zeros(len(t)), -z, y], axis=1) / np.maximum(r, 1e-6)[:, None]
axisym = np.abs((n * tang).sum(1)) < 0.30
wheel_f = band & ((r < 0.215) | axisym)
# 回る車輪は、どこを切っても同じ断面(|x|, r)。車輪の下がわ(z < -0.12。胴体もブレーキも無い所)の断面に無い面は、車輪ではない
# (フェンダーの切れ端・ブレーキのキャリパー)→ 本体へ戻す
CELL = 0.006
ci, cj = (ax / CELL).astype(int), (r / CELL).astype(int)


def profile(mask, grow=1):
    occ = set(zip(ci[mask], cj[mask]))
    rng_ = range(-grow, grow + 1)
    return {(i + di, j + dj) for i, j in occ for di in rng_ for dj in rng_}


def in_prof(occ, mask):
    return np.array([(ci[k], cj[k]) in occ for k in np.where(mask)[0]], dtype=bool)


# (a) タイヤの上半分(フェンダーの切れ端がまざる所)は、タイヤの下半分の断面と比べる
tire_prof = profile(wheel_f & (r >= 0.215) & (z < -0.12))
chk = wheel_f & (r >= 0.215) & (z > 0.0)
wheel_f[np.where(chk)[0][~in_prof(tire_prof, chk)]] = False
# (b) 真横の高さのリム(キャリパーがある所)は、上下のリムの断面と比べる。ハブ(r < 0.09)は、そのまま
rim_prof = profile(wheel_f & (r >= 0.09) & (r < 0.215) & (np.abs(z) > 0.09), grow=0)
chk = wheel_f & (r >= 0.09) & (r < 0.215) & (np.abs(z) <= 0.09)
wheel_f[np.where(chk)[0][~in_prof(rim_prof, chk)]] = False
stand_f = ((z < -0.08) & ~band) | (band & (z < -0.05) & ~wheel_f)
# 本体は、外から見える面だけ(三角形を節約)。ただし、見える面のまわり 4 重の面も残す
# (羽のつけねなどの谷では、見える・見えないが入りまじり、捨てた所のギザギザの縁が「しわ」に見えた。2026-12-20 ユーザー指摘)
_vm = np.zeros(len(v), dtype=bool)
_vm[t[vis]] = True
for _ in range(4):
    _vm[t[_vm[t].any(1)]] = True
vis_wide = _vm[t].all(1)
# 2026-12-20 ユーザー「ボディの中身を埋めて」: 見えない面も捨てない(Meshy のもとの閉じた形のまま = 中が空っぽに見えない)。三角形は build_bike.py で減らす
rest_f = ~wheel_f & ~stand_f

# ---- 2) ハンドル: グリップの島(2 つ)は、そのまま。レバー・ミラー・支柱は、頭の表面(だ円体 1.06)で切る ----
grips_f = np.isin(island, (1, 2)) & rest_f
T_rest = t[rest_f & ~grips_f]
V = v.copy()
_, yv, zv, axv, _, hdv = fields(V)
box = (axv > 0.17) & (zv > 0.58) & (yv > 0.10) & (yv < 0.55)
f = np.where(box, 1.06 - hdv, 1.0)                        # 負 = 頭の外・箱の中 = ハンドルの側
V, T_bars, T_rest = clip(V, T_rest, f)

# ---- 3) 風防: 頭の表面(だ円体 1.04)で切る(箱の中だけ)----
_, yv, zv, axv, _, hdv = fields(V)
box = (axv < 0.25) & (zv > 0.80) & (yv > 0.10) & (yv < 0.70)
f = np.where(box, 1.04 - hdv, 1.0)
V, T_screen, T_rest = clip(V, T_rest, f)

# ---- 3b) 風防の、頭にかぶさる部分(四面図: 透明なガラスが額まで下り、ボルトで留めてある)----
#     ガラスの下の縁(ユーザーの線 2026-12-20。紫)= ボルトのすぐ下を、ほぼ水平に一周(前 z 0.762 → 後ろ 0.773)。
#     後ろの縁 = ハンドルの付け根の前を、上へ(y 0.369 @ z 0.773 → y 0.339 @ z 0.908)。その内の頭の表面を、8 mm 外へ浮かせて写す
_, yv, zv, axv, _, hdv = fields(V)
edge = 0.762 + (0.55 - yv) * 0.06
y_back = 0.369 - (zv - 0.773) * 0.22
f = np.where((hdv < 1.10) & (axv < 0.21), np.maximum(edge - zv, y_back - yv), 1.0)   # 負 = 縁より上・後ろの縁より前 = ガラスの下
cut_v, under, _ = clip(V, T_rest, f)
V = cut_v
Tu = under
used = np.unique(Tu)
nrm = (V[used] - ms.HEAD_C) / ms.HEAD_R ** 2
nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
base = len(V)
V = np.vstack([V, V[used] + nrm * 0.008])
remap = np.full(len(V), -1, dtype=np.int64)
remap[used] = base + np.arange(len(used))
T_skin = remap[Tu]
T_skin_back = T_skin[:, ::-1]                                               # 裏がわも(内がわから見ても、ガラス)
T_screen = np.vstack([T_screen, T_skin])
print(f"風防の、頭にかぶさる部分: {len(T_skin)} 三角形")

# ---- 顔の凹凸: まわり(半径 2 cm)の平均の面より、外へ出ている(+)か、へこんでいる(-)か。へこみ = 目のふち・くちばしの付け根の溝 ----
from collections import deque

from scipy.sparse import coo_matrix as _coo
from scipy.spatial import cKDTree

cen_all = v[t].mean(1)
face_reg = np.where(vis & (cen_all[:, 1] > 0.38) & (cen_all[:, 2] > 0.40) & (cen_all[:, 2] < 0.76) & (np.abs(cen_all[:, 0]) < 0.24))[0]
_vis_idx = np.where(vis)[0]
_nb = cKDTree(cen_all[vis]).query_ball_point(cen_all[face_reg], r=0.02)
H = np.zeros(len(t))
H[face_reg] = [np.dot(cen_all[i] - cen_all[_vis_idx[b]].mean(0), n[i]) for i, b in zip(face_reg, _nb)]
in_face = np.zeros(len(t), dtype=bool)
in_face[face_reg] = True
# 三角形のとなり(辺を共有)
_E = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
_key = _E[:, 0].astype(np.int64) * len(v) + _E[:, 1]
_fid = np.tile(np.arange(len(t)), 3)
_o = np.argsort(_key)
_same = _key[_o][1:] == _key[_o][:-1]
_A, _B = _fid[_o][:-1][_same], _fid[_o][1:][_same]
NBR = _coo((np.ones(len(_A)), (_A, _B)), shape=(len(t), len(t))).tocsr()
NBR = NBR + NBR.T


def grow(seed, allow):
    """seed の三角形から、allow の中だけを、となりへ広げる(溝を越えない)"""
    lab = np.zeros(len(t), dtype=bool)
    lab[seed] = True
    q = deque(seed)
    while q:
        f_ = q.popleft()
        for g in NBR.indices[NBR.indptr[f_]:NBR.indptr[f_ + 1]]:
            if not lab[g] and allow[g]:
                lab[g] = True
                q.append(g)
    return lab


# ---- 3c) ヘッドライト = 目の出っぱり(だ円形のふくらみ)。ふくらみ(凹凸 > 0)を、中心から広げて見つけ、だ円を当てはめて、その線で切る ----
EYE_SEED = {"r": (0.155, 0.517, 0.656), "l": (-0.152, 0.516, 0.663)}   # ふくらみの頂上(凹凸の地図で測った)
T_head, EYE_C, EYE_E, EYE_AX = {}, {}, {}, {}
for side, sx in (("r", 1), ("l", -1)):
    dd = np.linalg.norm(cen_all - np.array(EYE_SEED[side]), axis=1)
    seed = face_reg[np.argsort(dd[face_reg])[:5]]
    eye = grow(seed, in_face & (dd < 0.07) & (H > 0.0))
    P_ = cen_all[eye]
    c_ = P_.mean(0)
    w_, e_ = np.linalg.eigh(np.cov((P_ - c_).T))                         # 小さい順: e_[:,0] = 面の向き(法線)
    ax_ = np.array([0.03, 1.45 * np.sqrt(w_[1]), 1.45 * np.sqrt(w_[2])])  # 1.45σ = ふくらみの縁のすぐ内(輪で比べた。2.1σ は大きすぎた)
    if side == "l":                                                       # ユーザー「左目(前から見て左 = +X)は完璧。右目は反転して同じに」→ +X のだ円を鏡に写す
        M_ = np.diag([-1.0, 1.0, 1.0])
        c_, e_, ax_ = EYE_C["r"] @ M_, M_ @ EYE_E["r"], EYE_AX["r"]
    q_ = (V - c_) @ e_
    f = ((q_ / ax_) ** 2).sum(1) - 1.0
    f = np.where(np.sign(V[:, 0]) == sx, f, 1.0)
    V, T_head[side], T_rest = clip(V, T_rest, f)
    # 目の下の本体の面は残し、レンズは、その面を 2 mm 外へ浮かせた写し(ゲームのライトのレンズは半透明 = 後ろが空だと、透けて見えた。2026-12-20 実機)
    T_rest = np.vstack([T_rest, T_head[side]])
    _u = np.unique(T_head[side])
    _out = e_[:, 0] * np.sign(np.dot(e_[:, 0], c_ - ms.HEAD_C))
    _base = len(V)
    V = np.vstack([V, V[_u] + _out * 0.002])
    _rm = np.full(len(V), -1, dtype=np.int64)
    _rm[_u] = _base + np.arange(len(_u))
    T_head[side] = _rm[T_head[side]]
    EYE_C[side], EYE_E[side], EYE_AX[side] = c_, e_, ax_
    print(f"ヘッドライト({side}): 中心 {np.round(c_, 3)}・だ円の半径 {ax_[1]:.3f} × {ax_[2]:.3f}・{len(T_head[side])} 三角形")
# ---- 3e) くちばし: くちばしの先から広げ、付け根の溝(凹凸 < -1.5 mm)で止める。その形を、なめらかにならして切る ----
hd_all = ms.head_d(cen_all)
bbox = in_face & (cen_all[:, 1] > 0.40) & (cen_all[:, 2] > 0.42) & (cen_all[:, 2] < 0.72) & (np.abs(cen_all[:, 0]) < 0.22)
beak = grow(np.where(bbox & (hd_all > 1.03) & (cen_all[:, 1] > 0.62))[0], bbox & (H > -0.0015))
# くちばしの中の小さな溝(鼻の穴・上と下の境)で止まって残った穴を、ふさぐ(広げてから、同じだけ縮める = 外の形は変わらない)
CLOSE_R = 0.035
_fv = np.where(vis & in_face)[0]
_d_in, _ = cKDTree(cen_all[beak]).query(cen_all[_fv])
_dil = _fv[_d_in < CLOSE_R]
_notdil = np.setdiff1d(_fv, _dil)
_d_out, _ = cKDTree(cen_all[_notdil]).query(cen_all[_dil])
beak[_dil[_d_out >= CLOSE_R]] = True
_bt = cKDTree(cen_all[vis])
_bl = beak[vis].astype(float)
_, yv, zv, axv, _, hdv = fields(V)
near = (yv > 0.38) & (zv > 0.40) & (zv < 0.74) & (axv < 0.24)
frac = np.zeros(len(V))
for i, b in zip(np.where(near)[0], _bt.query_ball_point(V[near], r=0.010)):
    frac[i] = _bl[b].mean() if b else 0.0
# ユーザーの線(2026-12-20。黄緑)で、外の形をそろえる:
#   前から見た上の縁 = z_top(x)(画像の線を、目の中心 (±0.15, z 0.66) を目盛りにして測った点に、x² の式を当てはめた)
#   横から見た後ろの縁 = 上のくちばしの後ろ (y 0.573, z 0.604) から 下のくちばしの後ろ (y 0.550, z 0.524) への直線(口の角の外のふくらみは、顔)
_px = np.array([-0.142, -0.069, -0.024, 0.0, 0.04, 0.138])
_pz = np.array([0.591, 0.628, 0.644, 0.640, 0.638, 0.587])
_zc = np.polyfit(_px ** 2, _pz, 1)
z_top = np.polyval(_zc, V[:, 0] ** 2)
y_cut = 0.550 + (zv - 0.524) * 0.2875
f_beak = np.maximum.reduce([0.5 - frac, (zv - z_top) * 30, np.where(axv > 0.08, (y_cut - yv) * 30, -1.0)])
V, T_beak, T_rest = clip(V, T_rest, np.where(near, f_beak, 1.0))      # 半分以上が、くちばし、かつ、線の内がわ
# ユーザー決定(2026-12-20): 「調整が無理そうなので、くちばしもボディの一部として黄色に」→ 本体へ戻す(別の部品・別の色にしない)
T_rest, T_beak = np.vstack([T_rest, T_beak]), T_beak[:0]
print(f"くちばし: {len(T_beak)} 三角形(広げた面 {int(beak.sum())})")
# ---- 3f) 座席: 座席の塊(折れ目 9°)の輪郭から、なめらかな枠の線を作り、その線で切る ----
pv2 = np.load("work/meshy/parts_v2.npz")
sc = v[t][pv2["pid"] == list(pv2["names"]).index("seat")].mean(1)
ys = np.linspace(sc[:, 1].min(), sc[:, 1].max(), 24)
# 幅 = ±1 cm の中の、いちばん外 + 4 mm(後ろの端は、急に細くなるので、±2 cm・97% では狭すぎて、座席の端が黄色く残った。2026-12-20 ユーザー指摘)
ws = [np.abs(sc[(np.abs(sc[:, 1] - yy) < 0.01), 0]).max() + 0.004 for yy in ys]
wfit = np.polyfit(ys, ws, 4)
y0s, y1s = sc[:, 1].min() - 0.003, sc[:, 1].max() - 0.005
zfloor = np.percentile(sc[:, 2], 2) - 0.01
_, yv, zv, axv, _, hdv = fields(V)
w_ = np.maximum(np.polyval(wfit, np.clip(yv, y0s, y1s)), 0.01)
f = np.maximum.reduce([axv - w_, y0s - yv, yv - y1s, zfloor - zv])
V, T_seat, T_rest = clip(V, T_rest, f)
print(f"座席: {len(T_seat)} 三角形・y {y0s:.2f}〜{y1s:.2f}・幅の最大 {max(ws):.3f}")
# ---- 3g) マフラー(カスタムで取りかえる部品): マフラーの塊(折れ目 9°)と、出口の口金 ----
_pn = list(pv2["names"])
muf0 = np.isin(pv2["pid"], [_pn.index("muffler_r"), _pn.index("muffler_l")])
muf0 |= (cen_all[:, 1] < -0.655) & (np.abs(cen_all[:, 0]) > 0.085) & (np.abs(cen_all[:, 0]) < 0.23) & (cen_all[:, 2] > 0.27) & (cen_all[:, 2] < 0.42)
# マフラーにくっついた小さな塊(口金の縁など。2500 面未満)も、マフラーにする
_seg = np.load("work/meshy/seg_9.npz")["seg"]
_sc = np.bincount(_seg[_seg >= 0])
_small = (_seg >= 0) & (_sc[np.maximum(_seg, 0)] < 2500) & ~muf0 & (cen_all[:, 1] < -0.25) & (np.abs(cen_all[:, 0]) > 0.06) & (cen_all[:, 2] < 0.43)
_dm, _ = cKDTree(cen_all[muf0]).query(cen_all[_small])
_touch = np.unique(_seg[np.where(_small)[0][_dm < 0.005]])
muf0 |= np.isin(_seg, _touch) & _small
print(f"マフラーにくっついた小さな塊: {len(_touch)} 個")
_, _ix = cKDTree(cen_all).query(V[T_rest].mean(1))
T_exhaust, T_rest = T_rest[muf0[_ix]], T_rest[~muf0[_ix]]
print(f"マフラー: {len(T_exhaust)} 三角形")

# ---- タイヤとリムの外周: 下半分(混ざり物が無い)の断面の外形を取り出し、一周回して作る(穴・切れ端のない、完全な回転体)----
def revolve(mask_band, NA=72, NS=96, label=""):
    global V
    pv = v[np.unique(t[mask_band & (z < -0.12)])]
    px_, pr_ = pv[:, 0], np.hypot(pv[:, 1], pv[:, 2])
    cr_ = float((pr_.min() + pr_.max()) / 2)
    ang = np.arctan2(pr_ - cr_, px_)
    dist = np.hypot(pr_ - cr_, px_)
    prof = []
    for k in range(NA):
        a0 = -np.pi + 2 * np.pi * k / NA
        m = (ang >= a0) & (ang < a0 + 2 * np.pi / NA)
        if m.any():
            dd = dist[m].max()
            prof.append((dd * np.cos(a0 + np.pi / NA), cr_ + dd * np.sin(a0 + np.pi / NA)))
    prof = np.array(prof)
    ring_v = [(px0, pr0 * np.cos(2 * np.pi * j / NS), pr0 * np.sin(2 * np.pi * j / NS)) for j in range(NS) for (px0, pr0) in prof]
    base = len(V)
    V = np.vstack([V, np.array(ring_v)])
    NP = len(prof)
    tri = []
    for j in range(NS):
        j2 = (j + 1) % NS
        for k in range(NP):
            k2 = (k + 1) % NP
            a_, b_, c_, d_ = base + j * NP + k, base + j * NP + k2, base + j2 * NP + k2, base + j2 * NP + k
            tri += [(a_, b_, c_), (a_, c_, d_)]
    print(f"{label}: 断面の点 {NP}・外径 {prof[:, 1].max():.3f}・内径 {prof[:, 1].min():.3f}・幅 {prof[:, 0].min():+.3f}〜{prof[:, 0].max():+.3f}")
    return np.array(tri, dtype=np.int64)


R_RIM_IN = 0.17
T_tire = revolve(wheel_f & (r >= 0.215), label="タイヤ")
T_rimband = revolve(wheel_f & (r >= R_RIM_IN) & (r < 0.215), label="リムの外周")
# 内側(ハブ・スポーク・ディスク): Meshy の面。小さな、はなれた破片(キャリパーの残り)は捨てる
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
Ti = t[wheel_f & (r < R_RIM_IN)]
nv = len(v)
ea = np.concatenate([Ti[:, 0], Ti[:, 1], Ti[:, 2]]); eb = np.concatenate([Ti[:, 1], Ti[:, 2], Ti[:, 0]])
nc, lab = connected_components(coo_matrix((np.ones(len(ea)), (ea, eb)), shape=(nv, nv)), directed=False)
fl = lab[Ti[:, 0]]
cnt = np.bincount(fl)
Ti = Ti[cnt[fl] >= 500]
print(f"内側の部品: 塊 {len(np.unique(fl))} 個のうち、500 面以上の {len(np.unique(lab[Ti[:, 0]]))} 個を使う")
T_wheel = np.vstack([Ti, T_tire, T_rimband])
out_tire = T_tire
T_bars = np.vstack([T_bars, t[grips_f]])
# 本体の中のごみ(ユーザー指摘 2026-12-20「ボディの内部に、ごみみたいなポリゴン」): ①はなれた小さな塊(2000 面未満。車輪の上のドーム・ブレーキの残りなど)
# ②細くしたタイヤ(build_bike.py の WHEEL_XSCALE)の中に入る本体の面(|x| < 0.09・車軸から 0.30 m 以内。車輪の上の、ぎざぎざの残り)
from scipy.sparse.csgraph import connected_components as _cc_comp
_a = np.concatenate([T_rest[:, 0], T_rest[:, 1], T_rest[:, 2]])
_b = np.concatenate([T_rest[:, 1], T_rest[:, 2], T_rest[:, 0]])
_, _lab = _cc_comp(coo_matrix((np.ones(len(_a)), (_a, _b)), shape=(len(V), len(V))), directed=False)
_fl = _lab[T_rest[:, 0]]
_big = np.bincount(_fl)[_fl] >= 2000
_c = V[T_rest].mean(1)
_rr = np.hypot(_c[:, 1], _c[:, 2])
# + タイヤハウス(build_bike.py の WELL_*。半径 0.35・幅 ±0.10)の中に入る、ぎざぎざの本体の面(フォーク = 車軸の近く r < 0.25 は残す)
# 2026-12-20 ユーザー「車軸のまわりのぎざぎざも消して。タイヤに干渉するばりは消して」→ タイヤハウス(幅 ±0.10)の壁の内がわ全部(フォークも)
WELL_CUT = lambda c: (np.abs(c[:, 0]) < 0.155) & (np.hypot(c[:, 1], c[:, 2]) < 0.36) & (c[:, 2] > -0.10)   # noqa: E731
_in_wheel = WELL_CUT(_c)
_ce = V[T_exhaust].mean(1)
print(f"マフラーの、タイヤハウスの中の面: {int(WELL_CUT(_ce).sum())} → 捨てる")
T_exhaust = T_exhaust[~WELL_CUT(_ce)]
print(f"本体のごみ: 小さな塊 {int((~_big).sum())} 面・タイヤの中 {int((_big & _in_wheel).sum())} 面 → 捨てる")
T_rest = T_rest[_big & ~_in_wheel]
# 本体の「へりの線」(タンクのふち・羽のふちなど): 半径 1.2 cm の中の面の向きが、ばらつく所。ならしても、減らしても、ここは動かさない(build_bike.py)
_cc = V[T_rest].mean(1)
_fn = np.cross(V[T_rest[:, 1]] - V[T_rest[:, 0]], V[T_rest[:, 2]] - V[T_rest[:, 0]])
_fn /= np.linalg.norm(_fn, axis=1, keepdims=True) + 1e-12
_spread = np.array([1 - np.linalg.norm(_fn[b].mean(0)) for b in cKDTree(_cc).query_ball_point(_cc, r=0.012)])
# タンクのまわり(座席の前〜頭の後ろ。ユーザー指摘の所)だけ。下の機械・見えない面は、もともと「ばらつき」が大きいので入れない
_tank = (np.abs(_cc[:, 0]) < 0.25) & (_cc[:, 1] > -0.16) & (_cc[:, 1] < 0.30) & (_cc[:, 2] > 0.42) & (_cc[:, 2] < 0.70)
crease_chassis = _tank & (_spread > 0.04) & (_spread < 0.30)
print(f"へりの線(本体): {int(crease_chassis.sum())} 面")
out = dict(v=V.astype(np.float32), t_chassis=T_rest, crease_chassis=crease_chassis, t_wheel=T_wheel, t_handlebars=T_bars, t_windscreen=T_screen, t_tire=out_tire, t_headlight_r=T_head['r'], t_headlight_l=T_head['l'], t_beak=T_beak, t_seat=T_seat, t_exhaust=T_exhaust,
           eye_c=np.array([EYE_C["r"], EYE_C["l"]]))
np.savez_compressed("work/meshy/split_fivem.npz", **out)
for k in ("t_chassis", "t_wheel", "t_handlebars", "t_windscreen"):
    print(f"{k[2:]:11s}: {len(out[k])} 三角形")
print("捨てた(スタンドの脚・外から見えない本体の面):", int(stand_f.sum() + (~vis & ~wheel_f & ~stand_f).sum()))
