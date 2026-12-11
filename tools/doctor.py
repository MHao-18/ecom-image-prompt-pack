# -*- coding: utf-8 -*-
"""统一体检：交付前一条命令跑完全部自动检查，给一个总 verdict。

用法（PowerShell）：
    python <技能目录>/tools/doctor.py <素材文件夹> <提示词.md> <文案库.md> <扫描表.md>
    例：python tools/doctor.py . 提示词.md 文案库.md 扫描表.md

串起四件事：
    1. 文件名预处理提醒 —— 素材里含【】的文件名先重命名短名（否则 check_refs 会解析失败）
    2. check_copy.py     —— 抄袭 / 编文案 / 黑名单 → total bad: 0
    3. check_refs.py     —— 路径死链 → total missing: 0
    4. eval/check.py      —— v2.1.0 结构/自包含/范围裁剪/硬约束（按 S1 断言集）

注意：7 条落地教训（LOGO 800×800、参考图比例、竞品多余元素正面删除、缺参数留空…）
脚本抓不到，必须人工过——见 references/delivery-checklist.md 第 4 条。
本脚本 exit 0 = 全部自动检查通过；exit 1 = 有检查失败。
"""
import os
import re
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = HERE


def run(args):
    """跑一个子检查，打印输出，返回 exit code。"""
    print("\n" + "=" * 72)
    print("$ " + " ".join(args))
    try:
        # 强制子进程 utf-8 输出：check_refs.py / make_contact_sheet.py 未设
        # stdout 编码，Windows GBK 终端下中文路径会在 PIPE 里变乱码。
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run([sys.executable] + args, cwd=TOOLS, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = proc.stdout.decode("utf-8", errors="replace")
    except Exception as exc:
        print("RUN ERROR: %s" % exc)
        return 1
    print(out.rstrip())
    return proc.returncode


def has_bracket_filenames(root):
    """素材文件夹里有没有含【】的文件名（递归）。"""
    hits = []
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            if "【" in f or "】" in f:
                hits.append(os.path.relpath(os.path.join(dirpath, f), root))
    return hits


def detect_scene(prompt_text):
    """按抬头自动识别 eval 场景，避免 doctor 在 S2/S3 夹具上硬套 S1 断言。

    规则：抬头含「路线 2」→ S3；范围只写主图 → S2；其余（含全套）→ S1。
    """
    head = prompt_text.split("## ", 1)[0]
    if "路线 2" in head:
        return "S3"
    if re.search(r"本次范围：\s*主图\s*[；;]", head):
        return "S2"
    return "S1"


def main():
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    root = os.path.abspath(sys.argv[1])
    prompt, copylib, scan = sys.argv[2:5]
    # 相对路径按素材文件夹解析（用户从素材夹 cwd 跑时传的就是文件名）
    def rp(p):
        return p if os.path.isabs(p) else os.path.join(root, p)
    p_path, c_path, s_path = rp(prompt), rp(copylib), rp(scan)

    verdict = {}

    # 1. 文件名预处理提醒
    bracket = has_bracket_filenames(root)
    print("=" * 72)
    if bracket:
        print("[PREP] ⚠️ 发现 %d 个含【】的文件名，check_refs 可能解析失败："
              % len(bracket))
        for h in bracket[:10]:
            print("       - %s" % h)
        print("       先重命名为短名（图片内容不动），再把新名写进三份产物。")
        verdict["文件名预处理"] = "WARN"
    else:
        print("[PREP] OK 无【】文件名")
        verdict["文件名预处理"] = "OK"

    # 2. check_copy
    verdict["check_copy"] = "OK" if run([
        os.path.join(TOOLS, "check_copy.py"), c_path, p_path]) == 0 else "FAIL"

    # 3. check_refs
    verdict["check_refs"] = "OK" if run([
        os.path.join(TOOLS, "check_refs.py"), "--root", root, p_path, c_path]) == 0 else "FAIL"

    # 4. eval（结构断言，场景按抬头自动识别）
    scene = "S1"
    try:
        scene = detect_scene(Path(p_path).read_text(encoding="utf-8-sig"))
    except Exception:
        pass
    print("[EVAL ] scene=%s" % scene)
    verdict["eval结构"] = "OK" if run([
        os.path.join(TOOLS, "eval", "check.py"), p_path, c_path, scene]) == 0 else "FAIL"

    print("\n" + "=" * 72)
    print("DOCTOR VERDICT")
    for k, v in verdict.items():
        print("  %-14s %s" % (k, v))
    hard_fail = any(v == "FAIL" for k, v in verdict.items() if k != "文件名预处理")
    if hard_fail:
        print("RESULT: FAIL — 先把上面的 FAIL 消掉再交付。")
        return 1
    print("RESULT: PASS — 自动检查全过。另过一遍 references/delivery-checklist.md 的 7 条人工教训。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
