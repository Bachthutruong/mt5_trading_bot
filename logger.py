"""
╔══════════════════════════════════════════════════════════════╗
║              MODULE: LOGGER - Hệ thống ghi log              ║
╚══════════════════════════════════════════════════════════════╝
"""

import logging
import os
from logging.handlers import RotatingFileHandler
from config import LOG_CONFIG


def setup_logger(name: str = "MT5Bot") -> logging.Logger:
    """
    Khởi tạo và cấu hình hệ thống logger cho toàn bộ bot.
    
    Args:
        name: Tên của logger
        
    Returns:
        Logger đã được cấu hình
    """
    # Tạo thư mục logs nếu chưa tồn tại
    log_dir = os.path.dirname(LOG_CONFIG["log_file"])
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir)

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, LOG_CONFIG["log_level"]))

    # ── Định dạng log ────────────────────────────────────────────
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)-15s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # ── Handler ghi ra File (với tính năng xoay vòng file) ───────
    file_handler = RotatingFileHandler(
        filename=LOG_CONFIG["log_file"],
        maxBytes=LOG_CONFIG["max_log_size_mb"] * 1024 * 1024,
        backupCount=LOG_CONFIG["backup_count"],
        encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # ── Handler in ra Console ────────────────────────────────────
    if LOG_CONFIG["console_output"]:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    return logger
