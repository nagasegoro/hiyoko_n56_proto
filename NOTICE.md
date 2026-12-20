# Notice / 表記

## 3D model / 3D モデル

**Model created with Meshy – CC BY 4.0 License**

- License: Creative Commons Attribution 4.0 International (CC BY 4.0) — https://creativecommons.org/licenses/by/4.0/
- Source: the base 3D model of the duck-shaped body was generated with Meshy (https://www.meshy.ai/).
- Applies to: the vehicle model `stream/hiyoko_n56_proto.yft` (the shape is derived from that base model).

### Changes made to the base model / 元のモデルから変えた点
The base model was modified by N.GORO & Claude for use as a GTA V / FiveM vehicle:
- re-oriented and scaled to the vehicle's coordinate system; split into the vehicle parts the game needs (body, wheel, handlebars, windscreen, seat, exhaust, headlights);
- the wheel's tire and rim band were rebuilt as surfaces of revolution; the tire was made narrower;
- hidden / broken pieces inside the body were removed; a wheel well (arch and side walls) was added;
- colors were assigned per part (the base model had no textures); the triangle count was reduced and the surface was smoothed;
- lamps (tail light, turn indicators) and a license plate were added.

元のモデル(Meshy で生成)を、GTA V / FiveM の乗り物として使うために、N.GORO & Claude が次のように変えました: 向きと大きさをそろえ、ゲームに必要な部品(車体・車輪・ハンドル・風防・座席・マフラー・ヘッドライト)に切り分けた / タイヤとホイールの外周を回転体で作り直し、タイヤを細くした / 車体の中の見えない部分・壊れた部分を取り、タイヤハウス(屋根と壁)を足した / 部品ごとに色を付けた(元のモデルには絵が無い)・三角形を減らし、面をなめらかにした / テールランプ・ウインカー・ナンバープレートを足した。

## Everything else / それ以外

The scripts, the settings (`data/*.meta`), the textures in `stream/hiyoko_n56_proto.ytd` (small flat-color atlases made for this vehicle) and the tools are original and licensed under the MIT License (see `LICENSE`).
The game's own shared textures (for example `vehicle_generic_smallspecmap` and the license plate textures) and the engine sound (`daemon`) are only referenced by name; they come from the game itself and are not included.

スクリプト・設定(`data/*.meta`)・`stream/hiyoko_n56_proto.ytd` の絵(この乗り物のために作った、単色のマスの小さな絵)・道具は自作で、MIT ライセンスです(`LICENSE`)。ゲーム共通の絵(`vehicle_generic_smallspecmap`・ナンバーの絵など)とエンジン音(`daemon`)は、名前で呼んでいるだけで、ゲーム本体のものです(入っていません)。
