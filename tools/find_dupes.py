# -*- coding: utf-8 -*-
"""找出跨文件夹的同源重复图片（同一张图在兄弟夹里叫了别的名）。

为什么需要它：素材是活的——用户会改名、挪图、删图，产物里的路径跟着失效；
而同一个竞品主图在 A 夹叫 `M-16.jpg`、在 B 夹叫 `主图_01.jpg`，
**只看名字会以为找错了，MD5 才能把"缺的那张"认出来并原样复制回去**（案例 34）。

用法：
    python tools/find_dupes.py <根目录>
    python tools/find_dupes.py <根目录> --ext jpg,png
    python tools/find_dupes.py <根目录> --min-size 2048

输出：每组同源文件（>=2 个、且分属不同文件夹）打印一个 MD5 和各自的相对路径。
这是"认亲"工具，不改文件——复制回来由人/agent 决定。
"""
import argparse
import hashlib
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="要扫的总目录（通常是放各个素材夹的上级目录）")
    ap.add_argument("--ext", default="jpg,jpeg,png,webp", help="图片扩展名，逗号分隔")
    ap.add_argument("--min-size", type=int, default=1024, help="小于这个字节数的文件跳过")
    ap.add_argument("--all-dirs", action="store_true", help="同一文件夹内的重复也打印")
    args = ap.parse_args()

    exts = {e.strip().lower().lstrip(".") for e in args.ext.split(",") if e.strip()}
    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print("目录不存在：%s" % root)
        return 2

    buckets = {}
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            ext = os.path.splitext(name)[1].lower().lstrip(".")
            if ext not in exts:
                continue
            full = os.path.join(dirpath, name)
            try:
                if os.path.getsize(full) < args.min_size:
                    continue
                key = md5(full)
            except OSError:
                continue
            buckets.setdefault(key, []).append(full)

    groups = []
    for key, paths in buckets.items():
        if len(paths) < 2:
            continue
        dirs = {os.path.dirname(p) for p in paths}
        if len(dirs) < 2 and not args.all_dirs:
            continue
        groups.append((key, sorted(paths)))

    groups.sort(key=lambda g: g[0])
    print("=== 跨文件夹同源文件（%d 组）===" % len(groups))
    for key, paths in groups:
        print("[%s]" % key[:10])
        for p in paths:
            print("  %s" % os.path.relpath(p, root))
    print("=" * 60)
    print("groups: %d" % len(groups))
    return 0


if __name__ == "__main__":
    sys.exit(main())
