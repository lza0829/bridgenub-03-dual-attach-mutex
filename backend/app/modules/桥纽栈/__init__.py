"""虚接口 / 桥接挂口主链。"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.modules import 双挂互斥闸


class 桥纽异常(Exception):
    pass


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:10]}"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 网域袋 (
  域号 TEXT PRIMARY KEY,
  名 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '活',
  入册时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 对端口 (
  对号 TEXT PRIMARY KEY,
  甲端 TEXT NOT NULL,
  乙端 TEXT NOT NULL,
  甲域 TEXT NOT NULL,
  乙域 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '活',
  成对时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 桥盘台 (
  桥号 TEXT PRIMARY KEY,
  名 TEXT NOT NULL,
  所属域 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '开',
  建时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 挂缆单 (
  缆号 TEXT PRIMARY KEY,
  口名 TEXT NOT NULL,
  桥号 TEXT NOT NULL,
  域号 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '挂',
  挂时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 通断试 (
  试号 TEXT PRIMARY KEY,
  源口 TEXT NOT NULL,
  目标口 TEXT NOT NULL,
  结果 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 拆缆账 (
  账号 TEXT PRIMARY KEY,
  缆号 TEXT NOT NULL,
  仍忙因 TEXT NOT NULL DEFAULT '',
  错码 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 空桩 (
  名 TEXT PRIMARY KEY,
  说明 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '空'
);
"""
    )
    双挂互斥闸.初始化(c)


def 演示清台(c) -> dict:
    初始化(c)
    for t in ("拆缆账", "通断试", "挂缆单", "桥盘台", "对端口", "网域袋", "互斥账"):
        c.execute(f"DELETE FROM {t}")
    ts = 现在()
    c.execute(
        "INSERT INTO 网域袋(域号,名,态,入册时) VALUES(?,?,?,?)",
        ("域甲", "业务域甲", "活", ts),
    )
    c.execute(
        "INSERT INTO 网域袋(域号,名,态,入册时) VALUES(?,?,?,?)",
        ("域乙", "旁路域乙", "活", ts),
    )
    c.commit()
    return 总览(c)


def 总览(c) -> dict:
    return {
        "域数": c.execute("SELECT COUNT(*) FROM 网域袋").fetchone()[0],
        "对数": c.execute("SELECT COUNT(*) FROM 对端口").fetchone()[0],
        "活对": c.execute("SELECT COUNT(*) FROM 对端口 WHERE 态='活'").fetchone()[0],
        "桥数": c.execute("SELECT COUNT(*) FROM 桥盘台").fetchone()[0],
        "挂缆数": c.execute("SELECT COUNT(*) FROM 挂缆单 WHERE 态!='卸'").fetchone()[0],
        "忙缆": c.execute("SELECT COUNT(*) FROM 挂缆单 WHERE 态='忙'").fetchone()[0],
        "试次": c.execute("SELECT COUNT(*) FROM 通断试").fetchone()[0],
        "拆账行": c.execute("SELECT COUNT(*) FROM 拆缆账").fetchone()[0],
    }


def 演示成对(c) -> dict:
    甲 = c.execute("SELECT * FROM 网域袋 WHERE 域号='域甲'").fetchone()
    乙 = c.execute("SELECT * FROM 网域袋 WHERE 域号='域乙'").fetchone()
    if not 甲 or not 乙:
        raise 桥纽异常("请先演示清台")
    if 甲["态"] != "活" or 乙["态"] != "活":
        raise 桥纽异常("网域非活不可成对")
    ts = 现在()
    对号 = 新号("对")
    甲端 = f"veth-{对号[-6:]}-a"
    乙端 = f"veth-{对号[-6:]}-b"
    c.execute(
        "INSERT INTO 对端口(对号,甲端,乙端,甲域,乙域,态,成对时) VALUES(?,?,?,?,?,?,?)",
        (对号, 甲端, 乙端, "域甲", "域乙", "活", ts),
    )
    c.commit()
    return {"对号": 对号, "甲端": 甲端, "乙端": 乙端, "总览": 总览(c)}


def 演示建桥(c, 域号: str = "域甲") -> dict:
    域 = c.execute("SELECT * FROM 网域袋 WHERE 域号=?", (域号,)).fetchone()
    if not 域:
        raise 桥纽异常("网域不存在")
    if 域["态"] != "活":
        raise 桥纽异常("冻域不可建桥")
    ts = 现在()
    桥号 = 新号("桥")
    c.execute(
        "INSERT INTO 桥盘台(桥号,名,所属域,态,建时) VALUES(?,?,?,?,?)",
        (桥号, f"桥-{域号}", 域号, "开", ts),
    )
    c.commit()
    return {"桥号": 桥号, "总览": 总览(c)}


