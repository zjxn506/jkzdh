# -*- coding: utf-8 -*-
"""场次与影厅用例：列表 / 筛选 / 详情 / 座位图 / 影厅。
预期值依据：探针 P-10~P-13、P-40~P-42（本组实测）。
"""
import allure
import pytest

FEATURE = "场次与影厅"
SEAT_STATUSES = {"available", "locked", "sold"}


@allure.feature(FEATURE)
@allure.story("场次列表")
class TestSessionList:

    @allure.title("场次列表非空且业务码为 0")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.positive
    @pytest.mark.smoke
    def test_list_sessions(self, client):
        resp = client.get("/sessions")
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert isinstance(body["data"], list) and len(body["data"]) > 0

    @allure.title("按 movie_id 筛选：每条结果的 movie_id 都等于筛选值")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_filter_by_movie(self, client):
        all_sessions = client.get("/sessions").json()["data"]
        movie_id = all_sessions[0]["movie_id"]
        resp = client.get("/sessions", params={"movie_id": movie_id})
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert len(body["data"]) > 0, "该电影应有场次数据"
        for sess in body["data"]:
            assert sess["movie_id"] == movie_id


@allure.feature(FEATURE)
@allure.story("场次详情")
class TestSessionDetail:

    @allure.title("详情返回场次信息且 id 匹配")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_detail_success(self, client, first_session_id):
        resp = client.get(f"/sessions/{first_session_id}")
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert body["data"]["id"] == first_session_id
        assert body["data"]["price"] > 0, "票价应大于 0"

    @allure.title("场次不存在：404「场次不存在」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_detail_not_found(self, client):
        resp = client.get("/sessions/99999")
        body = resp.json()
        assert resp.status_code == 404
        assert body["code"] == 404 and body["msg"] == "场次不存在"

    @allure.title("场次 id 非整数：422")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.negative
    def test_detail_nonnumeric(self, client):
        resp = client.get("/sessions/abc")
        assert resp.status_code == 422 and resp.json()["code"] == 422


@allure.feature(FEATURE)
@allure.story("座位图")
class TestSeatMap:

    @allure.title("座位图返回座位且状态取值合法")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_seat_map_success(self, client, first_session_id):
        resp = client.get(f"/sessions/{first_session_id}/seats")
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        seats = body["data"]
        assert isinstance(seats, list) and len(seats) > 0, "座位列表不应为空"
        for seat in seats:
            assert seat.get("seat_no"), "座位应有 seat_no"
            assert seat.get("status") in SEAT_STATUSES, \
                f"非法座位状态: {seat.get('status')}"

    @allure.title("不存在场次的座位图：404")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_seat_map_not_found(self, client):
        resp = client.get("/sessions/99999/seats")
        assert resp.status_code == 404 and resp.json()["code"] == 404

    @allure.title("场次 id 非整数的座位图：422")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.negative
    def test_seat_map_nonnumeric(self, client):
        resp = client.get("/sessions/abc/seats")
        assert resp.status_code == 422 and resp.json()["code"] == 422


@allure.feature(FEATURE)
@allure.story("影厅")
class TestHall:

    @allure.title("影厅列表非空且业务码为 0")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.positive
    def test_halls_list(self, client):
        resp = client.get("/halls")
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert isinstance(body["data"], list) and len(body["data"]) > 0

    @allure.title("影厅无单查接口：GET /halls/{id} 返回 405")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.negative
    def test_hall_detail_method_not_allowed(self, client):
        resp = client.get("/halls/99999")
        assert resp.status_code == 405, f"预期 405，实际 {resp.status_code}"
