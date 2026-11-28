# -*- coding: utf-8 -*-
"""用 CSV 余额序列跑残差扫描。

输入 CSV 需两列：期号, 余额
  t,A_t
  0,1000
  1,905
  ...

用法
  python examples/residual_scan.py data.csv --lam 1.0
"""
from __future__ import annotations

import argparse
import csv

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from unified_syntax import back_out_theta, residual, systematic


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--lam", type=float, required=True, help="留存率 λ（折旧/摊销为 1，摊余成本为 1+r）")
    args = ap.parse_args()

    seq = []
    with open(args.csv, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            seq.append(float(row["A_t"]))
    if len(seq) < 2:
        print("序列太短")
        return 1

    # θ 未知时，用反解出的每期 θ 再算残差（此时残差恒为 0，只用于看 θ 序列是否稳定）
    thetas = [x["θ̂"] for x in back_out_theta(seq, args.lam)]
    eps = residual(seq, args.lam, thetas)
    print("θ̂：", ", ".join(f"{t:,.2f}" for t in thetas))
    print("残差：", ", ".join(f"{e['ε']:,.2f}" for e in eps))
    print("系统性：", systematic(eps)["判定"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
