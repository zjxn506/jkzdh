# -*- coding: utf-8 -*-
"""日志与敏感信息脱敏：控制台 + 文件双输出，密码/token/Authorization 一律打码。"""
import logging
import os
import re

MASK_PATTERNS = [
    # "password": "xxx" / password=xxx
    (re.compile(r'(?i)("?password"?\s*[:=]\s*"?)[^",\s]*("?)'), r'\1***\2'),
    # "access_token": "xxx" / access_token=xxx
    (re.compile(r'(?i)("?access_token"?\s*[:=]\s*"?)[^",\s]*("?)'), r'\1***\2'),
    # Authorization: Bearer xxx（头字典或原始头字符串两种形态）
    (re.compile(r'(?i)(authorization"?\s*[:=]\s*"?\s*bearer\s+)[^\s",]+'), r'\1***'),
    (re.compile(r'(?i)(bearer\s+)[A-Za-z0-9\-_.]+'), r'\1***'),
    # FastAPI 422 校验错误会回显提交值（如 {"input":"Abc1234"}），须一并打码
    (re.compile(r'("input"\s*:\s*")[^"]*(")'), r'\1***\2'),
]


def mask(text: str) -> str:
    """对文本中所有敏感字段打码。"""
    if not isinstance(text, str):
        return text
    out = text
    for pattern, repl in MASK_PATTERNS:
        out = pattern.sub(repl, out)
    return out


def setup_logger(name: str = "cineflow", log_dir: str = "logs") -> logging.Logger:
    """创建同时输出到控制台与文件（UTF-8）的 logger。"""
    logger = logging.getLogger(name)
    if logger.handlers:  # 避免重复初始化
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logger.addHandler(console)

    os.makedirs(log_dir, exist_ok=True)
    file_handler = logging.FileHandler(os.path.join(log_dir, "run.log"), encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)
    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger("cineflow")
