import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["数据目录"] = str(Path(__file__).resolve().parent / "_testdata")

from app.main import app  # noqa: E402

夹具根 = Path(__file__).resolve().parents[2] / "fixtures"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path))
    from app import seed
    import app.db as dbmod

    dbmod.数据目录 = Path(tmp_path)
    dbmod.库路径 = Path(tmp_path) / "桥纽.db"
    seed.初始化库()
    return TestClient(app)


@pytest.fixture()
def 对撞台(client):
    """清台→成对→两域建桥，返回 dict：口甲/口乙/桥甲/桥乙。"""
    assert client.post("/演示清台").status_code == 200
    对 = client.post("/演示成对").json()
    桥甲 = client.post("/演示建桥", json={"域号": "域甲"}).json()["桥号"]
    桥乙 = client.post("/演示建桥", json={"域号": "域乙"}).json()["桥号"]
    return {"口甲": 对["甲端"], "口乙": 对["乙端"], "桥甲": 桥甲, "桥乙": 桥乙}


@pytest.fixture()
def 装夹具():
    """把 fixtures/<名>/state.json 灌入当前测试库。"""
    from app.db import 连接
    from app.modules import 双挂互斥闸

    def _装(名: str):
        c = 连接()
        try:
            return 双挂互斥闸.装载夹具(c, 夹具根 / 名)
        finally:
            c.close()

    return _装
