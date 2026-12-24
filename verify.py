"""Reconstruct data independently and compare database, workbook and static files."""

from pipeline import DB, SITE, study, save, render, closing, sqlite3, Path
import tempfile, sys
from openpyxl import load_workbook


def cells(path):
    book = load_workbook(path, read_only=True)
    try:
        return {s.title: list(s.values) for s in book}
    finally:
        book.close()


def verify(site):
    data = study()
    with closing(sqlite3.connect(":memory:")) as db:
        save(db, data)
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as conn:
        assert conn.execute("pragma integrity_check").fetchone() == ("ok",)
        for k, rows in data.items():
            if k != "reconciliation":
                assert conn.execute(
                    'select * from "' + k + '" order by rowid'
                ).fetchall() == [tuple(r.values()) for r in rows], k
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        render(data, folder)
        assert {f.name for f in site.iterdir()} == {f.name for f in folder.iterdir()}
        for f in folder.iterdir():
            if f.suffix == ".xlsx":
                assert cells(f) == cells(site / f.name)
            else:
                assert f.read_bytes() == (site / f.name).read_bytes(), f.name
    print("Verified SQLite, workbook cells, CSV and dashboard.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else SITE)
