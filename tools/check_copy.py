# -*- coding: utf-8 -*-
"""校验提示词文档里「要上图的中文文案」是否都有合规出处。

要抓三类错：
  1. 白名单外   —— 文案没有追源到 文案库.md 的「可写文案」白名单（编造或抄了竞品）
  2. 黑名单内   —— 文案命中 文案库.md 的「禁用文案」黑名单（抗菌/百分比/竞品品牌…）
  3. 竞品原文   —— 文案逐字等于 竞品原文案对照 里的原话（竞品一个字都不能抄）

章节按标题文字定位（「可写文案」「禁用文案」「竞品原文案对照」），不认节号，
文案库章节顺序怎么调都不影响；找不到必需章节直接报错退出，绝不静默空转。

用法：
    python tools/check_copy.py <文案库.md> <提示词.md> [更多提示词.md...]

判定「在白名单」的方式：把整条文案按白名单词条做贪心切分，
能完整切完就算有出处。所以「三层三效 一擦即净」= W5 + W6，合法；
「厨房顽固油污」切不开，非法。

负向词引用（"不要出现\"抗菌\""）不参与白名单判定，但要单独报出来给你看。
"""
import io
import re
import sys
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass


def load_lib(path):
    txt = io.open(path, encoding="utf-8-sig").read()
    lines = txt.split("\n")

    def level(ln):
        return len(ln) - len(ln.lstrip("#"))

    def find_head(title):
        """按标题文字找章节起始行：任何标题行里含 title 就算命中。
        不认节号——「## 七、竞品原文案对照」「## 八、竞品原文案对照」「### 竞品原文案对照」都命中。
        """
        for i, ln in enumerate(lines):
            if ln.startswith("#") and title in ln:
                return i
        return None

    def section(title):
        """从标题行起，到下一个同级或更高级标题为止（### 子节留在节内）。找不到返回 None。"""
        start = find_head(title)
        if start is None:
            return None
        out = []
        for ln in lines[start + 1:]:
            if ln.startswith("#") and level(ln) <= level(lines[start]):
                break
            out.append(ln)
        return out

    def rows(block, col=1):
        res = []
        if block is None:
            return res
        for ln in block:
            if not ln.startswith("|"):
                continue
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if len(cells) <= col:
                continue
            tag = cells[0]
            if not re.fullmatch(r"(W|S|B|C)\d+", tag):
                continue
            res.append((tag, cells[col]))
        return res

    def split_terms(cell):
        """只按 " / "（斜杠两侧带空格）拆。
        不能按单个 "/" 拆——"4片/包" 是一个词，"满足不同清洁刷锅、洗碗无压力" 是一条词。
        """
        cell = cell.replace("**", "")
        out = []
        for t in re.split(r"\s+/\s+", cell):
            t = t.strip()
            if t:
                out.append(t)
        return out

    white_block = section("可写文案")
    black_block = section("禁用文案")
    comp_block = section("竞品原文案对照")

    missing = [t for t, b in (("可写文案", white_block),
                              ("禁用文案", black_block),
                              ("竞品原文案对照", comp_block)) if b is None]
    if missing:
        sys.exit("!! 文案库里找不到章节（按标题文字找，不认节号）：%s\n"
                 "   章节被改名或删了，校验没法做——补回标题再跑。" % "、".join(missing))
    if not rows(comp_block, 1):
        print("[WARN] 「竞品原文案对照」节存在但没有任何 C 编号词条——竞品抄袭检测没装上弹药，"
              "请把竞品图里的原话逐条填进该表（C1、C2…）。")

    white = []
    for tag, cell in rows(white_block):
        white += [(tag, t) for t in split_terms(cell)]

    black = []
    for tag, cell in rows(black_block):
        black += [(tag, t) for t in split_terms(cell)]

    comp = []
    for tag, cell in rows(comp_block, 1):
        comp += [(tag, t) for t in split_terms(cell)]

    return white, black, comp


SEP = " \t　、，,。.·｜|/\\-—～~＋+（）()【】[]“”\"'’"


def _norm(s):
    """去掉所有空白字符——"4 片装" 和 "4片装" 视为同一个词。"""
    return re.sub(r"\s+", "", s)


def _fragments(terms):
    """白名单词条的所有连续片段（长度>=2）。
    允许"吸水快干"这种半截词——它是白名单条目"吸水快干特性"的一部分，
    判定的是「这句话的每个字都出现在我方白名单里」，不是「这句话等于某一条」。
    """
    frags = set()
    for t in terms:
        t = _norm(t)
        if len(t) < 2:
            continue
        for i in range(len(t)):
            for j in range(i + 2, len(t) + 1):
                frags.add(t[i:j])
    return frags


def segmentable(text, terms):
    """贪心切分：能不能把 text 切成若干「白名单词条的连续片段」。"""
    t = _norm(text)
    frags = _fragments(terms)
    n = len(t)

    def go(i):
        while i < n and t[i] in SEP:
            i += 1
        if i == n:
            return True
        best = ""
        for j in range(n, i + 1, -1):
            piece = t[i:j]
            if piece in frags:
                best = piece
                break
        if not best:
            return False
        return go(i + len(best))

    return go(0)


IGNORE = {"让模型发挥"}  # 护栏说明文字，不是上图文案


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    lib_path, docs = sys.argv[1], sys.argv[2:]
    white, black, comp = load_lib(lib_path)
    wterms = [t for _, t in white]
    bterms = [t for _, t in black]
    cterms = [t for _, t in comp]

    bad_total = 0
    for path in docs:
        doc = io.open(path, encoding="utf-8-sig").read()
        lines = doc.split("\n")
        inblk = False
        quotes = []
        for i, ln in enumerate(lines):
            if ln.strip().startswith("```"):
                inblk = not inblk
                continue
            if not inblk:
                continue
            for q in re.findall(r"[\u201c\"]([^\u201d\"]{2,})[\u201d\"]", ln):
                if re.search(r"[\u4e00-\u9fff]", q):
                    quotes.append((i + 1, q))

        uniq = sorted(set(q for _, q in quotes))
        bad, neg = [], []
        for q in uniq:
            if q in IGNORE:
                continue
            # 竞品原文优先判定：竞品一个字都不能抄，哪怕它恰好能被我方白名单的
            # 碎片拼出来（"深层清洁"若 W 里有"深层"+"清洁"两段也会拼过 segmentable）。
            # 旧版先查白名单再查竞品，会把这种拼得出来的竞品原话漏掉。
            if q in cterms or any(c in q for c in cterms if len(c) >= 4):
                bad.append((q, "竞品原文"))
                continue
            hit_b = [t for t in bterms if t and t in q]
            if hit_b:
                neg.append((q, hit_b))
                continue
            if segmentable(q, wterms):
                continue  # 有我方出处，合法
            bad.append((q, "白名单外"))

        print("=== %s ===" % path.split("\\")[-1])
        print("  引用中文文案 %d 条（去重）" % len(uniq))
        if bad:
            for q, why in bad:
                print("  !! [%s] %s" % (why, q))
        else:
            print("  OK 全部有出处")
        print("  负向词引用 %d 条（允许，故意点名禁词）" % len(neg))
        for q, hit in neg:
            print("     · %s  →  命中黑名单 %s" % (q, "/".join(hit)))
        print()
        bad_total += len(bad)

    print("total bad:", bad_total)
    return 1 if bad_total else 0


if __name__ == "__main__":
    sys.exit(main())