def 挂缆入桥(c, 桥号: str = "", 口名: str = "") -> dict:
    双挂互斥闸.开始写(c)
    try:
        果 = _挂缆入桥_事务内(c, 桥号, 口名)
        c.commit()
        return 果
    except 双挂互斥闸.互斥落败 as e:
        c.rollback()
        raise e
    except BaseException:
        c.rollback()
        raise


def _挂缆入桥_事务内(c, 桥号: str, 口名: str) -> dict:
    if 口名:
        # 先认口，再按口所属域挑桥：未带桥号时不得跨域抓桥。
        对 = c.execute(
            "SELECT * FROM 对端口 WHERE (甲端=? OR 乙端=?) AND 态='活'",
            (口名, 口名),
        ).fetchone()
        if not 对:
            raise 桥纽异常("口名不在活对端上")
        域号 = 对["甲域"] if 对["甲端"] == 口名 else 对["乙域"]
        if 桥号:
            桥 = c.execute("SELECT * FROM 桥盘台 WHERE 桥号=?", (桥号,)).fetchone()
        else:
            桥 = c.execute(
                "SELECT * FROM 桥盘台 WHERE 态='开' AND 所属域=? "
                "ORDER BY 建时 DESC, rowid DESC LIMIT 1",
                (域号,),
            ).fetchone()
        if not 桥:
            raise 桥纽异常("无可用桥盘")
        if 桥["态"] != "开":
            raise 桥纽异常("封印桥不可挂缆")
        if 域号 != 桥["所属域"]:
            raise 桥纽异常("跨域串挂禁")
    else:
        桥 = c.execute(
            "SELECT * FROM 桥盘台 WHERE 态='开' ORDER BY 建时 DESC, rowid DESC LIMIT 1"
        ).fetchone() if not 桥号 else c.execute(
            "SELECT * FROM 桥盘台 WHERE 桥号=?", (桥号,)
        ).fetchone()
        if not 桥:
            raise 桥纽异常("无可用桥盘")
        if 桥["态"] != "开":
            raise 桥纽异常("封印桥不可挂缆")
        对 = c.execute(
            "SELECT * FROM 对端口 WHERE 甲域=? AND 态='活' ORDER BY 成对时 DESC LIMIT 1",
            (桥["所属域"],),
        ).fetchone()
        if not 对:
            raise 桥纽异常("无对端可挂")
        口名 = 对["甲端"]
        域号 = 对["甲域"]
    已 = 双挂互斥闸.查占用(c, 口名)
    if 已:
        胜证 = 双挂互斥闸.查胜(c, 口名, 已["缆号"])
        raise 双挂互斥闸.互斥落败(口名, 已["缆号"], 胜证["证号"] if 胜证 else "")
    ts = 现在()
    缆号 = 新号("缆")
    c.execute(
        "INSERT INTO 挂缆单(缆号,口名,桥号,域号,态,挂时) VALUES(?,?,?,?,?,?)",
        (缆号, 口名, 桥["桥号"], 域号, "挂", ts),
    )
    证号 = 双挂互斥闸.记胜(c, 口名, 缆号, "挂缆入桥")
    return {
        "缆号": 缆号,
        "口名": 口名,
        "桥号": 桥["桥号"],
        "证号": 证号,
        "互斥": "胜",
        "总览": 总览(c),
    }


def 占忙点(c, 缆号: str = "") -> dict:
    双挂互斥闸.开始写(c)
    try:
        果 = _占忙点_事务内(c, 缆号)
        c.commit()
        return 果
    except BaseException:
        c.rollback()
        raise


def _占忙点_事务内(c, 缆号: str) -> dict:
    if not 缆号:
        缆 = c.execute(
            "SELECT * FROM 挂缆单 WHERE 态='挂' ORDER BY 挂时 DESC LIMIT 1"
        ).fetchone()
    else:
        缆 = c.execute("SELECT * FROM 挂缆单 WHERE 缆号=?", (缆号,)).fetchone()
    if not 缆:
        raise 桥纽异常("无挂态缆")
    if 缆["态"] == "卸":
        raise 桥纽异常("已卸不可占忙")
    c.execute("UPDATE 挂缆单 SET 态='忙' WHERE 缆号=?", (缆["缆号"],))
    return {"缆号": 缆["缆号"], "态": "忙", "总览": 总览(c)}


