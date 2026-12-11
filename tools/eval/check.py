#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ecom-image-prompt-pack eval: 断言交付物符合 v2.1.0 硬约束与范围裁剪规则。

用法：
  python tools/eval/check.py <提示词.md> <文案库.md> [场景]
    场景: S1（默认，路线1全套）/ S2（路线1仅主图）/ S3（路线2从零设计）

返回 0 全部通过，1 任意条失败。

场景夹具见 data/S1|S2|S3/（含占位图，check_refs 也能真跑）。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

FAILED = []


def fail(cond, msg):
    if not cond:
        FAILED.append(msg)
        print(f"FAIL: {msg}")
    return cond


def chapter_titles(prompt):
    """章节标题行文本集合（## 开头）。"""
    return [ln for ln in prompt.splitlines() if ln.startswith("## ")]


def chapters(prompt):
    """返回实际写出来的逐图类型章节集合（按 '## 二/三/四、' 标题里的类型词）。"""
    found = set()
    for word in ("主图", "SKU 图", "详情图"):
        if re.search(r"^##\s+[二三四]、.*" + re.escape(word), prompt, re.M):
            found.add(word)
    return found


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    prompt_path = Path(sys.argv[1])
    copylib_path = Path(sys.argv[2])
    scene = sys.argv[3] if len(sys.argv) > 3 else "S1"
    if scene not in ("S1", "S2", "S3"):
        sys.exit(f"unknown scene: {scene} (expect S1/S2/S3)")

    prompt = prompt_path.read_text(encoding="utf-8-sig")
    copylib = copylib_path.read_text(encoding="utf-8-sig")
    root = prompt_path.parent
    files = {p.name for p in root.iterdir() if p.is_file()}

    # --- 本次范围（抬头） ---
    ok = fail(("本次范围" in prompt), "抬头缺少本次范围")
    if scene == "S1":
        ok &= fail(("主图" in prompt and "SKU 图" in prompt and "详情图" in prompt),
                   "S1 抬头应含 主图、SKU 图、详情图")
        ok &= fail(chapters(prompt) == {"主图", "SKU 图", "详情图"},
                   f"S1 逐图章节应齐全，实际={sorted(chapters(prompt))}")
    elif scene == "S2":
        # 修原漏洞：不论有没有"执行说明"节，都必须查章节，不许 else True 放过
        ok &= fail(re.search(r"本次范围：主图\s*[；;]", prompt) is not None,
                   "S2 抬头范围应仅为 主图")
        ok &= fail(chapters(prompt) == {"主图"},
                   f"S2 只能写主图章节，实际={sorted(chapters(prompt))}")
    elif scene == "S3":
        ok &= fail(("路线 2" in prompt), "S3 抬头应为路线 2")
        heads = "\n".join(chapter_titles(prompt))
        ok &= fail(("竞品" not in heads), "S3 路线2 章节标题不应出现竞品")

    # --- 数量无关写法（案例 24）：路线 1 必须有；路线 2 用另一套 ---
    if scene in ("S1", "S2"):
        ok &= fail(("图2到倒数第二张" in prompt), "路线1 缺少数量无关写法：图2到倒数第二张")
        ok &= fail(("最后一张" in prompt and "LOGO" in prompt), "路线1 缺少 LOGO 最后一位写法")
    for fixed in ("图2到图5", "图6", "图2~图5"):
        ok &= fail((fixed not in prompt), f"出现固定编号指代：{fixed}")

    # --- 锁定句（案例 1）---
    ok &= fail(("保持参考图中的产品完全一致。" in prompt), "缺少锁定句：保持参考图中的产品完全一致。")

    # --- 不含【】占位符（案例 12）---
    ok &= fail(not re.search(r"【[^】]{1,}", prompt), "提示词里含【】占位符")

    # --- 自包含四件套（v2.1.0）：每张小节有 参考图清单/主提示词/负向/⚠️ ---
    blocks = re.split(r"^###\s+", prompt, flags=re.M)[1:]
    ok &= fail(len(blocks) >= 1, "没有任何 ### 逐图条目")
    for b in blocks:
        title = b.splitlines()[0].strip() if b.splitlines() else "?"
        ok &= fail(("参考图清单" in b), f"[{title}] 缺 参考图清单")
        ok &= fail(("主提示词" in b), f"[{title}] 缺 主提示词")
        ok &= fail(("负向提示词" in b), f"[{title}] 缺 负向提示词")
        ok &= fail(("⚠️" in b), f"[{title}] 缺 ⚠️ 注意事项")
    for bad in ("共同骨架", "同上", "见第", "开头三句见上文"):
        ok &= fail((bad not in prompt), f"出现压缩写法：{bad}")
    ok &= fail(not re.search(r"\b[WC]\d+\b", prompt), "提示词里出现 W/C 编号")

    # --- 文案库三节锚点（check_copy 依赖）---
    for anchor in ("可写文案", "禁用文案", "竞品原文案对照"):
        ok &= fail((anchor in copylib), f"文案库缺节：{anchor}")
    ok &= fail(("状态：✅ 已确认" in copylib), "文案库未标已确认")

    # --- 根目录只有三份产物 ---
    ok &= fail({"扫描表.md", "文案库.md", "提示词.md"} <= files,
               f"根目录缺产物，现有：{sorted(files)}")
    ok &= fail(not any(n.lower().startswith("contact") and n.endswith((".png", ".jpg"))
                       for n in files), "根目录里残留联络表图片")

    # --- 硬约束：不代跑、不验收、不问要不要代跑、不引用 ego-browser ---
    joined = prompt + copylib
    for ph in ("代跑出图", "要不要我代跑", "ego-browser", "逐张验收"):
        ok &= fail((ph not in joined), f"交付里含禁止表述：{ph}")

    # --- 无桌面/下载越界路径 ---
    ok &= fail(("桌面" not in prompt and "下载" not in prompt), "出现越界路径词：桌面/下载")

    if ok:
        print("EVAL PASS")
        return 0
    print(f"EVAL FAIL ({len(FAILED)} 条)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
