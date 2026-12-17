# -*- coding: utf-8 -*-
"""配置读取：YAML 外置配置 + 环境变量覆盖。
分层职责：config 只放会变化的数据，本模块只负责把它读进来，
其余代码不直接碰文件路径，实现「改配置不改代码」。
"""
import os
from functools import lru_cache

import yaml

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_YAML = os.path.join(ROOT_DIR, "config", "env.yaml")
DATA_DIR = os.path.join(ROOT_DIR, "config", "data")


@lru_cache(maxsize=1)
def load_env() -> dict:
    """加载 config/env.yaml（进程内只读一次）。"""
    with open(ENV_YAML, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get(key: str, default=None):
    """按点分路径取配置，如 get('timeout')、get('report_dir')。"""
    node = load_env()
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def base_url() -> str:
    """服务地址：优先环境变量 CINEFLOW_BASE_URL（Jenkins/多环境切换用）。"""
    return os.environ.get("CINEFLOW_BASE_URL") or get("base_url", "")


def load_yaml_data(name: str) -> list:
    """加载 config/data/ 下的参数化数据文件。"""
    path = os.path.join(DATA_DIR, name)
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or []


def test_password() -> str:
    """测试账号密码：从环境变量注入，仓库不存明文（红线 H2）。"""
    return os.environ.get("CINEFLOW_TEST_PASSWORD", "")
