import os
import re
import pandas as pd

from sqlalchemy import create_engine, inspect, text
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv(
    "SQLITE_DB_PATH",
    "data/deliveryiq.db"
)

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}")

CSV_FILES = [
    "orders.csv",
    "deliveries.csv",
    "cancellations.csv",
    "couriers.csv",
    "merchants.csv",
    "customers.csv",
    "city_performance.csv",
    "customer_feedback.csv"
]


def load_data():

    for file in CSV_FILES:

        path = f"data/raw/{file}"

        if os.path.exists(path):

            df = pd.read_csv(path)

            table_name = file.replace(".csv", "")

            df.columns = [
                col.strip().lower().replace(" ", "_")
                for col in df.columns
            ]

            df.to_sql(
                table_name,
                engine,
                if_exists="replace",
                index=False
            )

            print(f"Loaded {file}: {len(df)} rows")

        else:
            print(f"Missing file: {file}")


def get_schema():

    inspector = inspect(engine)

    schema = []

    for table in inspector.get_table_names():

        columns = inspector.get_columns(table)

        column_names = [
            f"{c['name']} ({c['type']})"
            for c in columns
        ]

        schema.append(
            f"{table}: {', '.join(column_names)}"
        )

    return "\n".join(schema)


def execute_sql(query):

    query = query.strip().rstrip(";")

    if ";" in query:
        raise ValueError("Only one SQL statement is allowed")

    if not re.match(r"^(SELECT|WITH)\b", query, re.I):
        raise ValueError("Only SELECT queries are permitted")

    forbidden = (
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|"
        r"REPLACE|PRAGMA|ATTACH|DETACH|VACUUM)\b"
    )

    if re.search(forbidden, query, re.I):
        raise ValueError("Prohibited SQL operation")

    with engine.connect() as conn:

        conn.exec_driver_sql("PRAGMA query_only = ON")

        result = conn.execute(text(query))

        columns = result.keys()

        rows = result.fetchmany(500)

        return [
            dict(zip(columns, row))
            for row in rows
        ]