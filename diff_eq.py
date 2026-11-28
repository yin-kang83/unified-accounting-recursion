# -*- coding: utf-8 -*-
"""一阶差分方程原子：把折旧、摊销、摊余成本、双倍余额统一成一个递推。

用户指出（2026-11-03）
  「折旧不是就是差分方程场景吗？」

确实如此。以下全是 X_t = a·X_{t−1} + b 的特例：

| 业务 | a | b | x0 |
|---|---|---|---|
| 年限平均法折旧 | 1 | −(成本−残值)/n | 成本 |
| 双倍余额递减 | 1 − 2/n | 0 | 成本 |
| 年数总和法 | —（递减系数，另表） | — | — |
| 无形资产直线摊销 | 1 | −成本/n | 成本 |
| 摊余成本（实际利率法） | 1 + r | −收款 | 期初账面 |
| 租赁负债摊销 | 1 + r | −租金 | 负债现值 |

因此只需要一个原子 + 一张参数映射表，不需要每个业务各写一遍公式。
反解也随之统一：
  · 由末值 + a,b 反解 x0 = (X_n − b·(a^n − 1)/(a − 1)) / a^n
  · 由 x0 与末值 + b 反解 a（数值法）
  · 由 x0 与末值 + a 反解 b
"""
from __future__ import annotations

import math
import pathlib
import sys



def run(a: float, b: float, x0: float, n: int) -> dict:
    """正向递推：返回序列、末值、以及每期明细。"""
    seq = [float(x0)]
    for _ in range(int(n)):
        seq.append(a * seq[-1] + b)
    return {"序列": [round(x, 6) for x in seq], "末值": round(seq[-1], 2),
            "a": a, "b": b, "x0": float(x0), "n": int(n)}


def verify(a: float, b: float, x0: float, n: int, result: dict) -> dict:
    """验算：末值必须与闭式解一致；序列必须逐期满足递推。"""
    from verify_contract import aggregate
    checks: list[dict] = []

    def add(name, cond, detail=""):
        checks.append({"项": name, "结论": "通过" if cond else "不通过", "说明": detail})

    seq = result.get("序列") or [x0]
    ok_rec = all(abs(seq[i + 1] - (a * seq[i] + b)) <= 0.01 for i in range(len(seq) - 1))
    add("逐期满足 X_t = a·X_(t−1) + b", ok_rec, f"共 {len(seq)-1} 期")

    if abs(a - 1) > 1e-9:
        closed = a ** n * x0 + b * (a ** n - 1) / (a - 1)
    else:
        closed = x0 + b * n
    add("末值与闭式解一致", abs(closed - seq[-1]) <= 0.01,
        f"闭式 {closed:,.2f} vs 递推 {seq[-1]:,.2f}")
    return aggregate(checks)


def back_out_x0(a: float, b: float, n: int, x_end: float) -> float:
    """反解初值：x0 = (X_n − b·(a^n − 1)/(a − 1)) / a^n。"""
    if abs(a - 1) > 1e-9:
        return round((x_end - b * (a ** n - 1) / (a - 1)) / (a ** n), 2)
    return round(x_end - b * n, 2)


def back_out_b(a: float, x0: float, n: int, x_end: float) -> float:
    """反解每期常数项 b（如每期收款、每期折旧）。"""
    if abs(a - 1) > 1e-9:
        return round((x_end - a ** n * x0) * (a - 1) / (a ** n - 1), 2)
    return round((x_end - x0) / n, 2)


def back_out_a(x0: float, b: float, n: int, x_end: float) -> float | None:
    """反解 a（如实际利率、双倍余额比率）：二分法。"""
    if x0 == x_end:
        return None
    lo, hi = 0.0, 3.0
    for _ in range(200):
        mid = (lo + hi) / 2
        val = back_out_x0(mid, b, n, 0)  # 占位，避免误用
        f = (mid ** n * x0 + (b * (mid ** n - 1) / (mid - 1) if abs(mid - 1) > 1e-9 else b * n))
        if f < x_end:
            lo = mid
        else:
            hi = mid
    a = (lo + hi) / 2
    return round(a, 6)


# ── 业务 → 差分方程参数 ─────────────────────────────────────────
def params_of(kind: str, **kw) -> tuple[float, float, float, int] | None:
    """把业务参数翻译成 (a, b, x0, n)。"""
    if kind in ("直线折旧", "直线摊销", "折旧", "摊销"):
        cost, life = kw.get("成本"), kw.get("年限")
        salvage = kw.get("残值", 0.0) or 0.0
        if cost is None or not life:
            return None
        return 1.0, -(float(cost) - float(salvage)) / float(life), float(cost), int(life)
    if kind == "双倍余额":
        cost, life = kw.get("成本"), kw.get("年限")
        if cost is None or not life:
            return None
        return 1 - 2.0 / float(life), 0.0, float(cost), int(life)
    if kind in ("摊余成本", "实际利率法"):
        beg, rate, cash = kw.get("期初"), kw.get("实际利率"), kw.get("收款")
        n = kw.get("期数", 1)
        if None in (beg, rate, cash):
            return None
        return 1 + float(rate), -float(cash), float(beg), int(n)
    if kind == "租赁":
        liab, rate, rent = kw.get("负债"), kw.get("利率"), kw.get("租金")
        n = kw.get("期数", 1)
        if None in (liab, rate, rent):
            return None
        return 1 + float(rate), -float(rent), float(liab), int(n)
    return None


if __name__ == "__main__":
    # ① 直线折旧：1000 万元，10 年，残值 50 → 每年 95
    p = params_of("直线折旧", 成本=1000, 年限=10, 残值=50)
    r = run(*p)
    print("直线折旧：a,b,x0,n =", p, "｜年折旧 =", round((1000 - 50) / 10, 2),
          "｜10 年末余额 =", r["末值"], "｜验算：", verify(*p, r)["结论"])
    print("  反解每期折旧 b =", back_out_b(p[0], p[2], p[3], r["末值"]))

    # ② 双倍余额递减：1000 万元，5 年
    p2 = params_of("双倍余额", 成本=1000, 年限=5)
    r2 = run(*p2)
    print("双倍余额：a =", p2[0], "｜第 1 年折旧 =", round(1000 * 2 / 5, 2),
          "｜序列 =", r2["序列"])

    # ③ 摊余成本：期初 9800、实际利率 3%、收款 500
    p3 = params_of("摊余成本", 期初=9800, 实际利率=0.03, 收款=500, 期数=1)
    r3 = run(*p3)
    print("摊余成本：期末 =", r3["末值"], "｜验算：", verify(*p3, r3)["结论"],
          "｜反解期初 =", back_out_x0(p3[0], p3[1], p3[3], r3["末值"]))
