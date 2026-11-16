# -*- coding: utf-8 -*-
"""把 M3 真规程 CSV 导入 SQLite。

用法：
    python scripts/import_m3.py                    # 导入到 ./m3.db
    python scripts/import_m3.py sqlite:///./m3.db
    python scripts/import_m3.py --reset sqlite:////data/arbiter.db
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from arbiter.db import create_session_factory, init_db, make_engine  # noqa: E402
from arbiter.m3_import import import_m3_from_csvs  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="导入 M3 真规程 CSV")
    parser.add_argument(
        "database_url",
        nargs="?",
        default=os.environ.get("ARBITER_DATABASE_URL", "sqlite:///./m3.db"),
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="导入前清空 clauses/documents",
    )
    args = parser.parse_args(argv)

    engine = make_engine(args.database_url)
    init_db(engine)
    session = create_session_factory(engine)()
    try:
        counts = import_m3_from_csvs(
            session,
            ROOT / "docs" / "m3-documents.csv",
            ROOT / "docs" / "m3-clauses.csv",
            reset=args.reset,
        )
    finally:
        session.close()
    print(json.dumps(counts, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
