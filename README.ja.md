# hiyoko_n56_proto(Hiyoko N56 Proto)

FiveM 用の、アヒルの形の **1 輪バイク**です。黄色いアヒルの体が、大きな車輪 1 つに乗っています。目がヘッドライト、尾の先に横長のテールランプ、ほっぺにウインカー、頭にガラスの風防、2 本のマフラー、ナンバープレートが付いています。

> **状態: 試作(v0.1.0)。** 作者がゲームで出して乗りました。表示される・乗って走れる・ライトとナンバーが出る、を確かめています。走りは、まだ調整中です(「わかっている問題」を見てください)。

ほかのリソースは要りません(ふつうの乗り物のリソースなので、どのフレームワークでも動きます)。

## 入れ方
1. フォルダを `resources/` に入れます。**フォルダ名は `hiyoko_n56_proto`** にしてください。`server.cfg` に `ensure hiyoko_n56_proto` を足します。
2. モデル名 `hiyoko_n56_proto` で出します(例: Qbox の管理者なら `/car hiyoko_n56_proto`、スクリプトなら `CreateVehicle(`hiyoko_n56_proto`, ...)`)。ゲームの中の名前は **Hiyoko N56 Proto**(メーカー: N.GORO)です。
3. **Qbox(任意)**: サーバーの警告 `No vehicle type found for model`(害はない)を消し、ショップ・ガレージがこのバイクを知るようにするには、`install/qbx_core_vehicles.lua` の 1 件を、`qbx_core/shared/vehicles.lua` に貼ります。

## バイクについて
| | |
|---|---|
| 大きさ | 長さ 約 1.5 m・幅 約 0.75 m・車輪 1 つ(直径 0.66 m) |
| 席 | 1 つ(運転する人)。レイアウト `LAYOUT_BIKE_SCOOTER` |
| 色 | 黄色(色番号 88 / 89)。体は塗り直せます(主の色) |
| ライト | ヘッドライト(目)・横長のテール / ブレーキランプ・ウインカー 4 つ・ナンバープレート |
| 走り | 180 kg・6 段。**最高速は `client.lua` で時速 150 km に制限**(それより速いと、1 輪のつり合いが不安定になる) |
| エンジン音 | Western Daemon のもの(`audioNameHash daemon`) |

### 「1 輪」のしくみ
GTA のバイクの物理には、前輪と後輪が要ります。見えている大きな車輪が前輪(`wheel_lf`)で、後輪(`wheel_lr`)は、その 0.45 m 後ろにある、物理のためだけの車輪です(体の下に隠れていて、見た目の部品は数 mm)。そのため、車輪の間がとても短い、ふつうのバイクとして動きます。

### `client.lua` がしていること
- ゲームの中の名前を設定する。
- 最高速を時速 150 km に制限する(`MAX_KMH`。`0` = 制限なし)。
- **後輪のホイールの改造**(改造の番号 24)を、標準に戻す(隠れた後輪の所に、改造のホイールが描かれてしまうため)。

## モデルを作り直す(任意)
できあがりは `stream/` に入っているので、これはモデルを変えたい人だけのためです。モデルは、Meshy で作った元のモデル(**入っていません**)から、`tools/` の道具で、次の順に作ります。
1. `blender -b -P tools/meshy_stage1.py -- <model.glb> work/meshy/stage1.npz`(向き・大きさ・見える面)
2. `python tools/meshy_islands.py work/meshy/stage1.npz work/meshy/island_label_face.npy`
3. `python tools/meshy_stage2.py work/meshy/stage1.npz work/meshy/stage2.npz`
4. `python tools/meshy_segments.py 9 work/meshy/seg_9.npz`
5. `python tools/meshy_parts_v2.py`・`python tools/meshy_split_fivem.py`・`python tools/meshy_colors.py`
6. `python tools/build_all.py`(Blender 4.2 + Sollumz 2.9.x・Pillow・numpy / scipy と、CodeWalker.Core で作ったコマンドラインの `xml2bin` 変換ツールが要ります。変換ツールは入っていません。`HIYOKO_N56_PROTO_BLENDER` と `HIYOKO_N56_PROTO_XML2BIN` を設定)。

道具の中の数字(切る線・色・部品の位置)は、この元のモデルに合わせて決めたものです。`tools/render_preview.py` は確認の絵を描き、`tools/make_release.py` は配布用の zip を作ります。`dev/diag.lua` と `dev/server.lua` は開発用の道具(AI が乗る走りの試験と、乗っている間の記録)で、読み込んでいません(使うときは `fxmanifest.lua` に足します)。

## わかっている問題
- **速いとき**: 時速 150 km くらいを超えると、左右に揺れ始め、操作できなくなることがあるので、速度を制限しています。速いときに急に曲がると、跳ねることがあります。
- 少し前のめりで走ります。
- 隠れた後輪の所の地面に、ゲームの「タイヤの下の影」が小さく出ます。
- 前輪のホイールの改造は、試していません(改造のホイールが、バイクの車輪と重なるかもしれません)。
- 改造キットの部品はありません(マフラーの選択肢は作りましたが、いったん止めています)。

## ライセンス
- **コード・設定・絵・道具: MIT**(`LICENSE`)。Copyright (c) 2026 N.GORO & Claude。
- **3D モデル: Model created with Meshy – CC BY 4.0 License**(https://creativecommons.org/licenses/by/4.0/)。乗り物のモデル `stream/hiyoko_n56_proto.yft` は、Meshy で作った元のモデルをもとに、N.GORO & Claude が変えたものです。表記と、変えた点の一覧は `NOTICE.md` にあります。
