#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_skills.py — cyber-skills 仓库级 skill 审计（借鉴 nuwa-skills/awesome-nuwa 的 audit-skills.rb）

对 skills/ 下每个 skill 检查：
  1. SKILL.md 存在；frontmatter 含 name / version，description 非空且 <1024 字（超出宿主会报错）
  2. SKILL.md 中引用的 references/ scripts/ deploy/ 相对路径文件真实存在（防文档指向幻影文件）
  3. scripts/*.py 全部可编译（语法层冒烟）
  4. README.md 技能索引表覆盖每个 skill 目录

用法：python scripts/audit_skills.py [仓库根]   （默认=脚本所在目录的上一级）
退出码：0 无问题 / 1 有问题。只读报告，不自动修改（规范化升级留待人工确认）。
"""
import os
import py_compile
import re
import sys

FM_KEYS = ("name", "version", "description")
DESC_HARD_LIMIT = 1024
REF_PAT = re.compile(
    r"(?:`|(?:\]\())((?:references|scripts|deploy|examples)/[A-Za-z0-9._\-/]+\.(?:py|md|ps1|sh|yaml|yml))")


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    fm = {}
    for line in m.group(1).splitlines():
        mm = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if mm:
            fm[mm.group(1)] = mm.group(2).strip()
    return fm


def audit_skill(root: str, name: str) -> list:
    problems = []
    d = os.path.join(root, "skills", name)
    skill_md = os.path.join(d, "SKILL.md")
    if not os.path.isfile(skill_md):
        return [f"缺 SKILL.md"]
    with open(skill_md, "r", encoding="utf-8-sig") as f:
        text = f.read()
    fm = parse_frontmatter(text)
    for k in FM_KEYS:
        if not fm.get(k):
            problems.append(f"frontmatter 缺 {k}")
    desc = fm.get("description", "")
    if len(desc) >= DESC_HARD_LIMIT:
        problems.append(f"description {len(desc)} 字 ≥ {DESC_HARD_LIMIT}（宿主会报错）")
    # 引用文件存在性
    for ref in sorted(set(REF_PAT.findall(text))):
        if not os.path.isfile(os.path.join(d, ref)):
            problems.append(f"引用了不存在的文件 {ref}")
    # 脚本编译冒烟
    scripts = os.path.join(d, "scripts")
    if os.path.isdir(scripts):
        for py in sorted(os.listdir(scripts)):
            if not py.endswith(".py"):
                continue
            try:
                py_compile.compile(os.path.join(scripts, py), doraise=True)
            except py_compile.PyCompileError as e:
                problems.append(f"scripts/{py} 语法错误: {str(e).splitlines()[-1]}")
    return problems


def main() -> int:
    root = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    skills_dir = os.path.join(root, "skills")
    if not os.path.isdir(skills_dir):
        print(f"[FAIL] 找不到 {skills_dir}")
        return 1
    skills = sorted(d for d in os.listdir(skills_dir)
                    if os.path.isdir(os.path.join(skills_dir, d)) and not d.startswith("."))

    with open(os.path.join(root, "README.md"), "r", encoding="utf-8-sig") as f:
        readme = f.read()

    total_problems = 0
    for name in skills:
        problems = audit_skill(root, name)
        status = "OK " if not problems else "问题"
        print(f"[{status}] {name}")
        for p in problems:
            print(f"    - {p}")
        if name not in readme:
            print(f"    - README.md 索引表未收录此 skill")
            problems.append("README 未收录")
        total_problems += len(problems)

    print(f"\n== 审计完成：{len(skills)} 个 skill，{total_problems} 个问题 ==")
    if total_problems == 0:
        print("全部通过。")
    return 0 if total_problems == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
