"""Run against a new temporary database. No existing database is opened."""
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


def read(db):
    return db.execute("SELECT n FROM tally").fetchone()[0]


def run(path, limit):
    wal = path.with_name(path.name + "-wal")
    with closing(sqlite3.connect(path, isolation_level=None)) as writer, \
            closing(sqlite3.connect(path, isolation_level=None)) as reader:
        writer.execute("PRAGMA page_size=4096")
        mode = writer.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if mode != "wal":
            raise RuntimeError("This experiment requires WAL mode")
        writer.execute("PRAGMA wal_autocheckpoint=0")
        result = writer.execute(f"PRAGMA main.journal_size_limit={limit}")
        print("journal_size_limit", result.fetchone()[0])
        writer.execute("CREATE TABLE tally(n INTEGER)")
        writer.execute("INSERT INTO tally VALUES (0)")
        writer.execute("PRAGMA main.wal_checkpoint(TRUNCATE)").fetchone()
        update = "UPDATE tally SET n = n + 1"
        writer.execute(update)
        reader.execute("BEGIN")
        first = read(reader)

        for _ in range(64):
            writer.execute(update)
        print("reader", read(reader), " writer", read(writer))
        assert first == read(reader) == 1 and read(writer) == 65

        def sample(label, mode="PASSIVE"):
            row = writer.execute(f"PRAGMA main.wal_checkpoint({mode})").fetchone()
            size = wal.stat().st_size
            print(f"{label:<13}", *[f"{n:>6}" for n in (*row, size)])
            return row, size

        print("stage           busy    log  ckpt  bytes")
        initial, _ = sample("observe", "NOOP")
        held, before = sample("reader open")
        reader.execute("COMMIT")
        untouched, _ = sample("after commit", "NOOP")
        caught, after = sample("caught up")
        writer.execute(update)
        reused, again = sample("one more", "NOOP")
        end, size = sample("truncate", "TRUNCATE")

        assert initial[2] == 0 and untouched == held
        assert held[0] == 0 and held[1] > held[2] >= 0
        assert caught[1] == caught[2] == held[1]
        assert 0 < reused[1] < caught[1] and reused[2] == 0
        assert before == after > 32768
        assert again == (after if limit == -1 else limit)
        assert end == (0, 0, 0) and size == 0 and read(reader) == 66


if __name__ == "__main__":
    print("Python", sys.version.split()[0], "SQLite", sqlite3.sqlite_version)
    if sqlite3.sqlite_version_info < (3, 51, 0):
        raise SystemExit("NOOP requires SQLite 3.51.0 or newer")
    with closing(sqlite3.connect(":memory:")) as db:
        print("default", db.execute("PRAGMA journal_size_limit").fetchone()[0])
    for limit in (-1, 32768):
        with TemporaryDirectory() as folder:
            run(Path(folder) / "demo.db", limit)