def 强拆挂缆(c, 缆号: str) -> dict:
    双挂互斥闸.开始写(c)
    try:
        果 = _强拆挂缆_事务内(c, 缆号)
        c.commit()
        return 果
    except BaseException:
        c.rollback()
        raise


def _强拆挂缆_事务内(c, 缆号: str) -> dict:
    缆 = c.execute("SELECT * FROM 挂缆单 WHERE 缆号=?", (缆号,)).fetchone()
    if not 缆:
        raise 桥纽异常("缆不存在")
    if 缆["态"] == "卸":
        raise 桥纽异常("已卸")
    if 缆["态"] == "忙":
        账号 = 新号("拆")
        c.execute(
            "INSERT INTO 拆缆账(账号,缆号,仍忙因,错码,记时) VALUES(?,?,?,?,?)",
            (账号, 缆号, "口仍忙点", "忙点拆缆拒", 现在()),
        )
        return {"ok": False, "账号": 账号, "错码": "忙点拆缆拒", "总览": 总览(c)}
    c.execute("UPDATE 挂缆单 SET 态='卸' WHERE 缆号=?", (缆号,))
    return {"ok": True, "缆号": 缆号, "总览": 总览(c)}


def 通断一试(c, 源口: str = "", 目标口: str = "") -> dict:
    if not 源口 or not 目标口:
        对 = c.execute(
            "SELECT * FROM 对端口 WHERE 态='活' ORDER BY 成对时 DESC LIMIT 1"
        ).fetchone()
        if not 对:
            raise 桥纽异常("无活对端")
        源口, 目标口 = 对["甲端"], 对["乙端"]
    源挂 = c.execute(
        "SELECT * FROM 挂缆单 WHERE 口名=? AND 态!='卸'", (源口,)
    ).fetchone()
    结果 = "通" if 源挂 else "断"
    试号 = 新号("试")
    c.execute(
        "INSERT INTO 通断试(试号,源口,目标口,结果,记时) VALUES(?,?,?,?,?)",
        (试号, 源口, 目标口, 结果, 现在()),
    )
    c.commit()
    return {"试号": 试号, "结果": 结果, "总览": 总览(c)}


def 桥纽核(c) -> dict:
    """
    核出口名、挂缆数、互斥有无；与挂缆单 / 对端口 / 拆缆账 / 互斥账同源。
    - 核对位 == "通过" 才算核过；漂移即整笔红。
    - 挂缆数取总览同源查询结果，不做本地加减。
    """
    问题 = []
    for 对 in c.execute("SELECT * FROM 对端口 WHERE 态='活'").fetchall():
        for 域 in (对["甲域"], 对["乙域"]):
            if not c.execute("SELECT 1 FROM 网域袋 WHERE 域号=?", (域,)).fetchone():
                问题.append(f"对{对['对号']}缺域{域}")

    挂缆数 = 0
    互斥口 = set()
    for 缆 in c.execute("SELECT * FROM 挂缆单 WHERE 态!='卸'").fetchall():
        桥 = c.execute("SELECT * FROM 桥盘台 WHERE 桥号=?", (缆["桥号"],)).fetchone()
        if not 桥:
            问题.append(f"缆{缆['缆号']}缺桥")
        elif 桥["所属域"] != 缆["域号"]:
            问题.append(f"缆{缆['缆号']}域桥不一致")
        对 = c.execute(
            "SELECT 1 FROM 对端口 WHERE (甲端=? OR 乙端=?) AND 态='活'",
            (缆["口名"], 缆["口名"]),
        ).fetchone()
        if not 对:
            问题.append(f"缆{缆['缆号']}口不在活对")
        挂缆数 += 1
        if 缆["口名"] in 互斥口:
            问题.append(f"口{缆['口名']}双缆未卸")
        互斥口.add(缆["口名"])
        if not 双挂互斥闸.查胜(c, 缆["口名"], 缆["缆号"]):
            问题.append(f"缆{缆['缆号']}口{缆['口名']}无互斥证")
    for 证 in c.execute("SELECT * FROM 互斥账 WHERE 结果='胜'").fetchall():
        if not 证["缆号"] or not c.execute(
            "SELECT 1 FROM 挂缆单 WHERE 缆号=?", (证["缆号"],)
        ).fetchone():
            问题.append(f"互斥证{证['证号']}半写或缺缆")
    return {
        "口名": sorted(互斥口),
        "挂缆数": 挂缆数,
        "互斥有无": "有" if 挂缆数 else "无",
        "核对位": "通过" if not 问题 else "漂移",
        "问题": 问题,
        "总览": 总览(c),
    }
