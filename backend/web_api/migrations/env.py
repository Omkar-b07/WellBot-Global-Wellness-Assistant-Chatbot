"""Use the Flask application's connection and include SQLite DDL in the transaction."""
from alembic import context
from flask import current_app

migration = current_app.extensions["migrate"]


def include_object(obj, name, kind, reflected, compare_to):
    # Kept as read-only recovery data, never managed by schema autogeneration.
    return not (kind == "table" and reflected and name.startswith("archive_v1_"))


if context.is_offline_mode():
    raise RuntimeError("This data migration needs a live connection. Run flask db upgrade.")

with migration.db.engine.begin() as connection:
    if connection.dialect.name == "sqlite":
        # sqlite3's legacy mode doesn't start a transaction for ALTER/CREATE TABLE.
        connection.exec_driver_sql("BEGIN IMMEDIATE")
    context.configure(
        connection=connection,
        target_metadata=migration.db.metadata,
        include_object=include_object,
        **migration.configure_args,
    )
    context.run_migrations()
