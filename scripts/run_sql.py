import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db import PROJECT_ROOT, connect


def collect_files(targets):
    files = []
    for target in targets:
        path = Path(target)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        if path.is_dir():
            files.extend(sorted(path.glob("*.sql")))
        elif path.is_file():
            files.append(path)
        else:
            raise SystemExit(f"Not found: {target}")
    return files


def main():
    parser = argparse.ArgumentParser(description="Run SQL files against the project database in order.")
    parser.add_argument("targets", nargs="+", help="SQL files or folders (files in a folder run in name order)")
    args = parser.parse_args()
    with connect() as conn:
        for path in collect_files(args.targets):
            started = time.perf_counter()
            conn.execute(path.read_text(encoding="utf-8"))
            conn.commit()
            print(f"{path.relative_to(PROJECT_ROOT).as_posix():<45} {time.perf_counter() - started:6.1f}s")


if __name__ == "__main__":
    main()
