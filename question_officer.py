#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
出题官 · QuestionOfficer V1.0
自包含的中小学练习出题与批改工具：口算训练、按年级出题、组卷、答案核验。
零第三方依赖，Python >= 3.7。

用法：
  python3 question_officer.py oral --grade 2 --count 20        # 二年级口算 20 题
  python3 question_officer.py exam --grade 5 --count 15        # 五年级综合卷 15 题
  python3 question_officer.py check --answers 1:42,2:108       # 批改作答
  python3 question_officer.py topics --grade 3                 # 查看年级知识点
"""

import argparse
import json
import random
import sys
from fractions import Fraction

__version__ = "1.0"

# ---------------------------------------------------------------------------
# 年级知识点图谱
# ---------------------------------------------------------------------------
TOPICS = {
    1: ["20以内加减法", "凑十法", "认识钟表", "简单比较"],
    2: ["100以内加减法", "乘法口诀", "除法初步", "长度单位"],
    3: ["万以内加减法", "多位数乘一位数", "分数初步", "周长与面积"],
    4: ["三位数乘两位数", "除数是两位数的除法", "小数与单位换算", "运算律"],
    5: ["小数乘除法", "简易方程", "多边形面积", "分数加减"],
    6: ["分数乘除法", "百分数", "比与比例", "圆的周长面积"],
}

ORAL_RANGE = {1: 20, 2: 100, 3: 1000, 4: 10000, 5: 100000, 6: 1000000}


# ---------------------------------------------------------------------------
# 口算题生成
# ---------------------------------------------------------------------------
def _gen_oral_one(grade, rng):
    """生成一道口算题，返回 (题面, 答案)。"""
    top = ORAL_RANGE[grade]
    if grade == 1:
        a, b = rng.randint(1, top - 1), rng.randint(1, top - 1)
        if rng.random() < 0.5:
            return f"{a} + {b} = ", a + b
        a, b = max(a, b), min(a, b)
        return f"{a} - {b} = ", a - b
    if grade == 2:
        kind = rng.choice(["add", "sub", "mul", "div"])
        if kind == "mul":
            a, b = rng.randint(2, 9), rng.randint(2, 9)
            return f"{a} × {b} = ", a * b
        if kind == "div":
            b = rng.randint(2, 9)
            q = rng.randint(2, 9)
            return f"{b * q} ÷ {b} = ", q
        a, b = rng.randint(10, top - 1), rng.randint(10, top - 1)
        if kind == "add":
            return f"{a} + {b} = ", a + b
        a, b = max(a, b), min(a, b)
        return f"{a} - {b} = ", a - b
    # 3-6 年级：混合运算
    kind = rng.choice(["add", "sub", "mul", "div", "mix"])
    if kind in ("add", "sub"):
        a = rng.randint(top // 100, top - 1)
        b = rng.randint(top // 100, top - 1)
        if kind == "add":
            return f"{a} + {b} = ", a + b
        a, b = max(a, b), min(a, b)
        return f"{a} - {b} = ", a - b
    if kind == "mul":
        if grade <= 3:
            a, b = rng.randint(11, 99), rng.randint(2, 9)
        else:
            a, b = rng.randint(101, 999), rng.randint(11, 99)
        return f"{a} × {b} = ", a * b
    if kind == "div":
        if grade <= 3:
            b, q = rng.randint(2, 9), rng.randint(11, 99)
        else:
            b, q = rng.randint(11, 99), rng.randint(11, 99)
        return f"{b * q} ÷ {b} = ", q
    # mix: a × b + c
    a, b = rng.randint(2, 9), rng.randint(2, 9)
    c = rng.randint(1, 50)
    return f"{a} × {b} + {c} = ", a * b + c


def gen_oral(grade, count, seed=None):
    rng = random.Random(seed)
    seen, out = set(), []
    while len(out) < count:
        text, ans = _gen_oral_one(grade, rng)
        if text in seen:
            continue
        seen.add(text)
        out.append({"no": len(out) + 1, "question": text, "answer": str(ans)})
    return out


# ---------------------------------------------------------------------------
# 应用题 / 综合卷
# ---------------------------------------------------------------------------
WORD_TEMPLATES = {
    "speed": ("小明每分钟走 {a} 米，走了 {b} 分钟，一共走了多少米？",
              lambda a, b: a * b),
    "buy": ("一支笔 {a} 元，买 {b} 支要多少元？",
            lambda a, b: a * b),
    "share": ("{a} 个苹果平均分给 {b} 个小朋友，每人分得几个？",
              lambda a, b: a // b),
    "remain": ("图书馆有 {a} 本书，借出 {b} 本，还剩多少本？",
               lambda a, b: a - b),
    "times": ("果园里有梨树 {a} 棵，苹果树的棵数是梨树的 {b} 倍，苹果树有多少棵？",
              lambda a, b: a * b),
}


def _gen_word_one(grade, rng):
    name = rng.choice(list(WORD_TEMPLATES))
    tmpl, fn = WORD_TEMPLATES[name]
    if name in ("speed",):
        a, b = rng.randint(40, 120), rng.randint(5, 30)
    elif name == "buy":
        a, b = rng.randint(2, 25), rng.randint(3, 12)
    elif name == "share":
        b = rng.randint(3, 8)
        a = b * rng.randint(4, 15)
    elif name == "remain":
        a, b = rng.randint(100, 999), rng.randint(10, 99)
        a, b = max(a, b + 1), min(b, a - 1)
    else:
        a, b = rng.randint(20, 200), rng.randint(2, 9)
    return tmpl.format(a=a, b=b), fn(a, b)


def _gen_equation_one(grade, rng):
    """简易方程：x ± a = b 或 a·x = b。"""
    if rng.random() < 0.5:
        a = rng.randint(5, 99)
        x = rng.randint(1, 99)
        if rng.random() < 0.5:
            return f"x + {a} = {x + a}", x
        return f"x - {a} = {x - a}", x
    a = rng.randint(2, 12)
    x = rng.randint(2, 40)
    return f"{a} × x = {a * x}", x


def _gen_fraction_one(grade, rng):
    """同分母分数加减。"""
    d = rng.choice([4, 5, 6, 8, 10, 12])
    a, b = rng.randint(1, d - 1), rng.randint(1, d - 1)
    if rng.random() < 0.5:
        val = Fraction(a, d) + Fraction(b, d)
        return f"{a}/{d} + {b}/{d} = ", str(val)
    a, b = max(a, b), min(a, b)
    val = Fraction(a, d) - Fraction(b, d)
    return f"{a}/{d} - {b}/{d} = ", str(val)


def gen_exam(grade, count, seed=None):
    """综合卷：口算打底，按年级混入应用题、方程、分数。"""
    rng = random.Random(seed)
    out = []
    for i in range(count):
        r = rng.random()
        if r < 0.5:
            text, ans = _gen_oral_one(grade, rng)
            kind = "口算"
        elif r < 0.7 and grade >= 3:
            text, ans = _gen_word_one(grade, rng)
            kind = "应用题"
        elif r < 0.85 and grade >= 5:
            text, ans = _gen_equation_one(grade, rng)
            kind = "解方程"
        elif grade >= 5:
            text, ans = _gen_fraction_one(grade, rng)
            kind = "分数运算"
        else:
            text, ans = _gen_oral_one(grade, rng)
            kind = "口算"
        out.append({"no": i + 1, "type": kind, "question": text, "answer": str(ans)})
    return out


# ---------------------------------------------------------------------------
# 批改
# ---------------------------------------------------------------------------
def parse_answers(raw):
    """解析 '1:42,2:108' 或 JSON。返回 {题号: 作答字符串}。"""
    raw = raw.strip()
    if raw.startswith("{"):
        data = json.loads(raw)
        return {int(k): str(v).strip() for k, v in data.items()}
    out = {}
    for part in raw.split(","):
        part = part.strip()
        if not part or ":" not in part:
            continue
        no, val = part.split(":", 1)
        out[int(no.strip())] = val.strip()
    return out


def grade_sheet(sheet, answers):
    """对照题单批改。返回逐题结果与得分。"""
    results, correct = [], 0
    for q in sheet:
        no = q["no"]
        given = answers.get(no)
        if given is None or given == "":
            verdict, note = "未答", ""
        elif _same_value(given, q["answer"]):
            verdict, note = "正确", ""
            correct += 1
        else:
            verdict, note = "错误", f"参考答案 {q['answer']}"
        results.append({"no": no, "verdict": verdict, "given": given, "note": note})
    total = len(sheet)
    return {"results": results, "correct": correct, "total": total,
            "score": round(correct / total * 100) if total else 0}


def _same_value(given, expected):
    g = given.strip().replace(" ", "").replace("×", "*").replace("÷", "/")
    e = expected.strip().replace(" ", "")
    if g == e:
        return True
    try:
        return abs(float(g) - float(e)) < 1e-9
    except ValueError:
        pass
    try:
        return Fraction(g) == Fraction(e)
    except (ValueError, ZeroDivisionError):
        return False


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None):
    parser = argparse.ArgumentParser(prog="question_officer", description="出题官：出题与批改（免费体验版）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("oral", help="口算训练")
    p1.add_argument("--grade", type=int, required=True, choices=range(1, 7))
    p1.add_argument("--count", type=int, default=10)
    p1.add_argument("--seed", type=int, default=None)

    p2 = sub.add_parser("exam", help="综合卷")
    p2.add_argument("--grade", type=int, required=True, choices=range(1, 7))
    p2.add_argument("--count", type=int, default=5)
    p2.add_argument("--seed", type=int, default=None)

    p3 = sub.add_parser("check", help="批改：--sheet 为题单 JSON 文件或字符串，--answers 为作答")
    p3.add_argument("--sheet", required=True)
    p3.add_argument("--answers", required=True)

    p4 = sub.add_parser("topics", help="查看年级知识点")
    p4.add_argument("--grade", type=int, required=True, choices=range(1, 7))

    args = parser.parse_args(argv)

    # 免费体验版限制：口算每次最多 10 题、综合卷每次最多 5 题
    TRIAL_CAP = {"oral": 10, "exam": 5}
    if args.cmd in TRIAL_CAP and args.count > TRIAL_CAP[args.cmd]:
        sys.stderr.write(
            f"[体验版] 单次最多 {TRIAL_CAP[args.cmd]} 题，已按上限出题。"
            "完整版不限量，见支付宝 Skill Pay「元枢技能铺 · 出题官」。\n")
        args.count = TRIAL_CAP[args.cmd]

    if args.cmd == "oral":
        sheet = gen_oral(args.grade, args.count, args.seed)
    elif args.cmd == "exam":
        sheet = gen_exam(args.grade, args.count, args.seed)
    elif args.cmd == "topics":
        print(json.dumps(TOPICS[args.grade], ensure_ascii=False))
        return 0
    else:
        data = args.sheet
        if data.strip().startswith("@"):
            with open(data.strip()[1:], encoding="utf-8") as f:
                sheet = json.load(f)
        else:
            sheet = json.loads(data)
        print(json.dumps(grade_sheet(sheet, parse_answers(args.answers)),
                         ensure_ascii=False, indent=2))
        return 0

    # 出题输出：题面 + 独立答案（供教师/家长页使用）
    print(json.dumps({"edition": "trial", "grade": args.grade, "count": len(sheet), "sheet": sheet},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
