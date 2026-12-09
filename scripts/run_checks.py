import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db import PROJECT_ROOT, connect

CHECKS_DIR = PROJECT_ROOT / "sql" / "checks"


def status(severity, failed_rows):
    if failed_rows == 0:
        return "PASS"
    return "FAIL" if severity == "error" else "WARN"


def run_checks():
    results = []
    with connect() as conn:
        for path in sorted(CHECKS_DIR.glob("*.sql")):
            text = path.read_text(encoding="utf-8")
            rows = sorted(conn.execute(text).fetchall(), key=lambda row: text.find(f"'{row[0]}'"))
            for check_name, severity, failed_rows in rows:
                results.append((path.stem, check_name, severity, int(failed_rows)))
    return results


def to_markdown(results):
    lines = ["| File | Check | Severity | Failed rows | Status |", "|---|---|---|---:|---|"]
    for file, check_name, severity, failed_rows in results:
        lines.append(f"| {file} | {check_name} | {severity} | {failed_rows:,} | {status(severity, failed_rows)} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Run data quality checks from sql/checks.")
    parser.add_argument("--markdown", help="Write the results as a Markdown table to this file")
    args = parser.parse_args()

    results = run_checks()
    width = max(len(r[1]) for r in results)
    for file, check_name, severity, failed_rows in results:
        print(f"{status(severity, failed_rows):<5} {check_name:<{width}} {failed_rows:>10,}")

    if args.markdown:
        Path(args.markdown).write_text(to_markdown(results), encoding="utf-8")

    failures = sum(1 for _, _, severity, failed_rows in results if severity == "error" and failed_rows)
    warnings = sum(1 for _, _, severity, failed_rows in results if severity == "warn" and failed_rows)
    print(f"\n{len(results)} checks: {failures} failed, {warnings} warnings")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
