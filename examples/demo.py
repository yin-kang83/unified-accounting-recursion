# -*- coding: utf-8 -*-
"""六个算例：把统一句法的三类系统与残差审计跑一遍。"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from unified_syntax import layer, residual, run, systematic


def show(name: str, *args, resets=None) -> None:
    r = run(*args, resets=resets)
    eps = residual(r["序列"], r["λ"], args[1])
    print(f"{name}｜λ={r['λ']:g}（{r['类型']}）")
    print(f"  余额序列：{', '.join(f'{x:,.2f}' for x in r['序列'])}")
    print(f"  残差：{', '.join(f'{e[chr(949)]:.2f}' if False else f'{e['ε']:,.2f}' for e in eps)}")
    broken = [e["t"] for e in eps if e["判断"] != "无异常"]
    print(f"  判定：{'无异常' if not broken else '第 ' + '、'.join(map(str, broken)) + ' 期链中断'}"
          f"；系统性：{systematic(eps)['判定']}")
    print()


if __name__ == "__main__":
    print("三层边界：", layer(True, True, True), "/", layer(True, True, False), "/", layer(False, True, True))
    print()
    show("直线折旧", 1.0, [-95.0] * 10, 1000.0)
    show("摊余成本", 1.03, [-500.0] * 4, 9800.0)
    show("租赁负债", 1.06, [-1_000_000.0] * 3, 4_212_400.0)
    show("双倍余额", 0.6, [0.0] * 4, 1000.0)
    show("使用权资产摊销", 1.0, [-842_480.0] * 4, 4_212_400.0)
    show("第 3 年减值重置", 1.0, [-95.0] * 5, 1000.0, resets={3: 400.0})
