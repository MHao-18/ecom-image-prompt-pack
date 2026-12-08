# -*- coding: utf-8 -*-
"""检查 markdown 里引用的本地文件路径是否都存在（死链检查）。

为什么需要它：出图提示词文档里到处写 `1-竞品图\\主图\\主图_01.jpg` 这种相对路径，
改一次目录结构就会有几十处悄悄失效，肉眼扫不出来。

用法：
    python tools/check_refs.py --root "<基准目录>" <file.md> [file2.md ...]
    python tools/check_refs.py --root "<基准目录>" --extra-root "<另一个基准目录>" <file.md>

判定逻辑：
    1. 扫描所有图片/文档扩展名的出现位置；
    2. 从扩展名往左扩张，取出**所有可能的候选前缀**（每遇到一个空格或行首就切一刀）；
    3. 用 --root / --extra-root / 文档所在目录 依次解析，最长且真实存在的那条算命中；
    4. 候选里含目录分隔符却一条都解析不到 → MISSING（真死链）；
       候选只是裸文件名 → 归为 bare，多半是表格"目录列 + 文件名列"分列写法，不算错。
"""
import argparse
import os
import re
import sys

EXT_RE = re.compile(r"\.(jpg|jpeg|png|webp|bmp|pdf|md|txt|docx|xlsx)\b", re.I)
# 路径里可以出现的字符（扩张左边界用）
PATHY = re.compile(r"[\w一-鿿 .\\/\-]")
# 明确切断扩张的字符
BREAK = set("|>*`\"'（）「」【】，。；：、！？（）\n\r\t")


def candidate_starts(text, end):
    """返回 end 之前所有可能的候选起点（含 end 本身往前扫）。"""
    starts = []
    s = end
    while s > 0:
        ch = text[s - 1]
        if ch in BREAK or not PATHY.match(ch):
            break
        s -= 1
    # 在这段可扩张区间里，按"空格/换行"再切
    cur = s
    for i in range(s, end):
        if text[i] == " ":
            starts.append(cur)
            cur = i + 1
    starts.append(cur)
    starts.append(end)  # 裸文件名
    return [x for x in dict.fromkeys(starts) if x < end]


def resolve(path, roots):
    p = path.strip()
    for root in roots:
        cand = os.path.join(root, p)
        if os.path.exists(cand):
            return cand
    if os.path.exists(p):
        return os.path.abspath(p)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--root", default="")
    ap.add_argument("--extra-root", action="append", default=[])
    ap.add_argument("--quiet-bare", action="store_true", help="不打印 bare 明细")
    args = ap.parse_args()

    total_missing = 0
    for md in args.files:
        md = os.path.abspath(md)
        with open(md, "r", encoding="utf-8") as f:
            text = f.read()
        roots = [os.path.abspath(p) for p in ([args.root] if args.root else []) + args.extra_root]
        roots.append(os.path.dirname(md))

        hits, missing, bare = set(), set(), set()
        for m in EXT_RE.finditer(text):
            end = m.end()
            cands = [text[s:end] for s in candidate_starts(text, end)]
            cands = [c for c in cands if c.strip()]
            best = None
            for seg in cands:
                hit = resolve(seg, roots)
                if hit and (best is None or len(seg) > len(best[0])):
                    best = (seg, hit)
            if best:
                hits.add(best[0])
                continue
            # 都没解析到：含分隔符的算死链，纯文件名的算 bare
            seps = [c for c in cands if ("\\" in c or "/" in c)]
            if seps:
                missing.add(max(seps, key=len))
            elif cands:
                bare.add(cands[-1])

        total_missing += len(missing)
        print("=" * 72)
        print(md)
        print("  resolved: %d   missing: %d   bare(table-column): %d"
              % (len(hits), len(missing), len(bare)))
        for p in sorted(missing):
            print("  MISSING : %s" % p)
        if bare and not args.quiet_bare:
            uniq = sorted(bare)
            print("  bare    : %s%s" % (", ".join(uniq[:14]), " ..." if len(uniq) > 14 else ""))
    print("=" * 72)
    print("total missing: %d" % total_missing)
    return 1 if total_missing else 0


if __name__ == "__main__":
    sys.exit(main())
