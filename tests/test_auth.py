# -*- coding: utf-8 -*-
"""认证鉴权用例：注册 / 登录 / token 鉴权。
预期值依据：探针 P-15~P-29（本组实测）+ OpenAPI 契约（RegisterRequest 边界）。
"""
import secrets

import allure
import pytest

FEATURE = "认证鉴权"


def _rand(prefix: str, n: int = 8) -> str:
    chars = "abcdefghijklmnopqrstuvwxyz0123456789"
    return prefix + "".join(secrets.choice(chars) for _ in range(n))


# ================================================================ 注册
@allure.feature(FEATURE)
@allure.story("注册")
class TestRegister:

    @allure.title("注册成功：201 且业务码 0，返回用户信息")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.positive
    def test_register_success(self, client):
        username = _rand("reg")
        with allure.step("发送注册请求"):
            resp = client.post("/auth/register", auth=False,
                               json={"username": username, "password": "Abcd1234"})
        assert resp.status_code == 201, f"HTTP {resp.status_code} {resp.text[:200]}"
        body = resp.json()
        assert body["code"] == 0, f"业务码 {body['code']} msg={body['msg']}"
        assert body["data"]["username"] == username
        assert body["data"]["role"] == "user"
        assert body["data"]["balance"] == 0.0

    @allure.title("用户名重复：400「用户名已存在」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_register_duplicate_username(self, client, fresh_user):
        resp = client.post("/auth/register", auth=False,
                           json={"username": fresh_user["username"], "password": "Abcd1234"})
        assert resp.status_code == 400
        body = resp.json()
        assert body["code"] == 400
        assert body["msg"] == "用户名已存在"

    @allure.title("用户名不足 3 位：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.boundary
    def test_register_username_too_short(self, client):
        resp = client.post("/auth/register", auth=False,
                           json={"username": _rand("a", 1), "password": "Abcd1234"})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("用户名 3 位最小边界：注册成功")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.boundary
    def test_register_username_min_boundary(self, client):
        # 3 位随机用户名可能撞上他人历史账号，撞了换一个再试
        for _ in range(5):
            username = _rand("u", 1) + secrets.choice("abcdefghijklmnopqrstuvwxyz")
            if len(username) == 3:
                resp = client.post("/auth/register", auth=False,
                                   json={"username": username, "password": "Abcd1234"})
                if resp.status_code == 400:  # 重名，换一个
                    continue
                break
        assert resp.status_code == 201, f"HTTP {resp.status_code} {resp.text[:200]}"
        assert resp.json()["code"] == 0

    @allure.title("用户名 51 位超过上限：422")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.boundary
    def test_register_username_over_max(self, client):
        username = _rand("u", 50)
        resp = client.post("/auth/register", auth=False,
                           json={"username": username, "password": "Abcd1234"})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("用户名含空格：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_register_username_with_space(self, client):
        resp = client.post("/auth/register", auth=False,
                           json={"username": "a bcd", "password": "Abcd1234"})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("密码不足 8 位：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.boundary
    def test_register_password_too_short(self, client):
        resp = client.post("/auth/register", auth=False,
                           json={"username": _rand("pw"), "password": "Abc1234"})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("密码 8 位最小边界：注册成功")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.boundary
    def test_register_password_min_boundary(self, client):
        username = _rand("pw8")
        resp = client.post("/auth/register", auth=False,
                           json={"username": username, "password": "Abcd1234"})
        assert resp.status_code == 201 and resp.json()["code"] == 0

    @allure.title("缺少 password 字段：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_register_missing_password(self, client):
        resp = client.post("/auth/register", auth=False, json={"username": _rand("mp")})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("缺少 username 字段：422")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_register_missing_username(self, client):
        resp = client.post("/auth/register", auth=False, json={"password": "Abcd1234"})
        assert resp.status_code == 422 and resp.json()["code"] == 422


# ================================================================ 登录
@allure.feature(FEATURE)
@allure.story("登录")
class TestLogin:

    @allure.title("登录成功：200 且返回 access_token")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.positive
    def test_login_success(self, client, fresh_user):
        with allure.step("用注册的账号登录"):
            resp = client.post("/auth/login", auth=False,
                               json={"username": fresh_user["username"],
                                     "password": fresh_user["password"]})
        assert resp.status_code == 200, f"HTTP {resp.status_code} {resp.text[:200]}"
        body = resp.json()
        assert body["code"] == 0
        token = body["data"].get("access_token")
        assert token and len(token) > 100, f"token 异常: {token and len(token)}"

    @allure.title("错误密码登录：401「用户名或密码错误」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_login_wrong_password(self, client, fresh_user):
        resp = client.post("/auth/login", auth=False,
                           json={"username": fresh_user["username"], "password": "Wrong999"})
        assert resp.status_code == 401
        body = resp.json()
        assert body["code"] == 401 and body["msg"] == "用户名或密码错误"

    @allure.title("不存在用户登录：401")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_login_unknown_user(self, client):
        resp = client.post("/auth/login", auth=False,
                           json={"username": _rand("nobody"), "password": "Abcd1234"})
        assert resp.status_code == 401 and resp.json()["code"] == 401

    @allure.title("缺少密码登录：422")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.negative
    def test_login_missing_password(self, client, fresh_user):
        resp = client.post("/auth/login", auth=False,
                           json={"username": fresh_user["username"]})
        assert resp.status_code == 422 and resp.json()["code"] == 422


# ================================================================ 鉴权
@allure.feature(FEATURE)
@allure.story("token 鉴权")
class TestAuthMe:

    @allure.title("无 token 访问 /auth/me：401「Not authenticated」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_me_without_token(self, client):
        resp = client.get("/auth/me", auth=False)
        assert resp.status_code == 401
        body = resp.json()
        assert body["code"] == 401 and body["msg"] == "Not authenticated"

    @allure.title("伪造 token 访问 /auth/me：401「无效或过期的凭证」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.negative
    def test_me_with_forged_token(self, client):
        resp = client.get("/auth/me", auth=False,
                          headers={"Authorization": "Bearer forged.token.value"})
        assert resp.status_code == 401
        body = resp.json()
        assert body["code"] == 401 and body["msg"] == "无效或过期的凭证"

    @allure.title("正确 token 访问 /auth/me：200 且返回本人信息")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_me_with_valid_token(self, client, fresh_user):
        resp = client.get("/auth/me", username=fresh_user["username"],
                          password=fresh_user["password"])
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert body["data"]["username"] == fresh_user["username"]
