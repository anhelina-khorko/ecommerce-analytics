import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")


def connection_settings(database=None):
    return {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD", ""),
        "dbname": database or os.getenv("PGDATABASE", "olist"),
    }


def connect(database=None, autocommit=False):
    return psycopg.connect(**connection_settings(database), autocommit=autocommit)


def sqlalchemy_url(database=None):
    s = connection_settings(database)
    return f"postgresql+psycopg://{s['user']}:{s['password']}@{s['host']}:{s['port']}/{s['dbname']}"


def ensure_database():
    target = connection_settings()["dbname"]
    with connect("postgres", autocommit=True) as conn:
        exists = conn.execute("select 1 from pg_database where datname = %s", (target,)).fetchone()
        if not exists:
            conn.execute(psycopg.sql.SQL("create database {}").format(psycopg.sql.Identifier(target)))
