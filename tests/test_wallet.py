# -*- coding: utf-8 -*-
"""钱包与充值用例。
预期值依据：探针 P-30~P-39、充值补充探针（本组实测）+ OpenAPI 契约
（0 < amount <= 10000）。
边界参数化数据来自 config/data/recharge_cases.yaml（中文可读 id）。
"""
import allure
import pytest

from common.read_config import load_yaml_data

RECHARGE_CASES = load_yaml_data("recharge_cases.yaml")


def _balance(client, user):
    resp = client.get("/wallet", username=user["username"], password=user["password"])
    assert resp.status_code == 200, f"查余额失败: {resp.text[:200]}"
    return resp.json()["data"]["balance"]


@allure.feature("钱包与充值")
@allure.story("余额查询")
class TestWalletQuery:

    @allure.title("未登录查钱包：401「Not authenticated」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_wallet_without_token(self, client):
        resp = client.get("/wallet", auth=False)
        assert resp.status_code == 401
        assert resp.json()["msg"] == "Not authenticated"

    @allure.title("新注册用户初始余额为 0")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_initial_balance_zero(self, client, fresh_user):
        assert _balance(client, fresh_user) == 0.0


@allure.feature("钱包与充值")
@allure.story("充值")
class TestRecharge:

    @allure.title("充值成功后余额增加对应金额")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.positive
    def test_recharge_success(self, client, fresh_user):
        before = _balance(client, fresh_user)
        with allure.step("充值 10 元"):
            resp = client.post("/wallet/recharge", json={"amount": 10},
                               username=fresh_user["username"], password=fresh_user["password"])
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        after = _balance(client, fresh_user)
        assert after == pytest.approx(before + 10), f"余额 {before} -> {after}，应增加 10"

    @allure.title("充值边界参数化（YAML 驱动）")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.parametrize(
        "case", [pytest.param(c, id=c["id"]) for c in RECHARGE_CASES]
    )
    def test_recharge_boundaries(self, client, fresh_user, case):
        with allure.step(f"充值 {case['amount']}"):
            resp = client.post("/wallet/recharge", json={"amount": case["amount"]},
                               username=fresh_user["username"], password=fresh_user["password"])
        body = resp.json()
        assert resp.status_code == case["expected_status"], \
            f"HTTP {resp.status_code} != {case['expected_status']}: {resp.text[:200]}"
        assert body["code"] == case["expected_code"], f"业务码 {body['code']}"
        if case["expected_status"] == 200:
            assert _balance(client, fresh_user) == pytest.approx(case["amount"])

    @allure.title("缺少 amount 字段：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_recharge_missing_amount(self, client, fresh_user):
        resp = client.post("/wallet/recharge", json={},
                           username=fresh_user["username"], password=fresh_user["password"])
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("amount 传非数字字符串：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_recharge_nonnumeric_string(self, client, fresh_user):
        resp = client.post("/wallet/recharge", json={"amount": "abc"},
                           username=fresh_user["username"], password=fresh_user["password"])
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("amount 传数字字符串被服务端强转接受（现状记录，见报告 6.4）")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.boundary
    def test_recharge_numeric_string_accepted(self, client, fresh_user):
        resp = client.post("/wallet/recharge", json={"amount": "10"},
                           username=fresh_user["username"], password=fresh_user["password"])
        # 探针 P-37 实测：字符串 "10" 被接受且余额 +10，此处固化现状
        assert resp.status_code == 200, f"HTTP {resp.status_code} {resp.text[:200]}"
        assert resp.json()["code"] == 0
        assert _balance(client, fresh_user) == pytest.approx(10)
