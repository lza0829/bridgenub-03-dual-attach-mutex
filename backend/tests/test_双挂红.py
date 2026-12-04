"""双挂红：同口双线程/连点抢挂，必须一绿一红；双绿或互斥证缺失即错。"""
import threading

import pytest


def test_双线程同口一绿一红(client, 对撞台):
    口甲 = 对撞台["口甲"]
    结果 = {}
    栅 = threading.Barrier(2)

    def 抢(键):
        try:
            栅.wait(30)
        except threading.BrokenBarrierError:
            pass
        try:
            r = client.post("/挂缆入桥", json={"口名": 口甲})
            结果[键] = (r.status_code, r.json())
        except Exception as e:  # noqa: BLE001
            结果[键] = (0, {"异常": str(e)})

    t1 = threading.Thread(target=抢, args=("甲",))
    t2 = threading.Thread(target=抢, args=("乙",))
    t1.start(); t2.start(); t1.join(30); t2.join(30)
    assert not t1.is_alive() and not t2.is_alive()
    assert len(结果) == 2, f"两线程都应落果，实得 {结果}"

    绿 = [k for k, (码, _) in 结果.items() if 码 == 200]
    红 = [k for k, (码, _) in 结果.items() if 码 == 409]
    assert len(绿) == 1, f"同口双线程应一绿，实得 {结果}"
    assert len(红) == 1, f"同口双线程应一红，实得 {结果}"

    胜体 = 结果[绿[0]][1]
    assert 胜体["证号"].startswith("挂斥"), "胜方必须落互斥证（证号前缀 挂斥）"
    assert 胜体["互斥"] == "胜"

    败体 = 结果[红[0]][1]
    assert 败体["错码"] == "双挂互斥"
    assert "互斥落败" in (败体.get("文案") or ""), "败方回包缺互斥落败文案"


def test_连点两次不算双线程(client, 对撞台):
    口甲 = 对撞台["口甲"]
    一 = client.post("/挂缆入桥", json={"口名": 口甲})
    assert 一.status_code == 200, 一.text
    二 = client.post("/挂缆入桥", json={"口名": 口甲})
    assert 二.status_code == 409, "连点第二次必须是互斥落败，不得双绿"
    文案 = 二.json().get("文案", "")
    assert "互斥落败" in 文案
    assert 一.json()["证号"] in 文案, "败方文案应点出胜方互斥证"

    核算 = client.get("/桥纽核").json()
    assert 核算["核对位"] == "通过"
    assert 核算["挂缆数"] == 1, "连点后挂缆数仍应为 1（禁双绿）"


def test_邻口挂票串不进来(client, 对撞台):
    口甲, 口乙 = 对撞台["口甲"], 对撞台["口乙"]
    a = client.post("/挂缆入桥", json={"口名": 口甲})
    assert a.status_code == 200
    b = client.post("/挂缆入桥", json={"口名": 口乙, "桥号": 对撞台["桥乙"]})
    assert b.status_code == 200, f"邻口应独立挂绿，实得 {b.status_code} {b.text}"
    assert a.json()["证号"] != b.json()["证号"]
    账 = client.get("/互斥账").json()
    甲证 = [x for x in 账 if x["口名"] == 口甲 and x["结果"] == "胜"]
    乙证 = [x for x in 账 if x["口名"] == 口乙 and x["结果"] == "胜"]
    assert len(甲证) == 1 and len(乙证) == 1, "邻口票据各归各口，禁串"


def test_册与位不双写(client, 对撞台):
    """证据只留专账流水一条路：不得出现口占用位表。"""
    口甲 = 对撞台["口甲"]
    r = client.post("/挂缆入桥", json={"口名": 口甲})
    assert r.status_code == 200
    from app.db import 连接

    c = 连接()
    try:
        表 = {x[0] for x in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
    finally:
        c.close()
    assert "互斥账" in 表
    assert not any("占用位" in t or "口位" in t for t in 表), f"不得另设口占用位：{表}"
