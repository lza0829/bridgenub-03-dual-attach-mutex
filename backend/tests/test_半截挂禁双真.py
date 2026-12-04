"""半截挂禁双真：拉起清残后挂缆数回挂前水位，禁假双真。"""
from pathlib import Path

夹具根 = Path(__file__).resolve().parents[2] / "fixtures"


def 核(client):
    return client.get("/桥纽核").json()


def test_半截挂禁止双真(client, 装夹具):
    """ torn 夹具：同口两缆无证 → 核漂移；拉起后回挂前水位（0）。"""
    装夹具("attach_mutex_torn")
    漂 = 核(client)
    assert 漂["核对位"] == "漂移", "有缆无证的口必须判漂移，禁假双真"
    assert 漂["挂缆数"] == 2
    assert any("无互斥证" in x for x in 漂["问题"]), 漂["问题"]

    起 = client.post("/拉起清残").json()
    assert 起["清缆数"] >= 2, f"同口半截两缆都应清退，实得 {起}"
    assert 起["清证数"] >= 1, "半写互斥证应改记废"

    回 = 核(client)
    assert 回["核对位"] == "通过", 回["问题"]
    assert 回["挂缆数"] == 0, f"拉起后挂缆数须回挂前水位 0，实得 {回['挂缆数']}"
    assert 回["互斥有无"] == "无"
    账 = client.get("/互斥账?口名=veth-torn-a").json()
    assert all(x["结果"] != "胜" for x in 账), f"残留胜证未废：{账}"

    # 清干净后可正常单挂，恰一证
    assert client.post("/挂缆入桥", json={"口名": "veth-torn-a"}).status_code == 200
    后 = 核(client)
    assert 后["核对位"] == "通过"
    assert 后["挂缆数"] == 1


def test_半截挂_挂缆与强拆交错(client, 对撞台):
    """挂→半截（直接改库造残）→强拆交错→拉起，数回挂前水位。"""
    口甲 = 对撞台["口甲"]
    from app.db import 连接

    挂前 = client.get("/总览").json()["挂缆数"]
    r = client.post("/挂缆入桥", json={"口名": 口甲})
    assert r.status_code == 200
    缆号 = r.json()["缆号"]

    # 半截残留：撤掉胜证、再塞一条无证同口缆（模拟写只落一半）
    c = 连接()
    try:
        c.execute("UPDATE 互斥账 SET 结果='废' WHERE 缆号=?", (缆号,))
        c.execute(
            "INSERT INTO 挂缆单(缆号,口名,桥号,域号,态,挂时) VALUES(?,?,?,?,?,?)",
            ("缆-torn-x", 口甲, 对撞台["桥甲"], "域甲", "挂", "2026-12-04T01:00:00Z"),
        )
        c.commit()
    finally:
        c.close()

    漂 = 核(client)
    assert 漂["核对位"] == "漂移"
    assert 漂["挂缆数"] == 2

    # 交错：拉起清残后立刻再挂一记，仍应一绿一证
    起 = client.post("/拉起清残").json()
    assert client.post("/拉起清残").json()["清缆数"] == 0, "重复拉起应幂等"
    assert 起["清缆数"] == 2
    回 = 核(client)
    assert 回["挂缆数"] == 挂前, f"拉起后应回挂前水位 {挂前}，实得 {回['挂缆数']}"
    assert 回["核对位"] == "通过"

    重挂 = client.post("/挂缆入桥", json={"口名": 口甲})
    assert 重挂.status_code == 200
    末 = 核(client)
    assert 末["挂缆数"] == 挂前 + 1
    assert 末["核对位"] == "通过", 末["问题"]


def test_半截挂_互斥证半写不得算胜(client, 对撞台):
    口甲 = 对撞台["口甲"]
    from app.db import 连接

    r = client.post("/挂缆入桥", json={"口名": 口甲})
    assert r.status_code == 200
    缆号 = r.json()["缆号"]
    c = 连接()
    try:
        c.execute("UPDATE 互斥账 SET 缆号='' WHERE 缆号=?", (缆号,))
        c.commit()
    finally:
        c.close()
    漂 = 核(client)
    assert 漂["核对位"] == "漂移", "互斥证缆号为空（半写）不得算胜"
    起 = client.post("/拉起清残").json()
    assert 起["清证数"] == 1
    assert 核(client)["挂缆数"] == 0
    assert 核(client)["核对位"] == "通过"
