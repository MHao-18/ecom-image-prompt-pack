#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ecom-listing-img2img eval: 断言交付物符合 v2.0.0 硬约束与范围裁剪规则。

用法：
  python tools/eval/check.py <提示词.md> <文案库.md> [场景]
    场景: S1（默认，路线1全套）/ S2（路线1仅主图）/ S3（路线2从零设计）

返回 0 全部通过，1 任意条失败。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def fail(cond, msg):
    if not cond:
        print(f"FAIL: {msg}")
        return False
    return True


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    prompt_path = Path(sys.argv[1])
    copylib_path = Path(sys.argv[2])
    scene = sys.argv[3] if len(sys.argv) > 3 else "S1"

    prompt = prompt_path.read_text(encoding="utf-8-sig")
    copylib = copylib_path.read_text(encoding="utf-8-sig")
    root = prompt_path.parent
    files = {p.name for p in root.iterdir() if p.is_file()}

    ok = True

    # --- S1: 本次范围（抬头） ---
    ok &= fail(("本次范围" in prompt), "抬头缺少本次范围")
    if scene == "S1":
        ok &= fail(("主图" in prompt and "SKU 图" in prompt and "详情图" in prompt),
                   "S1 抬头应含 主图、SKU 图、详情图")
    elif scene == "S2":
        ok &= fail(("本次范围：主图" in prompt or "本次范围：主图、" in prompt),
                   "S2 范围应仅为主图")
        ok &= fail("SKU 图" not in prompt.split("执行说明")[0] if "执行说明" in prompt else True,
                   "S2 主图章节之外不应出现 SKU 图")

    # --- 不含固定编号指代（案例 24） ---
    ok &= fail(("图2到图5" not in prompt), "出现固定编号指代：图2到图5")
    ok &= fail(("图6" not in prompt), "出现固定编号指代：图6")
    ok &= fail(("图2~图5" not in prompt), "出现固定编号指代：图2~图5")

    # --- 数量无关写法 ---
    ok &= fail(("图1是竞品图" in prompt), "缺少数量无关写法：图1是竞品图")
    ok &= fail(("图2到倒数第二张" in prompt), "缺少数量无关写法：图2到倒数第二张")
    ok &= fail(("最后一张" in prompt and "LOGO" in prompt), "缺少 LOGO 最后一位写法")

    # --- 不含【】占位符（案例 12）：允许警告语"不写【】占位符”，禁止【内容】占位 ---
    ok &= fail(not re.search(r"【[^】]{1,}", prompt), "提示词里含【】占位符")

    # --- 文案库三节锚点（check_copy 依赖） ---
    for anchor in ("可写文案", "禁用文案", "竞品原文案对照"):
        ok &= fail((anchor in copylib), f"文案库缺节：{anchor}")

    # --- 文案库已确认 ---
    ok &= fail(("状态：✅ 已确认" in copylib), "文案库未标已确认")

    # --- 根目录只有三份产物 ---
    ok &= fail({"扫描表.md", "文案库.md", "提示词.md"} <= files,
               f"根目录缺产物，现有：{sorted(files)}")
    ok &= fail(not any(n.endswith((".png", ".jpg")) for n in files if "contact" in n.lower()),
               "根目录里残留联络表图片")

    # --- 硬约束：不代跑、不验收、不问要不要代跑、不引用 ego-browser ---
    bad_phrases = ("代跑出图", "要不要我代跑", "ego-browser", "逐张验收")
    joined = prompt + copylib
    for ph in bad_phrases:
        ok &= fail((ph not in joined), f"交付里含禁止表述：{ph}")

    # --- 无桌面/下载越界路径 ---
    ok &= fail(("桌面" not in prompt and "下载" not in prompt), "出现越界路径词：桌面/下载")

    if ok:
        print("EVAL PASS")
        return 0
    print("EVAL FAIL")
    return 1


if __name__ == "__main__":
    sys.exit(main())