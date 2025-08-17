from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
import os
import sys
import logging

# Add the project root to the Python path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from config.database import Base, db_manager
from config.settings import settings

# Import all models to ensure they're registered with SQLAlchemy
from backend.models import (
    Order, OrderItem, OrderStatus, OrderDocument,
    Vendor, VendorContact, VendorProduct,
    Client, ClientContact, ClientHistory,
    Product, ProductCategory, HSCode,
    Document, DocumentType
)

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

logger = logging.getLogger('alembic.env')

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata

def get_url():
    """Get database URL from settings"""
    return settings.database_url

def include_object(object, name, type_, reflected, compare_to):
    """
    Should we include this object in the migration?
    This function allows us to skip certain tables or objects.
    """
    # Skip tables that shouldn't be managed by Alembic
    if type_ == "table" and name in ["alembic_version"]:
        return False
    return True

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.
    """
    # Override the sqlalchemy.url in the alembic configuration
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_url()
    
    # Use NullPool for migrations to avoid connection issues
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
            compare_type=True,
            compare_server_default=True,
            # Enable batch mode for SQLite compatibility
            render_as_batch=True,
        )

        with context.begin_transaction():
            try:
                context.run_migrations()
                logger.info("Migration completed successfully")
            except Exception as e:
                logger.error(f"Migration failed: {e}")
                raise

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()