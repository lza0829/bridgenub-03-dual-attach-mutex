"""单挂绿：单口单笔挂成功，互斥证落专账，桥纽核同源通过。"""
from pathlib import Path

夹具根 = Path(__file__).resolve().parents[2] / "fixtures"


def test_单挂绿(client, 对撞台):
    口甲 = 对撞台["口甲"]
    前 = client.get("/总览").json()["挂缆数"]
    r = client.post("/挂缆入桥", json={"口名": 口甲, "桥号": 对撞台["桥甲"]})
    assert r.status_code == 200, r.text
    体 = r.json()
    assert 体["互斥"] == "胜"
    assert 体["证号"].startswith("挂斥")

    # 证据只走专账：互斥账恰一行「胜」
    账 = client.get(f"/互斥账?口名={口甲}").json()
    assert len(账) == 1, f"单挂应恰一证，实得 {账}"
    assert 账[0]["结果"] == "胜"
    assert 账[0]["证号"] == 体["证号"]
    assert 账[0]["缆号"] == 体["缆号"]

    核算 = client.get("/桥纽核").json()
    assert 核算["核对位"] == "通过", 核算["问题"]
    assert 核算["挂缆数"] == 前 + 1
    assert 核算["互斥有无"] == "有"
    assert 核算["口名"] == [口甲]


def test_单挂绿_夹具正样本(client, 装夹具):
    装夹具("attach_mutex_one")
    核算 = client.get("/桥纽核").json()
    assert 核算["核对位"] == "通过", 核算["问题"]
    assert 核算["挂缆数"] == 1
    assert 核算["互斥有无"] == "有"
    账 = client.get("/互斥账?口名=veth-one-a").json()
    assert len(账) == 1 and 账[0]["证号"].startswith("挂斥")

    # 正样本口已被占：再挂即互斥落败
    r = client.post("/挂缆入桥", json={"口名": "veth-one-a"})
    assert r.status_code == 409, r.text
    assert "互斥落败" in r.json()["文案"]


def test_单挂绿_下载样张按口名过滤(client, 对撞台):
    口甲 = 对撞台["口甲"]
    assert client.post("/挂缆入桥", json={"口名": 口甲}).status_code == 200
    r = client.get(f"/互斥账样张?口名={口甲}")
    assert r.status_code == 200
    assert "attachment" in r.headers.get("content-disposition", "")
    assert "text/csv" in r.headers.get("content-type", "")
    文 = r.text
    行 = [x for x in 文.splitlines() if x.strip()]
    assert 行[0].lstrip("﻿").startswith("证号,口名,结果,记时")
    assert len(行) == 2, f"按口名过滤应只一行样张，实得 {行}"
    assert 口甲 in 行[1]
    # 邻口不进样张
    空 = client.post("/挂缆入桥", json={"口名": 对撞台["口乙"], "桥号": 对撞台["桥乙"]})
    assert 空.status_code == 200
    再 = client.get(f"/互斥账样张?口名={口甲}").text
    assert 对撞台["口乙"] not in 再, "邻口票据串进样张"
