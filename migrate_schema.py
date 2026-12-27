"""Apply additive database schema updates before starting the web server."""
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text

from models import db


def migrate_schema(engine):
    """Create missing tables and add missing nullable model columns."""
    db.metadata.create_all(engine)
    inspector = inspect(engine)
    preparer = engine.dialect.identifier_preparer

    with engine.begin() as connection:
        for table in db.metadata.sorted_tables:
            table_name = table.name
            existing_columns = {
                column["name"] for column in inspector.get_columns(table_name)
            }
            quoted_table = preparer.quote(table_name)

            for column in table.columns:
                if column.name in existing_columns:
                    continue
                if column.primary_key or not column.nullable:
                    raise RuntimeError(
                        f"Cannot safely add required column "
                        f"{table_name}.{column.name} to an existing database."
                    )

                quoted_column = preparer.quote(column.name)
                column_type = column.type.compile(dialect=engine.dialect)
                connection.execute(text(
                    f"ALTER TABLE {quoted_table} ADD COLUMN "
                    f"{quoted_column} {column_type}"
                ))
                print(f"Added database column: {table_name}.{column.name}")

                if table_name == "case" and column.name == "status":
                    connection.execute(text(
                        f"UPDATE {quoted_table} SET {quoted_column} = "
                        "'pending_review' WHERE " f"{quoted_column} IS NULL"
                    ))


if __name__ == "__main__":
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        os.makedirs("instance", exist_ok=True)
        database_url = "sqlite:///instance/dermai.db"

    engine = create_engine(database_url)
    try:
        migrate_schema(engine)
    finally:
        engine.dispose()
