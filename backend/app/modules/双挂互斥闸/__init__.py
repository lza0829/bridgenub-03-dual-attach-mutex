"""双挂互斥闸：同一口同一时刻只许一笔挂缆成功。

证据形态只留一条路：**专账流水**（互斥账，证号前缀 `挂斥`）。
不另设口占用位，册与位不双写。

互斥靠 SQLite 写事务（BEGIN IMMEDIATE）串行化：
- 胜方：挂缆单与互斥账「胜」行同事务落账；
- 败方：空手返回，带「互斥落败文案」，不落第二份证；
- 半截挂残留（有缆无证）由「拉起」清退，挂缆数回到挂前水位。
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

错码 = "双挂互斥"
证前缀 = "挂斥"


class 互斥落败(Exception):
    """同口双挂争夺的败方；回包须带互斥落败文案，空手不落第二份证。"""

    def __init__(self, 口名: str, 占方缆号: str, 证号: str = ""):
        self.口名 = 口名
        self.占方缆号 = 占方缆号
        self.证号 = 证号
        self.文案 = 落败文案(口名, 占方缆号, 证号)
        super().__init__(self.文案)

    def 回包(self) -> dict:
        return {
            "ok": False,
            "错码": 错码,
            "文案": self.文案,
            "detail": self.文案,
            "口名": self.口名,
            "占方缆号": self.占方缆号,
            "证号": self.证号,
        }



def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 新证号() -> str:
    return f"{证前缀}-{uuid.uuid4().hex[:10]}"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 互斥账 (
  证号 TEXT PRIMARY KEY,
  口名 TEXT NOT NULL,
  缆号 TEXT NOT NULL DEFAULT '',
  结果 TEXT NOT NULL,
  原因 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS 互斥账_口名 ON 互斥账(口名, 记时);
"""
    )


def 开始写(c) -> None:
    """进入串行写事务；已处于事务内时先收口，避免嵌套 BEGIN。"""
    if c.in_transaction:
        c.commit()
    c.execute("BEGIN IMMEDIATE")


def 查占用(c, 口名: str):
    """返回该口当前未卸缆；无则 None。"""
    return c.execute(
        "SELECT * FROM 挂缆单 WHERE 口名=? AND 态!='卸' ORDER BY 挂时 LIMIT 1",
        (口名,),
    ).fetchone()


def 查胜(c, 口名: str, 缆号: str):
    return c.execute(
        "SELECT * FROM 互斥账 WHERE 口名=? AND 缆号=? AND 结果='胜' "
        "ORDER BY 记时 DESC LIMIT 1",
        (口名, 缆号),
    ).fetchone()


def 记胜(c, 口名: str, 缆号: str, 原因: str = "") -> str:
    证号 = 新证号()
    c.execute(
        "INSERT INTO 互斥账(证号,口名,缆号,结果,原因,记时) VALUES(?,?,?,?,?,?)",
        (证号, 口名, 缆号, "胜", 原因, 现在()),
    )
    return 证号


def 覆写结果(c, 缆号: str, 新: str, 原因: str) -> None:
    c.execute(
        "UPDATE 互斥账 SET 结果=?, 原因=? WHERE 缆号=? AND 结果='胜'",
        (新, 原因, 缆号),
    )


def 记清(c, 口名: str, 缆号: str, 原因: str) -> str:
    证号 = 新证号()
    c.execute(
        "INSERT INTO 互斥账(证号,口名,缆号,结果,原因,记时) VALUES(?,?,?,?,?,?)",
        (证号, 口名, 缆号, "清", 原因, 现在()),
    )
    return 证号


def 落败文案(口名: str, 占方缆号: str, 证号: str = "") -> str:
    证 = f"（证 {证号}）" if 证号 else "（无互斥证，宜先拉起清残）"
    return (
        f"互斥落败：口 {口名} 已由缆 {占方缆号} 占用{证}，"
        "请待拆缆后再挂；本次不落第二份互斥证。"
    )


def 拉起(c) -> dict:
    """启动/手动清残：半截挂（有缆无证）清退，挂缆数回挂前水位。

    - 互斥账「胜」行若缆号为空或指向不存在的缆，判为半写证，改记「废」；
    - 同口多个未卸缆时，保留最早且有胜证的缆，其余清退；
    - 未卸缆若拿不出胜证，一律判半截挂残留，清退。
    """
    初始化(c)
    开始写(c)
    清证, 清缆 = [], []
    try:
        for 证 in c.execute("SELECT * FROM 互斥账 WHERE 结果='胜'").fetchall():
            缆 = c.execute(
                "SELECT * FROM 挂缆单 WHERE 缆号=?", (证["缆号"],)
            ).fetchone() if 证["缆号"] else None
            if not 缆:
                覆写结果(c, 证["缆号"], "废", "互斥证半写（缆号为空或不存在的缆）")
                清证.append(证["证号"])
            elif 缆["态"] == "卸":
                # 正常强拆收口的证，改记「卸」，不算半截。
                覆写结果(c, 证["缆号"], "卸", "强拆收口")

        口组 = {}
        for 缆 in c.execute(
            "SELECT * FROM 挂缆单 WHERE 态!='卸' ORDER BY 口名, 挂时"
        ).fetchall():
            口组.setdefault(缆["口名"], []).append(缆)

        for 口名, 缆列 in 口组.items():
            有证 = [缆 for 缆 in 缆列 if 查胜(c, 口名, 缆["缆号"])]
            if len(缆列) > 1 and 有证:
                留 = 有证[0]
            elif len(缆列) > 1:
                留 = None  # 全为半截，整组回滚到挂前水位
            else:
                留 = 有证[0] if 有证 else None
            for 缆 in 缆列:
                if 留 is not None and 缆["缆号"] == 留["缆号"]:
                    continue
                c.execute("UPDATE 挂缆单 SET 态='卸' WHERE 缆号=?", (缆["缆号"],))
                记清(c, 口名, 缆["缆号"], "半截挂残留清退")
                清缆.append(缆["缆号"])
        c.commit()
    except BaseException:
        c.rollback()
        raise
    return {"清证": 清证, "清缆": 清缆, "清证数": len(清证), "清缆数": len(清缆)}


_表序 = ("网域袋", "对端口", "桥盘台", "挂缆单", "通断试", "拆缆账", "互斥账")


def 装载夹具(c, 目录: Path) -> dict:
    """把夹具目录里的 state.json 灌入空库（测试/演示用）。"""
    初始化(c)
    数据 = json.loads((Path(目录) / "state.json").read_text(encoding="utf-8"))
    for 表 in _表序:
        c.execute(f"DELETE FROM {表}")
        for 行 in 数据.get(表, []):
            列 = list(行.keys())
            值 = [行[k] for k in 列]
            c.execute(
                f"INSERT INTO {表}({','.join(列)}) VALUES({','.join('?' * len(列))})",
                值,
            )
    c.commit()
    return 数据


def 列账(c, 口名: str = ""):
    if 口名:
        return c.execute(
            "SELECT * FROM 互斥账 WHERE 口名=? ORDER BY 记时 DESC", (口名,)
        ).fetchall()
    return c.execute("SELECT * FROM 互斥账 ORDER BY 记时 DESC").fetchall()
