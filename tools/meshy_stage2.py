"""Meshy メッシュ(段階 1 の出力)を、ゲームの部品に切り分け、色のクラスを付ける(段階 2)。
座標: 前 = +Y・上 = +Z・原点 = 車輪の中心・車輪の半径 0.33。位置と形の規則で決める。
部品:  chassis(胴体・頭・羽・尾・座席・くちばし)/ wheel(タイヤ・リム・スポーク・ハブ・ディスク。回る)/ handlebars(グリップ・レバー・ミラー。ハンドルと向きが変わる)
        / windscreen(風防)/ exhaust_r・exhaust_l(マフラー)/ 捨てる(外から見えない面・スタンドの脚)
使い方: python -I -X utf8 tools/meshy_stage2.py work/meshy/stage1.npz work/meshy/stage2.npz [--view work/meshy/view_classes.npz]
"""
import sys

import numpy as np

# ---- 部品 ----
P_CHASSIS, P_WHEEL, P_BARS, P_SCREEN, P_DROP = 0, 1, 2, 3, -1
PART_NAMES = {P_CHASSIS: "chassis", P_WHEEL: "wheel", P_BARS: "handlebars", P_SCREEN: "windscreen", P_DROP: "捨てる"}
# ---- 色のクラス ----
BODY, BEAK, BEAK2, SEAT, TIRE, RIM, HUB, STEEL, DARK, BLACK, MIRRORGLASS, GLASS, EYE, MOUTH = range(14)
PALETTE = {BODY: (255, 214, 30), BEAK: (255, 126, 24), BEAK2: (214, 92, 18), SEAT: (30, 42, 74), TIRE: (28, 28, 30), RIM: (226, 232, 240), HUB: (36, 168, 188),
           STEEL: (170, 178, 190), DARK: (70, 72, 80), BLACK: (16, 16, 18), MIRRORGLASS: (90, 120, 150), GLASS: (170, 215, 235), EYE: (12, 12, 14), MOUTH: (60, 20, 10)}

HEAD_C = np.array([0.0, 0.388, 0.644])
HEAD_R = np.array([0.215, 0.225, 0.225])
WHEEL_R_TIRE = 0.335            # タイヤの外側(半径 0.33)
WHEEL_HALF_W = 0.125            # タイヤの幅の半分
RIM_R = 0.215                   # これより内側 = リム・スポーク・ハブ・ディスク
HUB_R = 0.09


def head_d(p):
    """頭のだ円体の中での位置(1.0 = 表面。1 より大きい = 外)。"""
    return np.sqrt((((p - HEAD_C) / HEAD_R) ** 2).sum(1))


