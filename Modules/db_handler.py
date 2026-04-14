'''
Author: g2nnyS XianYuPigeon@outlook.com
Date: 2026-04-08 23:15:09
LastEditors: g2nnyS XianYuPigeon@outlook.com
LastEditTime: 2026-04-09 13:09:02
FilePath: /Postsort/Modules/db_handler.py
'''
# -*- coding: UTF-8 -*-

import logging
import re

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from Modules.config_loader import ConfigLoader


def _build_postgres_url(db_config):
    return URL.create(
        drivername="postgresql+psycopg2",
        username=db_config["user"],
        password=db_config["password"],
        host=db_config["host"],
        port=db_config["port"],
        database=db_config["name"],
    )


def _safe_identifier(identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", identifier):
        raise ValueError(f"非法数据库标识符: {identifier}")
    return f'"{identifier}"'


def create_connection_pool(db_config):
    # 使用 SQLAlchemy 创建 PostgreSQL 连接池
    engine = create_engine(
        _build_postgres_url(db_config),
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
        pool_recycle=1800,
        pool_pre_ping=True,
    )
    return engine


def get_connection(engine):
    # 从连接池中获取一个连接
    connection = engine.connect()
    return connection


def create_database_if_not_exists(db_config):
    logging.debug(f"正在检查数据库 {db_config['name']} 是否存在")
    admin_url = URL.create(
        drivername="postgresql+psycopg2",
        username=db_config["user"],
        password=db_config["password"],
        host=db_config["host"],
        port=db_config["port"],
        database="postgres",
    )
    db_name = db_config["name"]
    with create_engine(admin_url, isolation_level="AUTOCOMMIT").connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
            {"db_name": db_name},
        ).scalar()
        if not exists:
            conn.execute(text(f"CREATE DATABASE {_safe_identifier(db_name)}"))


def insert_post(title, description, published, link, tag):
    logging.debug(f"正在插入文章: {link}")
    if not isinstance(tag, str):
        raise TypeError("tag 应该是一个字符串")

    config_loader = ConfigLoader()
    if not config_loader.validate_config():
        raise ValueError("配置文件验证失败")

    config = config_loader.config
    if not isinstance(config, dict) or not config or "database" not in config:
        raise ValueError("配置文件中缺少 database 配置")
    db_config = config.get("database")

    create_database_if_not_exists(db_config)
    engine = create_connection_pool(db_config)

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS posts (
                    title TEXT,
                    description TEXT,
                    published TEXT,
                    link TEXT,
                    tag TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO posts (title, description, published, link, tag)
                VALUES (:title, :description, :published, :link, :tag)
                """
            ),
            {
                "title": title,
                "description": description,
                "published": published,
                "link": link,
                "tag": tag,
            },
        )
