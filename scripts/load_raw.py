import csv
import sys
from pathlib import Path

from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db import PROJECT_ROOT, connect, ensure_database

RAW_DIR = PROJECT_ROOT / "data" / "raw"

FILES = {
    "customers": "olist_customers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "product_category_name_translation": "product_category_name_translation.csv",
}


def read_header(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f))


def load_table(conn, table, path):
    columns = read_header(path)
    target = sql.Identifier("raw", table)
    conn.execute(sql.SQL("drop table if exists {}").format(target))
    conn.execute(
        sql.SQL("create table {} ({})").format(
            target,
            sql.SQL(", ").join(sql.SQL("{} text").format(sql.Identifier(c)) for c in columns),
        )
    )
    copy_stmt = sql.SQL("copy {} from stdin with (format csv, header true, encoding 'UTF8')").format(target)
    with conn.cursor() as cur, cur.copy(copy_stmt) as copy, path.open("rb") as f:
        while chunk := f.read(1 << 20):
            copy.write(chunk)
    return conn.execute(sql.SQL("select count(*) from {}").format(target)).fetchone()[0]


def main():
    missing = [name for name in FILES.values() if not (RAW_DIR / name).exists()]
    if missing:
        raise SystemExit(f"Missing files in {RAW_DIR}: {', '.join(missing)}")
    ensure_database()
    with connect() as conn:
        conn.execute("create schema if not exists raw")
        for table, file_name in FILES.items():
            rows = load_table(conn, table, RAW_DIR / file_name)
            print(f"raw.{table:<36} {rows:>10,}")


if __name__ == "__main__":
    main()
