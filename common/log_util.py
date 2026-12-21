# -*- coding: utf-8 -*-
"""日志与敏感信息脱敏：控制台 + 文件双输出，密码/token/Authorization 一律打码。"""
import logging
import logging.handlers
import os
import re

MASK_PATTERNS = [
    (re.compile(r'(?i)("?password"?\s*[:=]\s*"?)[^",\s]*("?)'), r'\1***\2'),
    (re.compile(r'(?i)("?access_token"?\s*[:=]\s*"?)[^",\s]*("?)'), r'\1***\2'),
    (re.compile(r'(?i)(authorization"?\s*[:=]\s*"?\s*bearer\s+)[^\s",]+'), r'\1***'),
    (re.compile(r'(?i)(bearer\s+)[A-Za-z0-9\-_.]+'), r'\1***'),
    (re.compile(r'("input"\s*:\s*")[^"]*(")'), r'\1***\2'),
]


def mask(text: str) -> str:
    if not isinstance(text, str):
        return text
    out = text
    for pattern, repl in MASK_PATTERNS:
        out = pattern.sub(repl, out)
    return out


class MaskFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = mask(str(record.msg))
        if record.args:
            record.args = tuple(mask(a) for a in record.args)
        return True


def setup_logger(name: str = "cineflow", log_dir: str = "logs") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    mask_filter = MaskFilter()

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    console.addFilter(mask_filter)
    logger.addHandler(console)

    os.makedirs(log_dir, exist_ok=True)
    file_handler = logging.handlers.TimedRotatingFileHandler(
        os.path.join(log_dir, "run.log"),
        when="D",
        interval=1,
        backupCount=7,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    file_handler.addFilter(mask_filter)
    logger.addHandler(file_handler)

    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger("cineflow")
