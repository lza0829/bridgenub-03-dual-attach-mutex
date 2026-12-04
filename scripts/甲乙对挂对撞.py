"""scripts/甲乙对挂对撞.py — 双线程抢同口，一绿一红现场脚本。

用法：
  python scripts/甲乙对挂对撞.py            # 走真 HTTP 接口（默认 127.0.0.1:12700）
  python scripts/甲乙对挂对撞.py --直调     # 不起服务，直调 SQLite + 桥纽栈

验收点：
  - 同口同时两笔挂缆，只许一笔绿；
  - 双绿或拿不出互斥证，判错（退出码 1）；
  - 败方回包必带「互斥落败」文案；
  - 邻口挂票串不进来：另一口可独立挂绿。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

根 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(根 / "backend"))


def _引(路: str) -> str:
    from urllib.parse import quote

    return quote(路, safe="/?=&")


def _发(基: str, 路: str, 体: dict | None = None):
    if 体 is None:
        req = urllib.request.Request(基 + _引(路), method="GET")
    else:
        req = urllib.request.Request(
            基 + _引(路),
            data=json.dumps(体).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        原 = e.read()
        try:
            体 = json.loads(原 or b"{}")
        except Exception:
            体 = {"detail": 原.decode("utf-8", "replace")}
        return e.code, 体


def 走接口(基: str) -> int:
    print(f"[对撞] 目标 {基}")
    _发(基, "/演示清台", {})
    对 = _发(基, "/演示成对", {})[1]
    桥甲 = _发(基, "/演示建桥", {"域号": "域甲"})[1]["桥号"]
    桥乙 = _发(基, "/演示建桥", {"域号": "域乙"})[1]["桥号"]
    口甲, 口乙 = 对["甲端"], 对["乙端"]
    挂前 = _发(基, "/总览")[1]["挂缆数"]
    print(f"[对撞] 口甲={口甲} 口乙={口乙} 挂前挂缆数={挂前}")

    果 = {}

    def 抢(名: str, 口: str):
        果[名] = _发(基, "/挂缆入桥", {"口名": 口})

    # 同口双线程对撞（各点两次，模拟连点）
    def 连点(键, 口):
        for i in (1, 2):
            抢(f"{键}{i}", 口)

    t1 = threading.Thread(target=连点, args=("甲", 口甲))
    t2 = threading.Thread(target=连点, args=("乙", 口甲))
    t1.start(); t2.start(); t1.join(); t2.join()

    绿 = [k for k, (码, _) in 果.items() if 码 == 200]
    红 = [k for k, (码, _) in 果.items() if 码 != 200]
    胜证 = [体.get("证号") for k, (码, 体) in 果.items() if 码 == 200]
    print(f"[同口] 绿={len(绿)} 红={len(红)} 证={胜证}")
    错 = []
    if len(绿) != 1:
        错.append(f"同口双线程应一绿，实得绿 {len(绿)}")
    if not any(胜证):
        错.append("胜方拿不出互斥证")
    for k in 红:
        码, 体 = 果[k]
        文案 = 体.get("文案") or 体.get("detail") or ""
        if "互斥落败" not in 文案:
            错.append(f"败方 {k} 回包缺互斥落败文案：{体}")

    核 = _发(基, "/桥纽核")[1]
    print(f"[核] 核对位={核.get('核对位')} 挂缆数={核.get('挂缆数')} 互斥有无={核.get('互斥有无')}")
    if 核.get("核对位") != "通过":
        错.append(f"桥纽核漂移：{核.get('问题')}")
    if 核.get("挂缆数") != 挂前 + 1:
        错.append(f"挂缆数应回 {挂前}+1，实得 {核.get('挂缆数')}")

    # 邻口独立挂，证明挂票不串口
    邻码, 邻体 = _发(基, "/挂缆入桥", {"口名": 口乙, "桥号": 桥乙})
    print(f"[邻口] {口乙} 码={邻码} 证={邻体.get('证号')}")
    if 邻码 != 200 or not 邻体.get("证号"):
        错.append(f"邻口应独立挂绿，实得 {邻码} {邻体}")

    # 样张按口名过滤可下载
    req = urllib.request.Request(基 + _引(f"/互斥账样张?口名={口甲}"))
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            头 = r.headers.get("Content-Disposition", "")
            内容 = r.read().decode("utf-8")
        if "attachment" not in 头 or 口甲 not in 内容:
            错.append("样张未按口名过滤或不可下载")
        print(f"[样张] {头.split('filename')[-1][:40]} 行={内容.count(chr(10))}")
    except Exception as e:
        错.append(f"样张下载失败：{e}")

    return _收口(错)


def 直调() -> int:
    import tempfile
    from app.modules import 桥纽栈, 双挂互斥闸
    from app.db import 连接

    错 = []
    目 = Path(tempfile.mkdtemp())
    import app.db as dbmod
    dbmod.数据目录 = 目
    dbmod.库路径 = 目 / "桥纽.db"

    def 一台():
        return 连接()

    c = 一台()
    桥纽栈.演示清台(c)
    对 = 桥纽栈.演示成对(c)
    桥纽栈.演示建桥(c, "域甲")
    桥纽栈.演示建桥(c, "域乙")
    口甲 = 对["甲端"]
    挂前 = 桥纽栈.总览(c)["挂缆数"]
    c.close()

    果 = {}

    def 抢(名):
        cc = 一台()
        try:
            果[名] = 桥纽栈.挂缆入桥(cc, "", 口甲)
        except 双挂互斥闸.互斥落败 as e:
            果[名] = {"ok": False, "文案": e.文案, "证号": e.证号}
        except Exception as e:  # noqa: BLE001
            果[名] = {"ok": False, "文案": str(e)}
        finally:
            cc.close()

    t1 = threading.Thread(target=lambda: [抢("甲1"), 抢("甲2")])
    t2 = threading.Thread(target=lambda: [抢("乙1"), 抢("乙2")])
    t1.start(); t2.start(); t1.join(); t2.join()

    绿 = [k for k, v in 果.items() if v.get("证号") and v.get("ok") is not False]
    if len(绿) != 1:
        错.append(f"同口双线程应一绿，实得绿 {len(绿)}：{果}")
    for k, v in 果.items():
        if v.get("ok") is False and "互斥落败" not in (v.get("文案") or ""):
            错.append(f"败方 {k} 缺互斥落败文案：{v}")
    print(f"[同口直调] 绿={len(绿)} 果={ {k: (v.get('ok'), v.get('证号')) for k, v in 果.items()} }")

    c = 一台()
    核 = 桥纽栈.桥纽核(c)
    c.close()
    print(f"[核] {核['核对位']} 挂缆数={核['挂缆数']}")
    if 核["核对位"] != "通过":
        错.append(f"桥纽核漂移：{核['问题']}")
    if 核["挂缆数"] != 挂前 + 1:
        错.append(f"挂缆数应回 {挂前}+1，实得 {核['挂缆数']}")
    return _收口(错)


def _收口(错) -> int:
    if 错:
        print("[判] 红：")
        for x in 错:
            print("  -", x)
        return 1
    print("[判] 绿：一绿一红，互斥证在，邻口不串。")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--基", default=os.environ.get("桥纽基址", "http://127.0.0.1:12700"))
    p.add_argument("--直调", action="store_true", help="不起服务，直调进程内")
    a = p.parse_args()
    return 直调() if a.直调 else 走接口(a.基)


if __name__ == "__main__":
    raise SystemExit(main())
