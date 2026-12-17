# -*- coding: utf-8 -*-
"""统一请求层：requests.Session + 基地址 + 超时 + 重试 + Token 注入 + 脱敏日志。
用例层不允许直接 import requests，所有 HTTP 出口都走这里。
"""
import json
import time
from typing import Optional

import requests

from common.log_util import get_logger, mask

logger = get_logger()

RETRYABLE = (requests.exceptions.Timeout, requests.exceptions.ConnectionError)


class HttpClient:
    def __init__(
        self,
        base_url: str,
        timeout: int = 10,
        retry: int = 2,
        token_manager=None,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retry = retry
        self.token_manager = token_manager
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "cineflow-auto/1.0"

    def _auth_headers(self, username: str = None, password: str = None):
        """由 TokenManager 自动注入 Authorization 头。"""
        if self.token_manager and username:
            return self.token_manager.headers(username, password)
        return {}

    def request(self, method: str, path: str, *, username: str = None, password: str = None,
                auth: bool = True, **kwargs) -> requests.Response:
        """发请求并返回响应；连接类异常自动重试；请求/响应都记脱敏日志。"""
        url = f"{self.base_url}{path}" if path.startswith("/") else f"{self.base_url}/{path}"
        headers = dict(kwargs.pop("headers", {}) or {})
        if auth and self.token_manager and username:
            headers.update(self.token_manager.headers(username, password))
        kwargs.setdefault("timeout", self.timeout)

        last_exc = None
        for attempt in range(self.retry + 1):
            t0 = time.time()
            log_body = mask(json.dumps(kwargs.get("json", {}), ensure_ascii=False)) if kwargs.get("json") is not None else ""
            try:
                resp = self.session.request(method, url, headers=headers, **kwargs)
                elapsed = round((time.time() - t0) * 1000)
                text = resp.text[:300].replace("\n", " ")
                logger.info(
                    "%s %s -> HTTP %s (%dms) body=%s",
                    method.upper(), path, resp.status_code, elapsed, mask(text),
                )
                return resp
            except RETRYABLE as exc:
                last_exc = exc
                logger.warning("请求失败第 %d 次: %s %s body=%s 原因=%s",
                               attempt + 1, method.upper(), path, log_body, exc)
                time.sleep(0.3 * (attempt + 1))
        raise last_exc

    # ---- 常用动词快捷方法 ----
    def get(self, path: str, **kwargs) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs) -> requests.Response:
        return self.request("PUT", path, **kwargs)

    def patch(self, path: str, **kwargs) -> requests.Response:
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self.request("DELETE", path, **kwargs)

    def close(self):
        self.session.close()
