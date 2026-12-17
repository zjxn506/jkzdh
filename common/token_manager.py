# -*- coding: utf-8 -*-
"""Token 获取与注入：登录一次、缓存复用；用例里永不出现明文 token。"""
import threading

import requests

from common.log_util import get_logger

logger = get_logger()


class TokenManager:
    """按用户名缓存 token；headers() 直接给出可用的认证头。"""

    def __init__(self, base_url: str, timeout: int = 10):
        self.base_url = base_url
        self.timeout = timeout
        self._tokens: dict = {}
        self._lock = threading.Lock()

    def get_token(self, username: str, password: str) -> str:
        """登录并返回 access_token（同一用户只登录一次）。"""
        with self._lock:
            if username in self._tokens:
                return self._tokens[username]
            url = f"{self.base_url}/auth/login"
            resp = requests.post(
                url,
                json={"username": username, "password": password},
                timeout=self.timeout,
            )
            if resp.status_code != 200:
                raise RuntimeError(f"登录失败: HTTP {resp.status_code} {resp.text[:200]}")
            token = resp.json().get("data", {}).get("access_token")
            if not token:
                raise RuntimeError("登录响应中未找到 access_token")
            self._tokens[username] = token
            logger.info("已获取 %s 的 token（长度 %d）", username, len(token))
            return token

    def headers(self, username: str, password: str) -> dict:
        """返回带 Authorization 的请求头。"""
        token = self.get_token(username, password)
        return {"Authorization": f"Bearer {token}"}

    def clear(self, username: str = None):
        if username:
            self._tokens.pop(username, None)
        else:
            self._tokens.clear()
