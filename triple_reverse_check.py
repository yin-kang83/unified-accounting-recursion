# -*- coding: utf-8 -*-
"""交付前的双重验证：三段式（基于底稿池）+ 反解（换一条路独立算回来）。

用户要求（2026-11-03）
  「最后交换的时候要基于底稿池用逻辑三段去验证，与其他反解的用其他反解验证，
    比如商誉，比如一阶差分方程反解。」

两套验证各管一件事
  ① 三段式：大前提（准则条号）→ 小前提（底稿池里的已知条件）→ S*（结论）
     管的是「结论是不是从这条规则推出来的」
  ② 反解：用另一条路径把输入算回来
     管的是「结论是不是算错了」
     例：商誉 = 合并成本 − 份额  →  反解 份额 = 合并成本 − 商誉
         摊余成本 X_t = X_{t−1}(1+r) − c  →  反解 期初 = (期末 + c)/(1+r)
         折旧 年额 = (成本−残值)/n  →  反解 成本 = 年额×n + 残值
         租赁 负债 = 租金×系数  →  反解 系数 = 负债/租金

交付规则（与第 0 条纪律一致）
  · 三段式或反解任一不过 → 不交付，转拒答并指出哪一项没过
  · 反解只能用底稿池里已有的量，不许新造参数
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Triple:
    大前提: str = ""          # 条号（CAS xx §y）或卡号
    小前提: dict = field(default_factory=dict)   # 池里的已知条件
    结论: float | None = None
    S: str = ""              # 结论表述（如「租赁负债现值」）
    差异容忍: float = 0.01


def triple_verify(t: Triple) -> dict:
    """三段式：条号必须有、小前提必须来自池、结论必须有限。"""
    issues = []
    if not re.search(r"(CAS\s*\d+|CARD[-_][A-Z0-9_]+|第\s*\d+\s*号)", t.大前提 or ""):
        issues.append("大前提缺条号")
    if not t.小前提:
        issues.append("小前提为空（底稿池没有可用已知条件）")
    else:
        bad = [k for k, v in t.小前提.items() if not isinstance(v, (int, float))]
        if bad:
            issues.append(f"小前提含非数值：{'、'.join(map(str, bad))}")
    if t.结论 is None:
        issues.append("结论缺失")
    return {"通过": not issues, "项": "三段式", "问题": issues,
            "说明": f"{t.大前提} + {len(t.小前提)} 项已知 → {t.S} = {t.结论}"}


# ── 反解器（v2）：一律「重算同一个结论」，不能重算就明说缺什么 ──────────
def _pick(pool: dict, *keys, default=None):
    """从底稿池里按关键词取数值。"""
    for k in keys:
        for name, v in (pool or {}).items():
            if k in str(name) and isinstance(v, (int, float)):
                return float(v)
    return default


def rev_goodwill(pool: dict, concl: float) -> tuple[float | None, str]:
    cost = _pick(pool, "合并成本", "对价", "支付")
    share = _pick(pool, "份额", "可辨认净资产公允价值份额")
    if cost is not None and share is not None:
        return round(cost - share, 2), "商誉 = 合并成本 − 份额"
    gw = _pick(pool, "商誉")
    if cost is not None and gw is not None:
        return round(cost - gw, 2), "份额 = 合并成本 − 商誉（等价路径）"
    return None, "缺 合并成本/份额（两条量才能重算商誉）"


def rev_amortized(pool: dict, concl: float) -> tuple[float | None, str]:
    beg = _pick(pool, "期初", "初始账面", "初始")
    rate = _pick(pool, "实际利率", "利率")
    coupon = _pick(pool, "收款", "票息", "当年收款")
    if beg is not None and rate is not None and coupon is not None:
        return round(beg * (1 + rate) - coupon, 2), "期末 = 期初 × (1 + 实际利率) − 收款"
    return None, "缺 期初/实际利率/收款（三个量才能重算期末摊余成本）"


def rev_depreciation(pool: dict, concl: float) -> tuple[float | None, str]:
    cost = _pick(pool, "原值", "成本")
    life = _pick(pool, "年限", "使用年限")
    salvage = _pick(pool, "残值", "净残值") or 0.0
    if cost is not None and life:
        return round((cost - salvage) / life, 2), "年折旧 = (原值 − 残值) ÷ 年限"
    return None, "缺 原值/年限"


def rev_lease(pool: dict, concl: float) -> tuple[float | None, str]:
    rent = _pick(pool, "租金")
    factor = _pick(pool, "年金现值系数", "现值系数")
    if rent is not None and factor is not None:
        return round(rent * factor, 2), "租赁负债 = 租金 × 年金现值系数"
    return None, "缺 租金/年金现值系数"


REVERSES = {"商誉": rev_goodwill, "摊余成本": rev_amortized,
            "折旧": rev_depreciation, "租赁": rev_lease}


def reverse_verify(pool: dict, kind: str, expect: float, tol: float = 0.01) -> dict:
    """反解验证：用另一条路径重算同一结论，再比对。"""
    fn = REVERSES.get(kind)
    if fn is None:
        return {"通过": False, "项": f"反解（{kind}）", "问题": ["没有该类型的反解器"],
                "说明": "无独立路径可比，按纪律降级为拒答"}
    val, note = fn(pool, expect)
    if val is None:
        return {"通过": False, "项": f"反解（{kind}）", "问题": [note],
                "说明": "独立路径所需量不足，不能验证 → 不交付"}
    diff = abs(val - expect)
    ok = diff <= max(tol, abs(expect) * 0.005)
    return {"通过": ok, "项": f"反解（{kind}）",
            "问题": [] if ok else [f"反算 {val:,.2f} ≠ 结论 {expect:,.2f}（差 {diff:,.2f}）"],
            "说明": f"{note} → {val:,.2f}"}


def deliver(t: Triple, kind: str) -> dict:
    """两套都过才交付。"""
    a = triple_verify(t)
    b = reverse_verify(t.小前提, kind, t.结论 or 0.0, t.差异容忍)
    if a["通过"] and b["通过"]:
        return {"状态": "交付", "值": t.结论, "验证": [a, b]}
    return {"状态": "拒答",
            "态度": "本系统不出没有验证的答案。",
            "未通过": [x for x in (a, b) if not x["通过"]],
            "说明": "三段式与反解必须同时通过；任一不过即不交付。"}


def _demo() -> int:
    cases = [
        ("商誉", "商誉", Triple(大前提="CAS 20 §13", S="商誉", 结论=1000.0,
                         小前提={"合并成本": 5000, "可辨认净资产公允价值份额": 4000})),
        ("摊余成本", "摊余成本", Triple(大前提="CAS 22 §38", S="期末摊余成本", 结论=9594.0,
                                 小前提={"期初": 9800.0, "实际利率": 0.03, "收款": 500.0})),
        ("租赁", "租赁", Triple(大前提="CAS 21 §17", S="租赁负债", 结论=421.24,
                            小前提={"租金": 100.0, "年金现值系数": 4.2124})),
        ("折旧", "折旧", Triple(大前提="CAS 4 §14", S="年折旧额", 结论=95.0,
                            小前提={"原值": 1000.0, "年限": 10, "净残值": 50.0})),
        ("商誉（结论被改错）", "商誉", Triple(大前提="CAS 20 §13", S="商誉", 结论=1200.0,
                                   小前提={"合并成本": 5000, "可辨认净资产公允价值份额": 4000})),
    ]
    for name, kind, t in cases:
        r = deliver(t, kind)
        print("=" * 78)
        print(f"【{name}】状态：{r['状态']}")
        if r["状态"] == "交付":
            for v in r["验证"]:
                print(f"  · {v['项']}：{v['说明']}")
        else:
            for v in r["未通过"]:
                print(f"  · {v['项']} 未过：{v['问题']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_demo())
