"""Alembic 迁移环境：目标元数据来自 backend.db.models"""

import sys
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# 让项目根可导入
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db.engine import Base
from backend.db import models  # noqa: F401  确保模型注册
from config import DB_URL

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 默认用 config.DB_URL，未显式设置时使用
if not config.get_main_option("sqlalchemy.url"):
    # 绕过 ConfigParser 的 % 插值（DB_URL 含 %）
    config.attributes["sqlalchemy.url"] = DB_URL

def get_url():
    return config.attributes.get("sqlalchemy.url") or config.get_main_option("sqlalchemy.url")

target_metadata = Base.metadata


def run_migrations_offline():
    url = get_url()
    context.configure(url=url, target_metadata=target_metadata,
                      literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    cfg = config.get_section(config.config_ini_section, {})
    cfg["sqlalchemy.url"] = get_url()
    connectable = engine_from_config(cfg, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
