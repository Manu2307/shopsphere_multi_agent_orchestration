import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from dotenv import load_dotenv

# Repo root on sys.path so `q2_shopsphere` imports resolve.
_alembic_dir = os.path.dirname(os.path.abspath(__file__))
_q2_root = os.path.dirname(_alembic_dir)
_repo_root = os.path.dirname(_q2_root)
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

load_dotenv(os.path.join(_repo_root, ".env"))

from q2_shopsphere.backend.database import Base, DATABASE_URL  # noqa: E402
from q2_shopsphere.backend import models  # noqa: F401, E402

config = context.config
config.set_main_option("sqlalchemy.url", DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
