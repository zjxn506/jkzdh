# -*- coding: utf-8 -*-
"""订单链路用例：下单 / 列表 / 支付 / 取消 / 越权。
预期值依据：探针 P-43~P-73（本组实测）。
关键实现：
- 场次、座位、订单号全部从真实响应中动态取值，不写死任何业务数据；
- 所有创建的订单都登记进 order_guard，teardown 兜底取消（避免锁座）；
- 支付链路用全新账号 + 精确充值，保证可重复执行。
"""
import json

import allure
import pytest


def _as_user(client, user, method, path, **kwargs):
    if user:
        kwargs["username"] = user["username"]
        kwargs["password"] = user["password"]
    return client.request(method, path, **kwargs)


def _make_order(client, user, session_id, seat_ids, guard):
    """下单并登记清理；返回响应。"""
    resp = _as_user(client, user, "POST", "/orders",
                    json={"session_id": session_id, "seat_ids": seat_ids})
    if resp.status_code == 201:
        guard.track(resp.json()["data"]["id"], user)
    return resp


@allure.feature("订单链路")
@allure.story("下单")
class TestOrderCreate:

    @allure.title("正常下单：201、status=pending、座位随订单返回")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.positive
    @pytest.mark.smoke
    def test_create_order_success(self, client, fresh_user, order_guard, pick_available_seat):
        session, seat = pick_available_seat(fresh_user)
        with allure.step(f"对场次 {session['id']} 的座位 {seat['seat_no']} 下单"):
            resp = _make_order(client, fresh_user, session["id"], [seat["id"]], order_guard)
        assert resp.status_code == 201, f"HTTP {resp.status_code} {resp.text[:200]}"
        body = resp.json()
        allure.attach(json.dumps(body, ensure_ascii=False, indent=2),
                      name="order_response", attachment_type=allure.attachment_type.JSON)
        assert body["code"] == 0
        assert body["data"]["status"] == "pending"
        # 实测：订单响应的 seats 是座位号字符串数组（如 ["E8"]）
        assert seat["seat_no"] in body["data"]["seats"], "订单应包含所选座位"

    @allure.title("seat_ids 为空数组：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_create_empty_seat_ids(self, client, fresh_user, first_session_id):
        resp = _as_user(client, fresh_user, "POST", "/orders",
                        json={"session_id": first_session_id, "seat_ids": []})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("缺少 seat_ids 字段：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_create_missing_seat_ids(self, client, fresh_user, first_session_id):
        resp = _as_user(client, fresh_user, "POST", "/orders",
                        json={"session_id": first_session_id})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("不存在的场次下单：400「场次不存在或已下架」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_create_nonexistent_session(self, client, fresh_user):
        resp = _as_user(client, fresh_user, "POST", "/orders",
                        json={"session_id": 99999, "seat_ids": [1]})
        body = resp.json()
        assert resp.status_code == 400
        assert body["code"] == 400 and body["msg"] == "场次不存在或已下架"

    @allure.title("场次 id 非整数下单：422")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.negative
    def test_create_nonnumeric_session(self, client, fresh_user):
        resp = _as_user(client, fresh_user, "POST", "/orders",
                        json={"session_id": "abc", "seat_ids": [1]})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("无效座位下单：422「存在无效的座位」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_create_invalid_seat(self, client, fresh_user, first_session_id):
        resp = _as_user(client, fresh_user, "POST", "/orders",
                        json={"session_id": first_session_id, "seat_ids": [999999]})
        body = resp.json()
        assert resp.status_code == 422 and body["msg"] == "存在无效的座位（不属于该场次或重复）"

    @allure.title("未登录下单：401「Not authenticated」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_create_without_token(self, client, first_session_id):
        resp = _as_user(client, None, "POST", "/orders",
                        json={"session_id": first_session_id, "seat_ids": [1]})
        assert resp.status_code == 401 and resp.json()["msg"] == "Not authenticated"


@allure.feature("订单链路")
@allure.story("订单列表")
class TestOrderList:

    @allure.title("下单后我的订单列表包含该订单")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_my_orders_contains_new_order(self, client, fresh_user, order_guard,
                                          pick_available_seat):
        session, seat = pick_available_seat(fresh_user)
        resp = _make_order(client, fresh_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        with allure.step("查询我的订单列表"):
            r = _as_user(client, fresh_user, "GET", "/orders")
        assert r.status_code == 200 and r.json()["code"] == 0
        my_ids = [o["id"] for o in r.json()["data"]]
        assert order_id in my_ids, f"订单 {order_id} 不在我的订单列表中"


@allure.feature("订单链路")
@allure.story("取消订单")
class TestOrderCancel:

    @allure.title("取消订单：200、status=cancelled、座位释放回 available")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_cancel_releases_seat(self, client, fresh_user, order_guard, pick_available_seat):
        session, seat = pick_available_seat(fresh_user)
        resp = _make_order(client, fresh_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        with allure.step(f"取消订单 {order_id}"):
            r = _as_user(client, fresh_user, "POST", f"/orders/{order_id}/cancel")
        assert r.status_code == 200, f"HTTP {r.status_code} {r.text[:200]}"
        body = r.json()
        assert body["code"] == 0 and body["data"]["status"] == "cancelled"
        with allure.step("复查座位图确认座位已释放"):
            seats = _as_user(client, fresh_user, "GET",
                             f"/sessions/{session['id']}/seats").json()["data"]
        target = next((s for s in seats if s["id"] == seat["id"]), None)
        assert target is not None and target["status"] == "available", \
            f"座位 {seat['seat_no']} 应释放回 available，实际 {target and target['status']}"

    @allure.title("重复取消：400「订单已取消」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_cancel_twice(self, client, fresh_user, order_guard, pick_available_seat):
        session, seat = pick_available_seat(fresh_user)
        resp = _make_order(client, fresh_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        _as_user(client, fresh_user, "POST", f"/orders/{order_id}/cancel")
        r = _as_user(client, fresh_user, "POST", f"/orders/{order_id}/cancel")
        body = r.json()
        assert r.status_code == 400 and body["code"] == 400 and body["msg"] == "订单已取消"

    @allure.title("取消不存在的订单：404「订单不存在」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_cancel_nonexistent(self, client, fresh_user):
        resp = _as_user(client, fresh_user, "POST", "/orders/99999/cancel")
        body = resp.json()
        assert resp.status_code == 404 and body["msg"] == "订单不存在"


@allure.feature("订单链路")
@allure.story("支付")
class TestOrderPay:

    @allure.title("余额不足支付：400「余额不足」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_pay_insufficient_balance(self, client, poor_user, order_guard,
                                      pick_available_seat):
        session, seat = pick_available_seat(poor_user)
        resp = _make_order(client, poor_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        with allure.step("余额为 0 时支付"):
            r = _as_user(client, poor_user, "POST", f"/orders/{order_id}/pay")
        body = r.json()
        assert r.status_code == 400 and body["code"] == 400
        assert "余额不足" in body["msg"]

    @allure.title("支付成功：200、status=paid（充值→下单→支付全链路）")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.positive
    @pytest.mark.smoke
    def test_pay_success(self, client, fresh_user, order_guard, pick_available_seat):
        session, seat = pick_available_seat(fresh_user)
        price = session["price"]
        with allure.step(f"充值 {price + 10} 元"):
            r = _as_user(client, fresh_user, "POST", "/wallet/recharge",
                         json={"amount": price + 10})
            assert r.status_code == 200 and r.json()["code"] == 0
        with allure.step("下单"):
            resp = _make_order(client, fresh_user, session["id"], [seat["id"]], order_guard)
            order_id = resp.json()["data"]["id"]
        with allure.step(f"支付订单 {order_id}"):
            r = _as_user(client, fresh_user, "POST", f"/orders/{order_id}/pay")
        assert r.status_code == 200, f"HTTP {r.status_code} {r.text[:200]}"
        body = r.json()
        allure.attach(json.dumps(body, ensure_ascii=False, indent=2),
                      name="pay_response", attachment_type=allure.attachment_type.JSON)
        assert body["code"] == 0 and body["data"]["status"] == "paid"

    @allure.title("重复支付：400「订单已支付」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_pay_twice(self, client, fresh_user, order_guard, pick_available_seat):
        session, seat = pick_available_seat(fresh_user)
        _as_user(client, fresh_user, "POST", "/wallet/recharge",
                 json={"amount": session["price"] + 10})
        resp = _make_order(client, fresh_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        _as_user(client, fresh_user, "POST", f"/orders/{order_id}/pay")
        r = _as_user(client, fresh_user, "POST", f"/orders/{order_id}/pay")
        body = r.json()
        assert r.status_code == 400 and body["code"] == 400 and body["msg"] == "订单已支付"

    @allure.title("已取消订单再支付：400「订单已取消，无法支付」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_pay_cancelled_order(self, client, fresh_user, order_guard, pick_available_seat):
        session, seat = pick_available_seat(fresh_user)
        _as_user(client, fresh_user, "POST", "/wallet/recharge",
                 json={"amount": session["price"] + 10})
        resp = _make_order(client, fresh_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        _as_user(client, fresh_user, "POST", f"/orders/{order_id}/cancel")
        r = _as_user(client, fresh_user, "POST", f"/orders/{order_id}/pay")
        body = r.json()
        assert r.status_code == 400 and body["msg"] == "订单已取消，无法支付"

    @allure.title("支付不存在的订单：404「订单不存在」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_pay_nonexistent(self, client, fresh_user):
        resp = _as_user(client, fresh_user, "POST", "/orders/99999/pay")
        body = resp.json()
        assert resp.status_code == 404 and body["msg"] == "订单不存在"

    @allure.title("未登录支付：401")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_pay_without_token(self, client):
        resp = _as_user(client, None, "POST", "/orders/1/pay")
        assert resp.status_code == 401 and resp.json()["msg"] == "Not authenticated"

    @allure.title("支付后订单可正常取消（座位释放，支持重复执行）")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.positive
    def test_cancel_after_pay(self, client, fresh_user, order_guard, pick_available_seat):
        session, seat = pick_available_seat(fresh_user)
        _as_user(client, fresh_user, "POST", "/wallet/recharge",
                 json={"amount": session["price"] + 10})
        resp = _make_order(client, fresh_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        _as_user(client, fresh_user, "POST", f"/orders/{order_id}/pay")
        r = _as_user(client, fresh_user, "POST", f"/orders/{order_id}/cancel")
        assert r.status_code == 200 and r.json()["data"]["status"] == "cancelled"


@allure.feature("订单链路")
@allure.story("越权访问")
class TestOrderAuthz:

    @allure.title("支付他人订单：403「无权操作他人订单」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_pay_others_order(self, client, fresh_user, second_user, order_guard,
                              pick_available_seat):
        session, seat = pick_available_seat(second_user)
        resp = _make_order(client, second_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        with allure.step(f"{fresh_user['username']} 尝试支付 {second_user['username']} 的订单"):
            r = _as_user(client, fresh_user, "POST", f"/orders/{order_id}/pay")
        body = r.json()
        assert r.status_code == 403 and body["code"] == 403 and body["msg"] == "无权操作他人订单"

    @allure.title("取消他人订单：403「无权操作他人订单」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_cancel_others_order(self, client, fresh_user, second_user, order_guard,
                                 pick_available_seat):
        session, seat = pick_available_seat(second_user)
        resp = _make_order(client, second_user, session["id"], [seat["id"]], order_guard)
        order_id = resp.json()["data"]["id"]
        r = _as_user(client, fresh_user, "POST", f"/orders/{order_id}/cancel")
        body = r.json()
        assert r.status_code == 403 and body["code"] == 403 and body["msg"] == "无权操作他人订单"
