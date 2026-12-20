"""Rebuild Hiyoko N56 Proto from scratch: textures -> shape in Blender -> .yft / .ytd -> stream/.
Hiyoko N56 Proto を最初から作り直す(テクスチャ → Blender で形 → .yft / .ytd → stream/ へ)。

Usage / 使い方:
    python -I -X utf8 tools/build_all.py

You do NOT need this to use the resource: the built files are already in stream/.
This is only for changing the model. 配布の版には、できあがりが stream/ に入っているので、モデルを変えたい人だけが使う。

Needs / 前提:
  - Blender 4.2 + Sollumz 2.9.x, and Pillow (Python).
  - A command-line converter built on CodeWalker.Core that does:  <exe> xml2bin <in.xml> <out>
    (CodeWalker's XML -> .yft / .ytd). Not included (license of the tool).
Set these environment variables (or put the programs where the defaults point):
  HIYOKO_N56_PROTO_BLENDER  path to blender(.exe)     default: "blender" on PATH
  HIYOKO_N56_PROTO_XML2BIN  path to the converter     required
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLENDER = Path(os.environ.get("HIYOKO_N56_PROTO_BLENDER", "blender"))
EXE = Path(os.environ["HIYOKO_N56_PROTO_XML2BIN"]) if os.environ.get("HIYOKO_N56_PROTO_XML2BIN") else None
WORK = ROOT / "work" / "build"
STREAM = ROOT / "stream"
NAME = "hiyoko_n56_proto"
TEXTURES = ("hiyoko_n56_proto_parts", "hiyoko_n56_proto_lights", "hiyoko_n56_proto_glass", "hiyoko_n56_proto_metal")


def run(cmd, **kw):
    cmd = [str(c) for c in cmd]
    print(">", " ".join(cmd))
    r = subprocess.run(cmd, **kw)
    if r.returncode != 0:
        sys.exit(f"失敗: {cmd[0]} (終了コード {r.returncode})")


if EXE is None or not EXE.exists():
    sys.exit("HIYOKO_N56_PROTO_XML2BIN: set the path of the xml2bin converter. / xml2bin の変換ツールの場所を、環境変数 HIYOKO_N56_PROTO_XML2BIN に入れてください。")
if not (BLENDER.exists() or shutil.which(str(BLENDER))):
    sys.exit("HIYOKO_N56_PROTO_BLENDER: Blender not found. / Blender が見つかりません。")

WORK.mkdir(parents=True, exist_ok=True)
STREAM.mkdir(parents=True, exist_ok=True)

# 1. テクスチャ(DXT1 の DDS)
tex = WORK / "tex"
run([sys.executable, "-I", "-X", "utf8", ROOT / "tools" / "make_texture.py", tex])

# 2. Blender で形を作り、.yft.xml を書き出す
run([BLENDER, "-b", "-P", ROOT / "tools" / "build_bike.py", "--", WORK, WORK / f"{NAME}.blend"])

# 3. ytd(テクスチャ辞書): <NAME>.ytd.xml と、同名のフォルダに DDS
ytd_dir = WORK / "ytd"
folder = ytd_dir / NAME
folder.mkdir(parents=True, exist_ok=True)
items = []
for t in TEXTURES:
    shutil.copyfile(tex / f"{t}.dds", folder / f"{t}.dds")
    items.append(f''' <Item>
  <Name>{t}</Name>
  <Unk32 value="128" />
  <Usage>DIFFUSE</Usage>
  <UsageFlags>X32, X64, X128, UNK24</UsageFlags>
  <ExtraFlags value="0" />
  <Width value="64" />
  <Height value="64" />
  <MipLevels value="5" />
  <Format>D3DFMT_A8R8G8B8</Format>
  <FileName>{t}.dds</FileName>
 </Item>''')
(ytd_dir / f"{NAME}.ytd.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<TextureDictionary>\n' + "\n".join(items) + "\n</TextureDictionary>\n", encoding="utf-8")

# 4. ゲームの形式へ
run([EXE, "xml2bin", WORK / f"{NAME}.yft.xml", STREAM / f"{NAME}.yft"])
for mod_xml in sorted(WORK.glob(f"{NAME}_exh_*.yft.xml")):                  # 改造マフラー(build_bike.py が書き出す)
    run([EXE, "xml2bin", mod_xml, STREAM / mod_xml.name.replace(".yft.xml", ".yft")])
run([EXE, "xml2bin", ytd_dir / f"{NAME}.ytd.xml", STREAM / f"{NAME}.ytd"])
print("できた:", [p.name for p in sorted(STREAM.iterdir())])
