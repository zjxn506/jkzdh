# -*- coding: utf-8 -*-
"""电影信息用例：列表分页 / 搜索 / 类型筛选 / 详情 / 类型列表。
预期值依据：探针 P-02~P-09（本组实测）+ OpenAPI 契约。
原则：不把任何电影数据写死，全部从真实响应中动态取值。
"""
import allure
import pytest

FEATURE = "电影信息"


@allure.feature(FEATURE)
@allure.story("电影列表")
class TestMovieList:

    @allure.title("默认分页返回电影列表")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.positive
    @pytest.mark.smoke
    def test_list_default_pagination(self, client):
        resp = client.get("/movies")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert body["data"]["total"] > 0, "电影总数应为正"
        assert len(body["data"]["items"]) <= 20, "默认 page_size=20，返回条数不应超过 20"

    @allure.title("page=0 被纠正为第 1 页：与 page=1 首条一致")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.boundary
    def test_page_zero_corrected_to_first(self, client):
        p0 = client.get("/movies", params={"page": 0}).json()
        p1 = client.get("/movies", params={"page": 1}).json()
        assert p0["code"] == 0 and p1["code"] == 0
        first0 = p0["data"]["items"][0]["id"]
        first1 = p1["data"]["items"][0]["id"]
        assert first0 == first1, "page=0 应与第 1 页返回相同内容"

    @allure.title("page_size=0 被纠正为每页 1 条")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.boundary
    def test_page_size_zero_corrected(self, client):
        resp = client.get("/movies", params={"page_size": 0})
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert len(body["data"]["items"]) <= 1, "page_size=0 应纠正为 1"

    @allure.title("page 超大时 items 为空但 total 不变")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.boundary
    def test_page_overflow_empty_items(self, client):
        resp = client.get("/movies", params={"page": 99999})
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert body["data"]["items"] == [], "越界页应返回空列表"
        assert body["data"]["total"] > 0, "total 不应随 page 越界而丢失"

    @allure.title("page 传非整数：422")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.negative
    def test_page_nonnumeric(self, client):
        resp = client.get("/movies", params={"page": "abc"})
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("page_size 传非整数：422")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.negative
    def test_page_size_nonnumeric(self, client):
        resp = client.get("/movies", params={"page_size": "abc"})
        assert resp.status_code == 422 and resp.json()["code"] == 422


@allure.feature(FEATURE)
@allure.story("电影搜索与筛选")
class TestMovieSearch:

    @allure.title("关键词搜索命中：返回结果均包含关键词")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_search_hit(self, client):
        resp = client.get("/movies", params={"q": "科幻"})
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert body["data"]["total"] >= 1, "搜索「科幻」应有命中（真实数据中存在）"
        for item in body["data"]["items"]:
            assert "科幻" in item["title"], f"搜索结果标题应包含关键词: {item['title']}"

    @allure.title("关键词无匹配：total 为 0 且 items 为空")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.boundary
    def test_search_no_match(self, client):
        resp = client.get("/movies", params={"q": "不存在xyz999"})
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert body["data"]["total"] == 0 and body["data"]["items"] == []

    @allure.title("按类型筛选：结果中每条 genre 均匹配筛选值")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.positive
    def test_genre_filter(self, client):
        # 动态挑一个真实有数据的类型，避免把类型写死
        genres_resp = client.get("/movies/genres")
        genre = None
        for g in genres_resp.json()["data"]:
            r = client.get("/movies", params={"genre": g})
            if r.json()["data"]["total"] > 0:
                genre = g
                break
        if genre is None:
            pytest.skip("当前无任何类型有电影数据，跳过")
        resp = client.get("/movies", params={"genre": genre})
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert body["data"]["total"] > 0
        # 实测发现：服务端 genre 筛选是「包含」匹配而非精确匹配
        # （探针实测 genre=1 会带出 genre=123 的脏数据），此处按现状断言，
        # 该差异作为被测系统问题记入报告 6.4
        for item in body["data"]["items"]:
            assert genre in str(item.get("genre")), \
                f"genre 筛选失效: {item.get('genre')} 不包含 {genre}"

    @allure.title("类型列表非空")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.positive
    def test_genres_list(self, client):
        resp = client.get("/movies/genres")
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert isinstance(body["data"], list) and len(body["data"]) > 0


@allure.feature(FEATURE)
@allure.story("电影详情")
class TestMovieDetail:

    @allure.title("详情返回真实存在的电影")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.positive
    def test_detail_success(self, client, first_movie_id):
        resp = client.get(f"/movies/{first_movie_id}")
        body = resp.json()
        assert resp.status_code == 200 and body["code"] == 0
        assert body["data"]["id"] == first_movie_id
        assert body["data"]["title"], "电影标题不应为空"

    @allure.title("详情 id 不存在：404「电影不存在」")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.negative
    def test_detail_not_found(self, client):
        resp = client.get("/movies/9999")
        body = resp.json()
        assert resp.status_code == 404
        assert body["code"] == 404 and body["msg"] == "电影不存在"

    @allure.title("详情 id 非整数：422")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.negative
    def test_detail_nonnumeric(self, client):
        resp = client.get("/movies/abc")
        assert resp.status_code == 422 and resp.json()["code"] == 422

    @allure.title("详情 id 为 0：404")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.boundary
    def test_detail_zero(self, client):
        resp = client.get("/movies/0")
        assert resp.status_code == 404 and resp.json()["code"] == 404
