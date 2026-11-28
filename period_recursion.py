# -*- coding: utf-8 -*-
"""分期递推：会计分期的直接后果——一切「余额」都是逐期滚出来的。

用户指出（2026-11-03）
  「会计有分期的，这个是天然的，四大假设之一。」

确实：会计分期（四大基本假设之一）意味着**每一个余额都是「期初 + 本期增加 − 本期减少」滚出来的**，
它不是一次性公式。因此本模块把三类递推统一：

  ① 常系数递推   X_t = a·X_(t−1) + b            （折旧、摊销、摊余成本、双倍余额）
  ② 变常数递推   X_t = a·X_(t−1) + b_t          （每期折旧额不同、每期收付款不同）
  ③ 余额滚存     X_t = X_(t−1) + 计提_t − 转销_t（坏账准备、存货跌价准备、预计负债、递延收益）

反解同样统一：
  · 常系数：闭式反解 x0 / b / a
  · 滚存：反解某期计提 = 期末 − 期初 + 转销
"""
from __future__ import annotations

import pathlib
import sys



# ── ① 常系数递推 ────────────────────────────────────────────────
def run(a: float, b: float, x0: float, n: int) -> dict:
    seq = [float(x0)]
    for _ in range(int(n)):
        seq.append(a * seq[-1] + b)
    return {"序列": [round(x, 6) for x in seq], "末值": round(seq[-1], 2),
            "a": a, "b": b, "x0": float(x0), "n": int(n)}


# ── ② 变常数递推（b 逐期不同）────────────────────────────────────
def run_seq(a: float, bs: list[float], x0: float) -> dict:
    seq = [float(x0)]
    for bt in bs:
        seq.append(a * seq[-1] + float(bt))
    return {"序列": [round(x, 6) for x in seq], "末值": round(seq[-1], 2),
            "a": a, "bs": [float(x) for x in bs], "x0": float(x0), "n": len(bs)}


# ── ③ 余额滚存（会计分期最朴素的形式）─────────────────────────────
def rollforward(x0: float, adds: list[float], uses: list[float] | None = None) -> dict:
    """X_t = X_(t−1) + 计提_t − 转销_t；返回逐期余额与末值。"""
    uses = uses or []
    seq, bal = [float(x0)], float(x0)
    for i, add in enumerate(adds):
        use = float(uses[i]) if i < len(uses) else 0.0
        bal = bal + float(add) - use
        seq.append(round(bal, 2))
    return {"序列": seq, "末值": round(bal, 2), "期初": float(x0),
            "计提": [float(x) for x in adds],
            "转销": [float(x) for x in uses or [0.0] * len(adds)]}


def back_out_add(x0: float, x_end: float, use: float = 0.0) -> float:
    """反解本期计提：计提 = 期末 − 期初 + 转销。"""
    return round(x_end - x0 + use, 2)


# ── 验算（两类都要能验）────────────────────────────────────────
def verify_run(a: float, b: float, x0: float, n: int, result: dict) -> dict:
    from verify_contract import aggregate
    checks: list[dict] = []

    def add(name, cond, detail=""):
        checks.append({"项": name, "结论": "通过" if cond else "不通过", "说明": detail})

    seq = result.get("序列") or [x0]
    add("逐期满足递推", all(abs(seq[i + 1] - (a * seq[i] + b)) <= 0.01
                          for i in range(len(seq) - 1)), f"{len(seq)-1} 期")
    closed = (a ** n * x0 + b * (a ** n - 1) / (a - 1)) if abs(a - 1) > 1e-9 else x0 + b * n
    add("末值与闭式解一致", abs(closed - seq[-1]) <= 0.01,
        f"闭式 {closed:,.2f} vs 递推 {seq[-1]:,.2f}")
    return aggregate(checks)


def verify_rollforward(result: dict) -> dict:
    """滚存验算：每期余额 = 上期 + 计提 − 转销；末值等于合计。"""
    from verify_contract import aggregate
    checks: list[dict] = []
    seq = result.get("序列") or []
    adds = result.get("计提") or []
    uses = result.get("转销") or []
    ok = True
    for i, add in enumerate(adds):
        want = seq[i] + add - (uses[i] if i < len(uses) else 0.0)
        if abs(want - seq[i + 1]) > 0.01:
            ok = False
            break
    checks.append({"项": "逐期滚存自洽", "结论": "通过" if ok else "不通过",
                   "说明": f"{len(adds)} 期"})
    total = seq[0] + sum(adds) - sum(uses or [0.0] * len(adds))
    checks.append({"项": "末值 = 期初 + Σ计提 − Σ转销",
                   "结论": "通过" if abs(total - seq[-1]) <= 0.01 else "不通过",
                   "说明": f"{total:,.2f} vs {seq[-1]:,.2f}"})
    return aggregate(checks)


if __name__ == "__main__":
    # ① 折旧：1000/10 残值 50 → a=1, b=−95
    r1 = run(1.0, -95.0, 1000.0, 10)
    print("折旧 10 年末余额:", r1["末值"], "｜验算:", verify_run(1.0, -95.0, 1000.0, 10, r1)["结论"])

    # ② 双倍余额 1000/5
    r2 = run(0.6, 0.0, 1000.0, 5)
    print("双倍余额序列:", r2["序列"])

    # ③ 坏账滚存：期初 20，本期计提 50，核销 10
    r3 = rollforward(20, [50], [10])
    print("坏账：期初 20 + 计提 50 − 核销 10 =", r3["末值"], "｜验算:", verify_rollforward(r3)["结论"])

    # ④ 预计负债滚存：期初 100，发生维修 50（转销），计提 90
    r4 = rollforward(100, [90], [50])
    print("预计负债：100 − 50 + 90 =", r4["末值"],
          "｜反解计提 =", back_out_add(100, r4["末值"], 50),
          "｜验算:", verify_rollforward(r4)["结论"])
