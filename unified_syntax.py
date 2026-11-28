# -*- coding: utf-8 -*-
"""统一句法的可执行实现：《会计计量的统一句法与结构》一书的正/反两向。

"""统一句法结构：会计后续计量的结构化表达。"""
  核心方程   A_t = λ·A_(t−1) + θ_t
  系统类型   g = λ − 1：λ=1 维持型｜λ>1 自驱动型｜λ<1 耗散型
  三条件     λ 固定；θ 不由上期余额决定；递推链不断
  三层       句法内部（三条全满足）｜句法边界（链被外部事件打断：公允价值重估/减值/租赁变更）｜句法外部（公允价值模式、权益法、存货、年数总和法未分段）
  分段式     A_t = λA_(t−1)+θ_t（递推期间）；A_t = FV_t（公允价值期间，递推暂停）；冲击后以 FV 为新起点重启
  反解       CFO_t = (1+r)A_(t−1) − A_t；PMT_t 同理；ŜD_t = A_(t−1) − A_t；λ̂ = A_t/A_(t−1)
  残差       ε_t = A_t − (λA_(t−1) + θ_t)；ε≠0 → 链被中断，查减值/重估/租赁变更/准则切换
  系统性偏差 ε 连续同号 → λ 取错、政策变更未追溯、或利润操纵

本模块把这些都做成函数，供作答与审计两条线共用。
"""
from __future__ import annotations

import pathlib
import sys


内部, 边界, 外部 = "句法内部", "句法边界", "句法外部"


def classify(lam: float) -> str:
    """系统类型：g = λ − 1。"""
    g = lam - 1.0
    if abs(g) < 1e-9:
        return "维持型"
    return "自驱动型" if g > 0 else "耗散型"


def layer(lam_fixed: bool, theta_independent: bool, chain_intact: bool) -> str:
    """按书里的三条件判定属于哪一层。"""
    if lam_fixed and theta_independent and chain_intact:
        return 内部
    if lam_fixed and theta_independent:
        return 边界
    return 外部


def run(lam: float, thetas: list[float], a0: float,
        resets: dict[int, float] | None = None) -> dict:
    """正向递推，支持边界事件重置（resets: {期号: 重置后余额}）。"""
    resets = resets or {}
    seq = [round(float(a0), 2)]
    detail = []
    for t in range(1, len(thetas) + 1):
        if t in resets:                       # 边界事件：递推暂停，以 FV 为新起点
            seq.append(round(float(resets[t]), 2))
            detail.append({"t": t, "方式": "重置", "A": seq[-1],
                           "说明": "公允价值重估/减值/租赁变更"})
            continue
        a_prev = seq[-1]
        a_t = lam * a_prev + thetas[t - 1]
        seq.append(round(a_t, 2))
        detail.append({"t": t, "方式": "递推", "λA_(t−1)": round(lam * a_prev, 2),
                       "θ": thetas[t - 1], "A": seq[-1]})
    return {"序列": seq, "明细": detail, "λ": lam, "类型": classify(lam)}


def residual(seq: list[float], lam: float, thetas: list[float]) -> list[dict]:
    """残差 ε_t = A_t − (λA_(t−1) + θ_t)；非零即链被中断。"""
    out = []
    for t in range(1, len(seq)):
        expect = lam * seq[t - 1] + (thetas[t - 1] if t - 1 < len(thetas) else 0.0)
        eps = round(seq[t] - expect, 2)
        out.append({"t": t, "ε": eps,
                    "判断": "无异常" if abs(eps) <= 0.01 else "递推链中断"})
    return out


def systematic(residuals: list[dict]) -> dict:
    """系统性偏差：ε 连续同号。"""
    signs = [1 if r["ε"] > 0.01 else (-1 if r["ε"] < -0.01 else 0) for r in residuals]
    run_len, best = 0, 0
    prev = 0
    for s in signs:
        if s == 0:
            run_len, prev = 0, 0
            continue
        run_len = run_len + 1 if s == prev else 1
        prev = s
        best = max(best, run_len)
    return {"最长同号期数": best,
            "判定": "疑似系统性偏差" if best >= 3 else "未见系统性偏差",
            "可能原因": ["λ 取值错（利率/折旧率）", "政策变更未正确追溯", "系统性利润操纵"]
            if best >= 3 else []}


def back_out_theta(seq: list[float], lam: float) -> list[dict]:
    """反解 θ_t（书里 10.2 的审计公式表格）。"""
    return [{"t": t, "θ̂": round(seq[t] - lam * seq[t - 1], 2)}
            for t in range(1, len(seq))]


def back_out_lambda(seq: list[float]) -> list[dict]:
    """反解 λ（耗散型常用）：λ̂_t = A_t / A_(t−1)。"""
    out = []
    for t in range(1, len(seq)):
        out.append({"t": t, "λ̂": round(seq[t] / seq[t - 1], 6) if seq[t - 1] else None})
    return out


def back_out_lambda_from_thetas(seq: list[float], thetas: list[float]) -> float | None:
    """θ 已知时反解 λ：用首尾两期。"""
    n = len(seq) - 1
    if n < 1:
        return None
    num = seq[n] - sum(thetas[i] for i in range(n))
    return round(num / seq[0], 6) if seq[0] else None


# ── 演示（对应书里三准则 + 一次中断）──────────────────────────────
if __name__ == "__main__":
    print("=" * 78)
    # 直线折旧：λ=1，θ=−95，A0=1000
    r1 = run(1.0, [-95.0] * 10, 1000.0)
    print(f"直线折旧：类型 {r1['类型']}｜10 年末 {r1['序列'][-1]:,.2f}")
    print("  反解 θ（折旧额）：", [x["θ̂"] for x in back_out_theta(r1["序列"], 1.0)][:4], "…")
    print("  残差判定：", residual(r1["序列"], 1.0, [-95.0] * 10)[0]["判断"])

    # 摊余成本：λ=1+3%，θ=−500
    r2 = run(1.03, [-500.0] * 3, 9800.0)
    print(f"\n摊余成本：类型 {r2['类型']}｜序列 {r2['序列']}")
    print("  反解名义流（书里 CF 公式）：", [x["θ̂"] for x in back_out_theta(r2["序列"], 1.03)])

    # 双倍余额：λ=1−2/5=0.6，θ=0
    r3 = run(0.6, [0.0] * 4, 1000.0)
    print(f"\n双倍余额：类型 {r3['类型']}｜序列 {r3['序列']}")
    print("  反解 λ：", [x["λ̂"] for x in back_out_lambda(r3["序列"])][:4])

    # 中断示例：第 3 年减值，余额重置为 400
    seq_reset = run(1.0, [-95.0] * 5, 1000.0, resets={3: 400.0})
    eps = residual(seq_reset["序列"], 1.0, [-95.0] * 5)
    print(f"\n中断示例：序列 {seq_reset['序列']}")
    print("  残差：", [e["ε"] for e in eps])
    print("  审计判断：", [e["判断"] for e in eps])
    print("  是否系统性：", systematic(eps)["判定"])
