"""Meshy の面を、つながった塊(島)ごとに番号を付ける(大きい順に 0, 1, 2 …)。
使い方: python -I -X utf8 tools/meshy_islands.py work/meshy/stage1.npz work/meshy/island_label_face.npy
"""
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

d = np.load(sys.argv[1])
t = d["t"]
nv = int(t.max()) + 1
a = np.concatenate([t[:, 0], t[:, 1], t[:, 2]])
b = np.concatenate([t[:, 1], t[:, 2], t[:, 0]])
_, lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(nv, nv)), directed=False)
face = lab[t[:, 0]]
order = np.argsort(-np.bincount(face))
rank = np.empty_like(order)
rank[order] = np.arange(len(order))
np.save(sys.argv[2], rank[face])
print(f"島 {len(order)} 個。大きい順: {np.sort(np.bincount(face))[::-1][:5]}")
