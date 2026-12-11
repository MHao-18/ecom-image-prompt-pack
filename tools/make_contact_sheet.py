# -*- coding: utf-8 -*-
"""把一个文件夹里的图拼成一张带标签的联络表（contact sheet）。

为什么要它：逐张 read_image 看 20 张图要 20 次工具调用；拼成一张再 read_image 一次搞定，
还能一眼看出"哪几张是同一个版式""编号对不对得上"。这是本工作台最省 token 的看图方式。

用法（PowerShell，路径带空格要加引号）：
    python tools/make_contact_sheet.py --src "<文件夹>" --out "<输出png>" [选项]

选项：
    --glob "M-*.jpg"     只取匹配的文件（默认取目录下所有图片）
    --recurse            递归子目录（默认只看这一层）
    --subdirs            每个子目录出一个大组，组名写在标签上
    --label-prefix M-    标签前缀（默认用文件名）
    --cols 4            每行几张（默认 4）
    --cell 320          每格宽（默认 320）
    --order natural     文件名自然排序（M-2 在 M-10 前面），默认
    --order lexical     字典序（M-01 < M-10）

输出：一张 PNG，每格左上有 "标签 宽x高"。
"""
import argparse
import os
import re
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("需要 Pillow：pip install pillow")

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def natural_key(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def glob_fullmatch(pattern, name):
    """把 --glob 的 '*' 当通配符，其余字符按字面匹配（文件名含 ( [ . 等正则元字符也不崩）。"""
    if not pattern:
        return True
    return re.fullmatch(re.escape(pattern).replace("\\*", ".*"), name) is not None


def collect(src, pattern, recurse, subdirs):
    groups = []
    if subdirs:
        for d in sorted(os.listdir(src)):
            p = os.path.join(src, d)
            if os.path.isdir(p):
                groups.append((d, collect(p, pattern, False, False)))
    else:
        items = []
        for f in sorted(os.listdir(src)):
            p = os.path.join(src, f)
            if os.path.isfile(p) and os.path.splitext(f)[1].lower() in IMG_EXT:
                if not glob_fullmatch(pattern, f):
                    continue
                items.append((os.path.splitext(f)[0], p))
        groups.append((os.path.basename(src.rstrip("\\/")) or src, items))
    if recurse and not subdirs:
        out = []
        for root, _dirs, files in os.walk(src):
            for f in sorted(files):
                if os.path.splitext(f)[1].lower() in IMG_EXT:
                    if not glob_fullmatch(pattern, f):
                        continue
                    out.append((os.path.splitext(f)[0], os.path.join(root, f)))
        groups = [("all", out)]
    return groups


def build(items, cols, cell_w, label_h=26):
    if not items:
        return None
    rows = (len(items) + cols - 1) // cols
    cell_h = int(cell_w * 1.18)
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), "white")
    d = ImageDraw.Draw(sheet)
    for idx, (label, path) in enumerate(items):
        r, c = divmod(idx, cols)
        x0, y0 = c * cell_w, r * cell_h
        try:
            im = Image.open(path).convert("RGB")
        except Exception as exc:  # noqa: BLE001
            d.text((x0 + 6, y0 + 6), "%s ERR %s" % (label, exc), fill="red")
            continue
        w, h = im.size
        avail_w, avail_h = cell_w - 14, cell_h - label_h - 14
        sc = min(avail_w / w, avail_h / h)
        im2 = im.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.LANCZOS)
        sheet.paste(im2, (x0 + (cell_w - im2.width) // 2, y0 + label_h + (avail_h - im2.height) // 2))
        d.rectangle([x0 + 3, y0 + 3, x0 + cell_w - 3, y0 + cell_h - 3], outline="#999")
        d.text((x0 + 7, y0 + 7), "%s  %dx%d" % (label, w, h), fill="black")
    return sheet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--glob", default="")
    ap.add_argument("--recurse", action="store_true")
    ap.add_argument("--subdirs", action="store_true")
    ap.add_argument("--label-prefix", default="")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--cell", type=int, default=320)
    ap.add_argument("--order", choices=["natural", "lexical"], default="natural")
    args = ap.parse_args()

    groups = collect(args.src, args.glob, args.recurse, args.subdirs)
    key = natural_key if args.order == "natural" else lambda s: s.lower()

    blocks = []
    for gname, items in groups:
        items.sort(key=lambda it: key(it[0]))
        if args.label_prefix:
            items = [(args.label_prefix + l, p) for l, p in items]
        if not items:
            continue
        blocks.append((gname, items))

    if not blocks:
        sys.exit("没找到图片：%s" % args.src)

    sheets = []
    for gname, items in blocks:
        sh = build(items, args.cols, args.cell)
        if sh is None:
            continue
        if len(blocks) > 1:
            d = ImageDraw.Draw(sh)
            d.text((8, sh.size[1] - 18), gname, fill="#333")
        sheets.append(sh)

    w = max(s.width for s in sheets)
    h = sum(s.height for s in sheets)
    out = Image.new("RGB", (w, h), "white")
    y = 0
    for s in sheets:
        out.paste(s, (0, y))
        y += s.height

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    out.save(args.out)
    print("saved %s  %dx%d  (%d groups, %d images)"
          % (args.out, out.width, out.height, len(sheets), sum(len(b[1]) for b in blocks)))


if __name__ == "__main__":
    main()
