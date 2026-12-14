from alembic import context
from sqlalchemy import create_engine, pool

from app.config import DatabaseSettings
from app.models import CatalogBase, IdentityBase, LearningBase

bases = {"identity": IdentityBase, "catalog": CatalogBase, "learning": LearningBase}
metadata = bases[context.config.config_ini_section].metadata
database_url = DatabaseSettings().database_url.get_secret_value()

if context.is_offline_mode():
    context.configure(
        url=database_url,
        target_metadata=metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
