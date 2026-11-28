# -*- coding: utf-8 -*-
"""验算契约：凡出数的引擎，必须能自我验算。

为什么单列一层
  「核对」和「算对」是两件事。会计里大量结论靠**复算**保证：
  明细合计＝总额、分摊合计＝待分金额、结转不超成本池、比例合计＝1、
  借贷平衡、累计不超原值。这些检查与业务算法无关，可统一挂在结果上。

三个层次
  ① 通用验算（本模块）   只看结果内部的自洽性，不懂业务
  ② 引擎专属验算         各引擎提供 verify(case, result)，可调本模块
  ③ 外部验算             用别的系统复算（scripts/finance_cross_verify.py 已有）

约定
  verify(case, result) -> {"通过": bool, "检查": [{"项":..., "结论":..., "差额":...}]}
  ｜任何一项不过 → 通过=False，且**不给金额结论**（与"拒绝作答"同一纪律）
"""
from __future__ import annotations

from typing import Any

TOL = 0.01       # 金额比较默认容差
BALANCE_TOL = 0.0  # 平衡：严格（借 != 贷 就是错）


def _f(x: Any) -> float | None:
    if x in (None, ""):
        return None
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _d(**kw) -> dict:
    return {"项": kw.get("项", ""), "结论": kw.get("结论", ""),
            "差额": kw.get("差额"), "说明": kw.get("说明", "")}


def check_sum(items: list[dict], field: str, total_field: str,
              total: float | None, label: str = "") -> dict:
    """明细合计 = 总额。"""
    s = sum(_f(i.get(field)) or 0.0 for i in items)
    if total is None:
        return _d(项=f"{label}明细合计≈总额", 结论="无法验算（总额缺失）",
                  说明=f"明细合计 {s:,.2f}")
    diff = round(s - float(total), 2)
    return _d(项=f"{label}明细合计≈总额", 结论="通过" if abs(diff) <= TOL else "不通过",
              差额=diff, 说明=f"明细 {s:,.2f} vs 总额 {float(total):,.2f}")


def check_non_negative(items: list[dict], fields: tuple[str, ...], label: str = "") -> dict:
    bad = []
    for i in items:
        for f in fields:
            v = _f(i.get(f))
            if v is not None and v < -TOL:
                bad.append(f"{i.get('名称') or i.get('资产组') or '?'}.{f}={v:,.2f}")
    return _d(项=f"{label}金额非负", 结论="通过" if not bad else "不通过",
              说明="；".join(bad[:5]) or "全部 ≥ 0")


def check_cap(items: list[dict], small: str, big: str, label: str = "") -> dict:
    """某项不得超过另一项（如 结转 ≤ 成本池、减值 ≤ 账面）。"""
    bad = []
    for i in items:
        a, b = _f(i.get(small)), _f(i.get(big))
        if a is not None and b is not None and a > b + TOL:
            bad.append(f"{i.get('名称') or i.get('资产组') or '?'}: {a:,.2f} > {b:,.2f}")
    return _d(项=f"{label}{small} ≤ {big}", 结论="通过" if not bad else "不通过",
              说明="；".join(bad[:5]) or "全部满足")


def check_ratio_sum(ratios: list[float], label: str = "") -> dict:
    s = sum(ratios)
    diff = round(s - 1.0, 6)
    return _d(项=f"{label}比例合计=1", 结论="通过" if abs(diff) <= 1e-4 else "不通过",
              差额=diff, 说明=f"合计 {s:.6f}")


def check_split_equals(items: list[dict], split_field: str, amount_field: str,
                       label: str = "") -> dict:
    """「分摊到」各方的合计 = 该笔金额。"""
    bad = []
    for i in items:
        m = i.get(split_field) or {}
        s = sum(_f(v) or 0.0 for v in m.values())
        amt = _f(i.get(amount_field))
        if amt is not None and abs(s - amt) > TOL:
            bad.append(f"{i.get('项目') or i.get('名称') or '?'}: 分{ s:,.2f} vs 额 {amt:,.2f}")
    return _d(项=f"{label}分摊到各方合计=金额", 结论="通过" if not bad else "不通过",
              说明="；".join(bad[:5]) or "全部一致")


def check_balanced(entries: list[dict], debit: str = "借", credit: str = "贷") -> dict:
    d = sum(_f(e.get(debit)) or 0.0 for e in entries)
    c = sum(_f(e.get(credit)) or 0.0 for e in entries)
    diff = round(d - c, 2)
    return _d(项="借贷平衡", 结论="通过" if abs(diff) <= TOL else "不通过",
              差额=diff, 说明=f"借 {d:,.2f} vs 贷 {c:,.2f}")


def aggregate(checks: list[dict]) -> dict:
    bad = [c for c in checks if c["结论"] == "不通过"]
    unknown = [c for c in checks if c["结论"].startswith("无法验算")]
    return {"通过": not bad, "检查": checks,
            "结论": ("通过" if not bad else f"不通过（{len(bad)} 项）")
                    + (f"｜另有 {len(unknown)} 项无法验算" if unknown else ""),
            "说明": "验算只判结果自洽，不评价商业实质；不通过时不采用该结果。"}
