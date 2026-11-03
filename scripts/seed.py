# -*- coding: utf-8 -*-
"""建库并灌入 M1 演示数据。

用法：
    python scripts/seed.py
    python scripts/seed.py sqlite:///./demo.db
    ARBITER_DATABASE_URL=sqlite:///./demo.db python scripts/seed.py
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from arbiter.db import create_session_factory, init_db, make_engine  # noqa: E402
from arbiter.seed_data import seed  # noqa: E402


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
        "ARBITER_DATABASE_URL", "sqlite:///./arbiter.db"
    )
    engine = make_engine(url)
    init_db(engine)
    session = create_session_factory(engine)()
    try:
        ids = seed(session)
    finally:
        session.close()
    print("seeded clauses: %s" % ", ".join(ids))


if __name__ == "__main__":
    main()
