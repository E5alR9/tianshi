#!/usr/bin/env python3
"""沿用 render_compare.py 的同一鏡頭與打光，輸出 7152e20 與異徑候選的側面對照。"""
import ast, math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'tools'))
from build_f40 import decode, positions

source = ROOT / 'tools/render_compare.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
keep = []
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name in {'load_mesh', 'rasterize'}:
        keep.append(node)
    elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'ROLE_COLORS' for t in node.targets):
        keep.append(node)
env = dict(np=np, math=math, Path=Path, Image=Image, ImageDraw=ImageDraw, decode=decode, positions=positions)
exec(compile(ast.Module(body=keep, type_ignores=[]), str(source), 'exec'), env)
load_mesh, rasterize = env['load_mesh'], env['rasterize']

fontpath = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font = ImageFont.truetype(fontpath, 25)
small = ImageFont.truetype(fontpath, 21)

def panel(mesh, size=(1000, 430)):
    im = rasterize(*mesh, 'side', size=size)
    d = ImageDraw.Draw(im)
    W, H = size
    scale = W * .90 / 4.85
    gy = .54 * scale + H * .56
    d.line((0, gy, W, gy), fill=(0, 145, 80), width=1)
    return im

def crops(mesh):
    # 與整車相同方向；放大前後輪，兩版使用完全相同的投影。
    ppm = 700
    out = []
    for cy in [-1.225, 1.225]:
        W, H = 500, 370
        # side 鏡頭：right = up × camera = (0,0,1) × (1,0,0) = (0,1,0)
        ppm = 420
        im = rasterize(*mesh, 'side', size=(W, H), exact_ortho=(ppm, W / 2 - cy * ppm, H - 22))
        d = ImageDraw.Draw(im)
        d.line((0, H - 22, W, H - 22), fill=(0, 145, 80), width=1)
        out.append(im)
    return out

def main():
    rows = []
    for lod, name in [('near', 'car16.bin'), ('far', 'far16.bin')]:
        a = load_mesh(ROOT / 'media' / name)
        b = load_mesh(HERE / 'media' / name)
        rows.append((lod, a, b))

    W, fullH, cropH = 1000, 430, 370
    rowH = 44 + fullH + cropH
    canvas = Image.new('RGB', (W * 2 + 12, rowH * 2), (245, 246, 248))
    d = ImageDraw.Draw(canvas)
    for j, (lod, a, b) in enumerate(rows):
        for i, mesh in enumerate([a, b]):
            x, y = i * (W + 12), j * rowH
            d.rectangle((x, y, x + W, y + 43), fill=(28, 32, 40))
            title = (f'7152e20｜{lod}｜前後半徑 335 mm' if i == 0 else
                     f'異徑視覺候選｜{lod}｜前 313.9 mm／後 333.15 mm')
            d.text((x + 14, y + 5), title, font=font, fill=(255, 255, 255))
            canvas.paste(panel(mesh), (x, y + 44))
            for k, c in enumerate(crops(mesh)):
                canvas.paste(c, (x + k * 500, y + 44 + fullH))
                label = '前輪（駕駛者左側）' if k == 0 else '後輪（駕駛者左側）'
                ly = y + 44 + fullH + 5
                d.rectangle((x + k * 500 + 5, ly - 2, x + k * 500 + 235, ly + 28), fill=(236, 238, 242))
                d.text((x + k * 500 + 10, ly), label, font=small, fill=(30, 30, 30))
    out = HERE / 'compare_side.png'
    canvas.save(out, optimize=True)
    print(out)

    ref = Path('/tmp/f40ref/patent_side.jpg')
    if len(sys.argv) > 1:
        ref = Path(sys.argv[1])
    if ref.exists():
        bp = Image.open(ref).convert('RGB')
        box = (110, 740, 1935, 1310)
        bp = bp.crop(box)
        ppm = (1537.0 - 563.5) / 2.450
        ou = .5 * (563.5 + 1537.0) - box[0]
        ov = 1269.0 - box[1]
        panels = []
        for folder, title in [(ROOT / 'media', '7152e20'), (HERE / 'media', '異徑視覺候選')]:
            im = rasterize(*load_mesh(folder / 'car16.bin'), 'side', size=bp.size,
                           bg=(255, 255, 255), exact_ortho=(ppm, ou, ov))
            ink = np.clip((232.0 - np.asarray(bp).mean(2)) / 130.0, 0, 1)[:, :, None]
            arr = np.asarray(im, dtype=float) * .78 + 255 * .22
            arr = arr * (1 - ink * .92) + np.array([0., 35., 155.]) * ink * .92
            ovim = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
            ImageDraw.Draw(ovim).line((0, ov, bp.width, ov), fill=(0, 165, 80), width=2)
            c = Image.new('RGB', (bp.width, bp.height + 44), (28, 32, 40))
            c.paste(ovim, (0, 44))
            ImageDraw.Draw(c).text((14, 5), f'{title}｜US Patent D306,274 Fig. 1｜地面線 z=0、軸距 2450 mm',
                                  font=font, fill=(255, 255, 255))
            panels.append(c)
        outim = Image.new('RGB', (bp.width, (bp.height + 44) * 2))
        for i, c in enumerate(panels):
            outim.paste(c, (0, i * c.height))
        outim.save(HERE / 'overlay_blueprint_side.png', optimize=True)
        print(HERE / 'overlay_blueprint_side.png')

if __name__ == '__main__':
    main()
