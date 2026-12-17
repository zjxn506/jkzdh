# -*- coding: utf-8 -*-
"""权限边界用例：普通用户访问管理端写接口一律 403，未登录先 401。
预期值依据：探针 P-74~P-88（本组实测）。
参数化矩阵来自 config/data/permission_matrix.yaml（中文可读 id）。
"""
import allure
import pytest

from common.read_config import load_yaml_data

PERMISSION_MATRIX = load_yaml_data("permission_matrix.yaml")


@allure.feature("权限边界")
@allure.story("普通用户越权访问管理接口")
class TestPermission:

    @allure.title("普通用户调用管理接口被拒绝：403「需要管理员权限」")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.permission
    @pytest.mark.parametrize(
        "case", [pytest.param(c, id=c["id"]) for c in PERMISSION_MATRIX]
    )
    def test_normal_user_forbidden(self, client, base_user, case):
        kwargs = {}
        if case.get("body"):
            kwargs["json"] = case["body"]
        with allure.step(f"{case['method']} {case['path']}"):
            resp = client.request(case["method"], case["path"],
                                  username=base_user["username"],
                                  password=base_user["password"], **kwargs)
        body = resp.json()
        assert resp.status_code == 403, \
            f"预期 403，实际 HTTP {resp.status_code}: {resp.text[:200]}"
        assert body["code"] == 403
        assert body["msg"] == "需要管理员权限"

    @allure.title("未登录调用管理接口：401「Not authenticated」（先鉴权后授权）")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.permission
    @pytest.mark.negative
    def test_anonymous_admin_call(self, client):
        resp = client.post("/movies", auth=False, json={"title": "越权测试电影"})
        assert resp.status_code == 401 and resp.json()["msg"] == "Not authenticated"
