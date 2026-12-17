# -*- coding: utf-8 -*-
"""公共 fixture 与数据辅助：登录态、请求客户端、订单清理三类核心 fixture。

设计要点：
- base_user：session 级，只做只读/权限类检查，全进程注册一次，减少注册压力；
- fresh_user / second_user / poor_user：function 级，每用例一个全新账号，
  保证余额、订单等状态隔离，多次执行不互相污染（数据唯一化）；
- order_guard：function 级订单清理，用例里创建的订单在 teardown 兜底取消，
  避免锁座影响共享服务器上的同学。
"""
import secrets
import time
from datetime import datetime

import pytest

from common.http_client import HttpClient
from common.log_util import get_logger, setup_logger
from common.read_config import base_url, get
from common.token_manager import TokenManager

logger = get_logger()


# ---------------------------------------------------------------- 配置与客户端
@pytest.fixture(scope="session")
def cfg():
    """外置配置（config/env.yaml + 环境变量覆盖）。"""
    return {
        "base_url": base_url(),
        "timeout": get("timeout", 10),
        "retry": get("retry", 2),
        "log_dir": get("log_dir", "logs"),
    }


@pytest.fixture(scope="session")
def client(cfg):
    """统一请求客户端：Session + 超时 + 重试 + Token 自动注入。"""
    setup_logger("cineflow", cfg["log_dir"])
    tm = TokenManager(cfg["base_url"], cfg["timeout"])
    hc = HttpClient(cfg["base_url"], timeout=cfg["timeout"], retry=cfg["retry"], token_manager=tm)
    yield hc
    hc.close()


# ---------------------------------------------------------------- 用户与登录态
def _gen_username(prefix: str, size: int = 8) -> str:
    """生成唯一用户名：前缀 + 时间戳十六进制，避免与他人/历史账号冲突。"""
    stamp = f"{int(time.time() * 1000) % 10 ** (size * 2):x}"
    return f"{prefix}{stamp[-size:]}"


def register_user(client: HttpClient, prefix: str = "t") -> dict:
    """注册一个唯一测试账号并返回其凭据（密码随机生成，不入库不落盘）。"""
    username = _gen_username(prefix)
    password = secrets.token_hex(6)
    resp = client.post("/auth/register", auth=False,
                       json={"username": username, "password": password})
    assert resp.status_code == 201, f"注册测试账号失败: {resp.status_code} {resp.text[:200]}"
    logger.info("已注册唯一测试账号 %s", username)
    return {"username": username, "password": password}


@pytest.fixture(scope="session")
def base_user(client):
    """session 级基础用户：只读接口与权限用例共用。"""
    return register_user(client, prefix="base")


@pytest.fixture()
def fresh_user(client):
    """function 级全新用户：钱包、订单等有状态用例的隔离基础。"""
    return register_user(client, prefix="t")


@pytest.fixture()
def second_user(client):
    """function 级第二用户：越权类用例的操作对象。"""
    return register_user(client, prefix="t2")


@pytest.fixture()
def poor_user(client):
    """function 级穷账号：不充值，用于余额不足支付场景。"""
    return register_user(client, prefix="poor")


# ---------------------------------------------------------------- 订单清理
class OrderGuard:
    """记录本用例创建的订单，teardown 时按所有者身份兜底取消。"""

    def __init__(self, client: HttpClient):
        self.client = client
        self.orders = []  # (order_id, owner_user_dict)

    def track(self, order_id, owner):
        self.orders.append((order_id, owner))

    def cancel_all(self):
        for order_id, owner in reversed(self.orders):
            try:
                resp = self.client.post(
                    f"/orders/{order_id}/cancel",
                    username=owner["username"], password=owner["password"],
                )
                if resp.status_code not in (200, 400, 404):
                    logger.warning("清理订单 %s 返回 %s: %s",
                                   order_id, resp.status_code, resp.text[:100])
                else:
                    logger.info("已清理订单 %s（%s）", order_id, resp.status_code)
            except Exception as exc:  # 清理失败不掩盖用例结果，仅记录
                logger.warning("清理订单 %s 异常: %s", order_id, exc)


@pytest.fixture()
def order_guard(client):
    guard = OrderGuard(client)
    yield guard
    guard.cancel_all()


# ---------------------------------------------------------------- 动态数据辅助
def _request(client: HttpClient, user, method, path, **kwargs):
    """按用户身份发请求（user 可为 None 表示匿名）。"""
    if user:
        kwargs["username"] = user["username"]
        kwargs["password"] = user["password"]
    return client.request(method, path, **kwargs)


@pytest.fixture()
def pick_available_seat(client):
    """动态挑选一个场次与其中的一个 available 座位；找不到则 skip。"""

    def _pick(user=None):
        resp = _request(client, user, "GET", "/sessions")
        assert resp.status_code == 200, f"场次列表失败: {resp.text[:200]}"
        sessions = resp.json()["data"]
        for sess in sessions[:10]:
            sid = sess["id"]
            r = _request(client, user, "GET", f"/sessions/{sid}/seats")
            if r.status_code == 200:
                seats = r.json()["data"]
                available = [s for s in seats if s.get("status") == "available"]
                if available:
                    return sess, available[0]
        pytest.skip("当前没有可用座位（共享服务器座位被锁完），跳过本次执行")

    return _pick


@pytest.fixture()
def first_movie_id(client):
    """列表第一个电影 id（动态取值，不写死数据）。"""
    resp = client.get("/movies")
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert items, "电影列表为空"
    return items[0]["id"]


@pytest.fixture()
def first_session_id(client):
    """列表第一个场次 id。"""
    resp = client.get("/sessions")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data, "场次列表为空"
    return data[0]["id"]