def classify(v, t, vis, island):
    cen = v[t].mean(1)
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    x, y, z = cen[:, 0], cen[:, 1], cen[:, 2]
    ax = np.abs(x)
    r = np.hypot(y, z)
    hd = head_d(cen)
    part = np.full(len(t), P_CHASSIS, dtype=np.int8)
    cls = np.full(len(t), BODY, dtype=np.int8)
    part[~vis] = P_DROP

    # --- スタンドの脚(胴体の底は z -0.04 より上。それより下で、車輪の筒の外)---
    band = (ax <= WHEEL_HALF_W) & (r <= WHEEL_R_TIRE)
    part[(z < -0.08) & ~band] = P_DROP

    # --- 車輪: 筒(幅 ±0.125・半径 0.335)の中で、(a) リム・スポーク・ハブ(r < 0.215)か、(b) 軸のまわりの回転体の面(タイヤ)---
    #     回転体の面 = 面の向きが、円周の向きに、ほとんど向かない(胴体の腹・フェンダーは、ここで外れる)
    tang = np.stack([np.zeros(len(t)), -z, y], axis=1) / np.maximum(r, 1e-6)[:, None]
    axisym = np.abs((n * tang).sum(1)) < 0.30
    wheel = band & ((r < RIM_R) | axisym) & (part != P_DROP)
    part[wheel] = P_WHEEL
    part[band & (z < -0.05) & ~wheel & (part != P_DROP)] = P_DROP                  # 車輪の筒の中の、スタンドの脚の破片
    cls[wheel & (r >= RIM_R)] = TIRE
    cls[wheel & (r < RIM_R) & (r >= HUB_R)] = RIM
    cls[wheel & (r < HUB_R)] = HUB

    ch = part == P_CHASSIS
    # --- ハンドル: グリップの島(2 つ)+ 頭の外の、左右・高い所(レバー・ミラー・支柱)---
    bars = ch & (np.isin(island, (1, 2)) | ((ax > 0.17) & (z > 0.58) & (y > 0.10) & (y < 0.55) & (hd > 1.06)))
    part[bars] = P_BARS
    cls[bars] = STEEL
    cls[bars & (ax > 0.30) & (z < 0.76)] = BLACK                        # グリップ(ゴム)
    cls[bars & (z > 0.82)] = DARK                                         # ミラー
    # --- 風防: 頭の上(だ円体の外)・まん中 ---
    ch = part == P_CHASSIS
    screen = ch & (ax < 0.25) & (z > 0.80) & (y > 0.10) & (y < 0.70) & (hd > 1.04)
    part[screen] = P_SCREEN
    cls[screen] = GLASS
    # --- マフラー(後ろの両側): 軸の向きを出し、その向きに垂直な面へ全部の面を投影して、円を 1 つ、ランサックであてはめる(筒の表面は、円の上に並ぶ)---
    ch = part == P_CHASSIS
    rng = np.random.default_rng(1)
    for sx in (1, -1):
        rough = ch & (y < -0.42) & (ax > 0.07) & (ax < 0.27) & (z > 0.20) & (z < 0.48) & (np.sign(x) == sx)
        P3 = cen[rough]
        inl3 = P3
        d = np.array([0.0, 1.0, -0.25])
        d /= np.linalg.norm(d)
        for it in range(4):
            # 垂直な面の座標系 (e1, e2)
            e1 = np.cross(d, [0, 0, 1.0]); e1 /= np.linalg.norm(e1)
            e2 = np.cross(d, e1)
            Q = np.stack([P3 @ e1, P3 @ e2], axis=1)
            best = None
            for _ in range(600):
                i = rng.choice(len(Q), 3, replace=False)
                A_, B_, C_ = Q[i]
                dd = 2 * (A_[0] * (B_[1] - C_[1]) + B_[0] * (C_[1] - A_[1]) + C_[0] * (A_[1] - B_[1]))
                if abs(dd) < 1e-9:
                    continue
                ux = ((A_ @ A_) * (B_[1] - C_[1]) + (B_ @ B_) * (C_[1] - A_[1]) + (C_ @ C_) * (A_[1] - B_[1])) / dd
                uz = ((A_ @ A_) * (C_[0] - B_[0]) + (B_ @ B_) * (A_[0] - C_[0]) + (C_ @ C_) * (B_[0] - A_[0])) / dd
                rr = float(np.hypot(A_[0] - ux, A_[1] - uz))
                if not (0.035 <= rr <= 0.075):
                    continue
                inl = int((np.abs(np.hypot(Q[:, 0] - ux, Q[:, 1] - uz) - rr) < 0.004).sum())
                if best is None or inl > best[0]:
                    best = (inl, ux, uz, rr)
            inl, ux, uz, rr = best
            mask = np.abs(np.hypot(Q[:, 0] - ux, Q[:, 1] - uz) - rr) < 0.005
            inl3 = P3[mask]
            if it < 3 and mask.sum() > 20:                            # 内側の点から、軸の向きを出し直す(最後の 1 回は、向きを変えず、円だけ求める)
                w_, vec_ = np.linalg.eigh(np.cov((inl3 - inl3.mean(0)).T))
                d = vec_[:, -1] * (1 if vec_[1, -1] > 0 else -1)
        axis_pt = ux * e1 + uz * e2                                        # 軸が、垂直な面を通る点(d の成分はゼロ)
        al_in = (inl3 - axis_pt) @ d
        lo, hi = float(al_in.min()) - 0.02, float(al_in.max()) + 0.02
        al = (cen - axis_pt) @ d
        dist = np.linalg.norm((cen - axis_pt) - np.outer(al, d), axis=1)
        in_ax = (al > lo) & (al < hi) & (ax > 0.07) & (np.sign(x) == sx)
        shell = ch & in_ax & (dist < rr + 0.028)                       # 缶は、当てはめの円より太い所もあるので、ゆとりをもたせる
        cap = ch & in_ax & (dist < rr + 0.004) & ((al < lo + 0.04) | (al > hi - 0.04))
        cls[shell | cap] = STEEL
        print(f"  マフラー({'右' if sx > 0 else '左'}): 内側の点 {len(inl3)}/{len(P3)}・半径 {rr:.3f}・向き {d.round(2)}・長さ {hi - lo:.2f}・面 {int((shell | cap).sum())}")

    ch = part == P_CHASSIS
    # --- くちばし ---
    beak = ch & (y > 0.585) & (z > 0.50) & (z < 0.64) & (ax < 0.17) & (hd > 0.97)
    cls[beak] = BEAK
    cls[beak & (z < 0.545)] = BEAK2
    # --- 座席: 背中の後ろの、鞍型のくぼみ ---
    seat = ch & (y < -0.10) & (y > -0.58) & (z > 0.40) & (z < 0.62) & (ax < 0.165) & (n[:, 2] > -0.1)
    cls[seat] = SEAT
    cls = smooth_classes(cen, part, cls, k=14, rounds=2)
    return part, cls


