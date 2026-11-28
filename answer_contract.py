# -*- coding: utf-8 -*-
"""答案契约 v3：拒答要说清「是哪一层级的证据」导致不可回答。

用户要求（2026-11-03）
  「是什么层级的证据确实造成不可回答的局面。」

证据分四级（由下往上，缺哪级就断在哪级）：
  第1级 参数证据   —— 题干原文里能指到那个数（可引用原句）
  第2级 算式证据   —— 公式 → 代入 → 结果，可复核
  第3级 依据证据   —— CAS 条号 / 卡号，可回溯原文或卡
  第4级 验算证据   —— 借贷平衡 / 合计 / 复算通过

架构层归属（用来决定「谁去补」）：
  参数证据 → 知识层+抽参（题干切片）        → 归因 A 参数
  算式证据 → 执行层（引擎/执行器）           → 归因 B 引擎
  依据证据 → 契约层（卡/场景/条号）          → 归因 C 口径
  验算证据 → 执行层（verify）               → 归因 B 引擎/验算缺失

输出格式
  {
    "状态": "拒答",
    "态度": "...",
    "不可回答的层级": {"缺的最高层级": "第1级 参数证据", "断在": "抽参/闸门"},
    "逐条": [{层级, 架构层, 缺口, 归因, 补法}],
    "下一步": [...]
  }
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# 证据层级表：层级 → (架构层, 归因, 补法)
TIERS = {
    1: ("知识层+抽参", "A 参数", "核对题干原文；若属推断，标注推断依据与出处"),
    2: ("执行层", "B 引擎", "给出「公式 → 代入 → 结果」三行，或指明引擎与入参"),
    3: ("契约层", "C 口径", "给出 CAS 条号（kb/slices）或卡号（kb/cards）"),
    4: ("执行层", "B 引擎", "调用对应引擎 verify；无 verify 则先补专属验算"),
}
TIER_NAME = {1: "第1级 参数证据", 2: "第2级 算式证据",
             3: "第3级 依据证据", 4: "第4级 验算证据"}


@dataclass
class Answer:
    值: float | None = None
    算式: str = ""
    依据: str = ""
    参数: dict = field(default_factory=dict)
    验算: dict | None = None
    备注: str = ""


CARD_PAT = re.compile(r"(CAS\s*\d+|CARD[-_][A-Z0-9_]+|第\s*\d+\s*号|解释第\s*\d+\s*号)")
OP_PAT = re.compile(r"[=×÷+\-*/]|×|÷|−")   # 含 Unicode 减号 U+2212


def _in_stem(value: float, stem: str) -> bool:
    text = re.sub(r"[\s,，]", "", stem or "")
    cands = {f"{value:g}", f"{value:.2f}".rstrip("0").rstrip("."), f"{value:.0f}"}
    if 0 < abs(value) < 1:
        cands |= {f"{value*100:g}%", f"{value*100:g}％"}
    return any(c in text for c in cands)


def diagnose(ans: Answer, stem: str) -> list[dict]:
    """逐条定位到「证据层级」。"""
    rows: list[dict] = []

    def add(tier: int, gap: str) -> None:
        arch, kind, fix = TIERS[tier]
        rows.append({"层级": TIER_NAME[tier], "层级号": tier, "架构层": arch,
                     "缺口": gap, "归因": kind, "补法": fix})

    # 第1级 参数证据
    if not ans.参数:
        add(1, "没有记录用到的参数（无从核对来源）")
    else:
        missing = [k for k, v in ans.参数.items()
                   if isinstance(v, (int, float)) and not _in_stem(float(v), stem)]
        if missing:
            add(1, "参数在题干找不到：" + "、".join(map(str, missing)))

    # 第2级 算式证据
    if not ans.算式 or not OP_PAT.search(ans.算式):
        add(2, "没有可复核的算式（不能只写「综合判断」）")

    # 第3级 依据证据
    if not CARD_PAT.search(ans.依据 or ""):
        add(3, "没有条号或卡号依据（不能只写「按准则」）")

    # 第4级 验算证据
    if ans.验算 is None:
        add(4, "没有验算记录")
    elif isinstance(ans.验算, dict) and ans.验算.get("通过") is False:
        add(4, "验算未通过：" + str(ans.验算.get("结论") or "见明细"))

    # 结果本身
    if ans.值 is None:
        add(2, "没有数值结果（节点可能未接执行器）")
    return rows


def check(ans: Answer, stem: str) -> dict:
    """兼容旧接口：返回合格与否 + 缺口列表。"""
    rows = diagnose(ans, stem)
    return {"合格": not rows, "缺口": [r["缺口"] for r in rows]}


def enforce(ans: Answer, stem: str) -> dict:
    """交付闸：合格交付；不合格则标明态度并指出缺的是哪一级证据。"""
    rows = diagnose(ans, stem)
    if not rows:
        return {"状态": "交付", "值": ans.值, "算式": ans.算式, "依据": ans.依据,
                "参数": ans.参数, "验算": ans.验算}

    lowest = min(r["层级号"] for r in rows)      # 最先断的（最底层）那一级最重要
    top = next(r for r in rows if r["层级号"] == lowest)
    return {
        "状态": "拒答",
        "态度": "本系统不出没有证据链的答案。这不是「不会做」，是「不允许编」。",
        "不可回答的层级": {
            "最先断在": top["层级"],
            "属于架构层": top["架构层"],
            "归因": top["归因"],
            "说明": f"{top['层级']}缺失 → 后面几级无法成立，故整体不可回答",
        },
        "逐条": rows,
        "下一步": [r["补法"] for r in rows],
    }


def _demo() -> int:
    stem = "甲公司租入设备，租赁期5年，每年末支付租金100万元，年金现值系数4.2124。要求计算租赁负债初始计量金额。"

    good = Answer(值=421.24, 算式="100.00 × 4.2124 = 421.24", 依据="CAS 21 §17",
                  参数={"每年固定租金": 100, "年金现值系数": 4.2124},
                  验算={"通过": True, "结论": "复算一致"})
    print("=" * 78, "\n【真答】", enforce(good, stem)["状态"])

    cases = {
        "编答（样样都缺）": Answer(值=500.0, 算式="综合判断得出", 依据="按准则处理",
                           参数={"估计的租金": 120}, 验算=None),
        "只缺参数来源": Answer(值=421.24, 算式="100.00 × 4.2124 = 421.24", 依据="CAS 21 §17",
                       参数={"每年固定租金": 100, "年金现值系数": 4.2124, "额外补贴": 7}, 验算={"通过": True}),
        "只缺验算": Answer(值=421.24, 算式="100.00 × 4.2124 = 421.24", 依据="CAS 21 §17",
                      参数={"每年固定租金": 100, "年金现值系数": 4.2124}, 验算=None),
    }
    for name, ans in cases.items():
        r = enforce(ans, stem)
        print("=" * 78, f"\n【{name}】")
        if r["状态"] == "交付":
            print("交付")
            continue
        loc = r["不可回答的层级"]
        print("状态：", r["状态"])
        print("态度：", r["态度"])
        print(f"最先断在：{loc['最先断在']}（{loc['属于架构层']}／{loc['归因']}）")
        for g in r["逐条"]:
            print(f"  - [{g['层级']}｜{g['架构层']}｜{g['归因']}] {g['缺口']}")
        print("下一步：", "；".join(r["下一步"][:2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(_demo())
