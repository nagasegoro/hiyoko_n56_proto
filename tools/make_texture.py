"""Hiyoko N56 Proto 用の小さいテクスチャ(単色のマスを並べた 64x64)を作る。
  hiyoko_n56_proto_parts  … 部品の色(4x4 のマス。下の PARTS)
  hiyoko_n56_proto_lights … ライト(0,0=ヘッドライトの白 / 1,0=テールの赤 / 2,0=ウインカーの橙)
  hiyoko_n56_proto_glass  … 風防(薄い青灰色・半透明)
  hiyoko_n56_proto_metal  … 金属(全部同じ鋼色。明るいほど、つやが強い)
マスは 4x4(1 マス 16px)。出力: <out>/<名前>.png(確認用)と <名前>.dds(無圧縮 A8R8G8B8 + ミップマップ。ytd 用)。
使い方: python -I -X utf8 tools/make_texture.py <出力フォルダ>
"""
import struct
import sys
from pathlib import Path

try:
    from PIL import Image          # Blender 付属の Python には無い(色の表だけ読み込むときは、無くてよい)
except ImportError:
    Image = None

CELL = 16
PARTS = {                                                  # マス (x, y) → 色(元の四面図から。tools/meshy_colors.py の COLORS と同じ)
    (0, 0): (90, 58, 42),          # 座席(こげ茶)
    (1, 0): (58, 59, 62),          # 黒(グリップ・ミラー)
    (2, 0): (212, 164, 58),        # ホイール(金)
    (3, 0): (43, 43, 45),          # タイヤ
    (0, 1): (154, 156, 159),       # 下の機械(灰)
}
PARTS_DEFAULT = (58, 59, 62)
LIGHTS = {(0, 0): (255, 247, 220), (1, 0): (205, 10, 10), (2, 0): (255, 140, 10)}
METAL_COLOR = (195, 198, 200)                              # 銀(マフラー・ハンドル・ボルト)
GLASS_COLOR = (200, 225, 235, 95)                          # R, G, B, 透明度(255 = 不透明)


def atlas(cells, default, mode="RGB"):
    im = Image.new(mode, (CELL * 4, CELL * 4), default)
    for (cx, cy), col in cells.items():
        im.paste(Image.new(mode, (CELL, CELL), col), (cx * CELL, cy * CELL))
    return im


def mip_chain(im):
    out = [im]
    while out[-1].width > 4:
        w = out[-1].width // 2
        out.append(out[-1].resize((w, w), Image.BOX))
    return out


def write_dds(path, levels):
    """無圧縮(A8R8G8B8)の DDS。DXT1 は小さいミップで、となりのマスの色が混ざり、ゲームの中で色が違って見えたので使わない。"""
    w = levels[0].width
    payload = b""
    for lv in levels:
        r, g, b, a = lv.convert("RGBA").split()
        payload += Image.merge("RGBA", (b, g, r, a)).tobytes()          # メモリの並び = B G R A
    flags = 0x1 | 0x2 | 0x4 | 0x8 | 0x1000 | 0x20000
    pixelformat = struct.pack("<II4sIIIII", 32, 0x41, bytes(4), 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    header = b"DDS " + struct.pack("<7I", 124, flags, w, w, w * 4, 0, len(levels)) + bytes(44) + pixelformat
    header += struct.pack("<5I", 0x1000 | 0x8 | 0x400000, 0, 0, 0, 0)
    assert len(header) == 128
    Path(path).write_bytes(header + payload)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    jobs = (("hiyoko_n56_proto_parts", PARTS, PARTS_DEFAULT, "RGB"), ("hiyoko_n56_proto_lights", LIGHTS, (0, 0, 0), "RGB"),
            ("hiyoko_n56_proto_glass", {}, GLASS_COLOR, "RGBA"), ("hiyoko_n56_proto_metal", {}, METAL_COLOR, "RGB"))
    for name, cells, default, mode in jobs:
        im = atlas(cells, default, mode)
        im.save(out / f"{name}.png")
        write_dds(out / f"{name}.dds", mip_chain(im))
        print("書き出し:", out / f"{name}.dds", f"({len(mip_chain(im))} 段のミップマップ)")