def smooth_classes(cen, part, cls, k=24, rounds=3):
    """近くの面(同じ部品の中)の多数決で、色の境目の、ギザギザと、ぽつぽつを、ならす。"""
    from scipy.spatial import cKDTree
    out = cls.copy()
    for p in (P_CHASSIS, P_WHEEL, P_BARS, P_SCREEN):
        idx = np.where(part == p)[0]
        if len(idx) < k + 1:
            continue
        tree = cKDTree(cen[idx])
        _, nb = tree.query(cen[idx], k=k)
        for _ in range(rounds):
            c = out[idx]
            votes = np.zeros((len(idx), 14), dtype=np.int16)
            for j in range(k):
                np.add.at(votes, (np.arange(len(idx)), c[nb[:, j]]), 1)
            out[idx] = votes.argmax(1).astype(np.int8)
    return out


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    d = np.load(src)
    v, t, vis = d["v"], d["t"], d["vis"]
    island = np.load("work/meshy/island_label_face.npy")
    part, cls = classify(v, t, vis, island)
    np.savez_compressed(dst, part=part, cls=cls)
    for p, nm in PART_NAMES.items():
        print(f"{nm:10s}: {(part == p).sum()} 面")
    if "--view" in sys.argv:
        out = sys.argv[sys.argv.index("--view") + 1]
        fc = np.zeros((len(t), 3), dtype=np.uint8)
        for c, col in PALETTE.items():
            fc[cls == c] = col
        # 部品ごとに色を少し変えて、切り分けが分かるように(ただし、色のクラスは、そのまま)
        np.savez_compressed(out, v=v, t=t, fc=fc, keepmask=(part != P_DROP))
        # 部品の色分け(確認用): chassis = 黄 / wheel = 青 / handlebars = 赤 / windscreen = 水色 / exhaust = 緑
        pc = {P_CHASSIS: (240, 210, 60), P_WHEEL: (60, 110, 230), P_BARS: (230, 60, 60), P_SCREEN: (120, 220, 240)}
        fp = np.full((len(t), 3), 120, dtype=np.uint8)
        for p, col in pc.items():
            fp[part == p] = col
        np.savez_compressed(out.replace(".npz", "_parts.npz"), v=v, t=t, fc=fp, keepmask=(part != P_DROP))
        print("確認用:", out, "と", out.replace(".npz", "_parts.npz"))
