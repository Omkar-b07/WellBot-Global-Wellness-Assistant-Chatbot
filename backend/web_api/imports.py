"""Transactional imports using the same engine as Flask. No table replacement."""
from collections import Counter
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import click
import sqlalchemy as sa

from models import HealthKnowledge, UserWellnessData, db
from validation import knowledge_values

BASE = Path(__file__).resolve().parent


def csv_rows(path, table):
    expected = ({"intent", "entity", "response_en", "response_hi"} if table is HealthKnowledge.__table__
                else set(table.c.keys()) - {"id"})
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if set(reader.fieldnames or []) != expected or len(reader.fieldnames) != len(expected):
            raise ValueError("Incorrect CSV header.")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Incomplete or extra fields.")
            yield row


def import_knowledge(path):
    table = HealthKnowledge.__table__
    incoming = {}
    for raw in csv_rows(path, table):
        row = knowledge_values(raw)
        key = (row["intent"], row["entity"])
        if key in incoming and incoming[key] != row:
            raise ValueError("Conflicting knowledge entries.")
        incoming[key] = row

    # Never overwrite a response an administrator has edited.
    with db.engine.begin() as conn:
        existing = set(conn.execute(sa.select(table.c.intent, table.c.entity)).tuples())
        additions = [row for key, row in incoming.items() if key not in existing]
        if additions:
            conn.execute(table.insert(), additions)
    return len(additions)


def typed_wellness(row, columns):
    for column in columns:
        value = row[column.name]
        if isinstance(column.type, sa.Integer):
            row[column.name] = int(value)
        elif isinstance(column.type, sa.Numeric):
            number = Decimal(value)
            if not number.is_finite() or abs(number) >= 10**10 or number != number.quantize(Decimal("0.01")):
                raise ValueError("Invalid measurement.")
            row[column.name] = number
        elif isinstance(column.type, sa.Date):
            row[column.name] = date.fromisoformat(value)
    return row


def import_wellness(path):
    table = UserWellnessData.__table__
    columns = [c for c in table.c if c.name != "id"]
    added = 0
    with db.engine.begin() as conn:
        # Compare complete observations with multiplicity, never just user/date.
        existing = Counter(tuple(r) for r in conn.execute(sa.select(*columns)))
        batch = []
        for raw in csv_rows(path, table):
            row = typed_wellness(raw, columns)
            key = tuple(row[c.name] for c in columns)
            if existing[key]:
                existing[key] -= 1
                continue
            batch.append(row)
            added += 1
            if len(batch) == 1000:
                conn.execute(table.insert(), batch)
                batch.clear()
        if batch:
            conn.execute(table.insert(), batch)
    return added


def register_imports(app):
    def run(importer, path):
        try:
            count = importer(path)
        except (OSError, ValueError, InvalidOperation, csv.Error, OverflowError, sa.exc.SQLAlchemyError):
            raise click.ClickException(
                "Import stopped. Check the CSV, constraints and database migrations. No rows committed."
            ) from None
        click.echo(f"Inserted {count} records.")

    @app.cli.command("seed-knowledge")
    @click.option("--file", "path", default=BASE / "health_knowledge.csv", type=click.Path(path_type=Path))
    def seed_knowledge(path):
        """Insert missing bilingual entries without changing existing replies."""
        run(import_knowledge, path)

    @app.cli.command("import-wellness")
    @click.option("--file", "path", default=BASE / "wellness.csv", type=click.Path(path_type=Path))
    def seed_wellness(path):
        """Import missing observations, including repeated user/date combinations."""
        run(import_wellness, path)
