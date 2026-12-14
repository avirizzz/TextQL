from __future__ import annotations

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

DATA = Path(__file__).resolve().parent
SOURCE = DATA.parent / 'reference' / 'Dirty_Data_Dancing' / 'mega_dataset.sql'
LAB_SECTION = '-- ROUTINE LAB DEMOS'


def load_school(out: Path) -> None:
    sql = SOURCE.read_text(encoding='utf-8').split(LAB_SECTION, 1)[0]
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as staging:
        path = Path(staging) / 'school.sqlite'
        with closing(sqlite3.connect(path)) as conn:
            conn.execute('PRAGMA foreign_keys = ON')
            conn.executescript(sql)
        path.replace(out)


def main() -> None:
    parser = argparse.ArgumentParser(description='Load the SQLite school dataset from the reference dump.')
    parser.add_argument('--out', type=Path, default=DATA / 'school.sqlite')
    load_school(parser.parse_args().out)


if __name__ == '__main__':
    main()
