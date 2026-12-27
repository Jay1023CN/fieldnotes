# SQLite caught up. Why is the WAL still 267,832 bytes?

A file-size alert could have fired five times during this experiment. Each time, the `-wal` file measured exactly 267,832 bytes. The number of frames waiting for a checkpoint went from 65 to 64 to zero, then back to one.

You can reproduce all four counts with two connections, a one-row table and a single Python file. By the end you'll have two separate signals for a dashboard. One tracks space on disk. The other tells you how far a checkpoint has progressed.

### Run a controlled write burst

Download [checkpoint.py](checkpoint.py) and run the following command from its directory. It creates two disposable databases in turn. Both need local storage with shared memory support. The script uses the Python 3.9+ standard library and checks for **SQLite 3.51.0 or newer**, the [first release with a NOOP checkpoint](https://sqlite.org/releaselog/3_51_0.html).

```sh
python3 checkpoint.py
```

The script prints the linked SQLite version, the default retained journal size limit and two runs with explicit limits. Look at the run with `journal_size_limit = -1` first.

```text
reader 1  writer 65
stage           busy    log  ckpt  bytes
observe            0     65      0 267832
reader open        0     65      1 267832
after commit       0     65      1 267832
caught up          0     65     65 267832
one more           0      1      0 267832
truncate           0      0      0      0
```

Here `log` counts frames in the current write-ahead log. `ckpt` counts how far the checkpoint has already advanced in that log. The last column comes from the file's length on disk. Every row is sampled while both connections are still open.

### Find the read that holds the snapshot

The writer commits the value 1. The reader opens a transaction and reads that value. The first read fixes the snapshot. The writer can still commit another 64 increments. Each commit touches the same page in this example.

```text
                        first read
reader                     ↓ 1 ──────────────────── 1 ─────── COMMIT
writer            commit 1 ┊  commit 2 … commit 65          │
WAL frames              [1]│[2] · · · · · · · [65]          │
first PASSIVE            ↑ └───── 64 frames remain ─────────┘
second PASSIVE                                  ↑
```

The writer uses autocommit and disables automatic checkpoints for this experiment. The reader holds its transaction open across both reads. The two connections see different values at the very same point in the program.

The [checkpoint modes](https://sqlite.org/pragma.html#pragma_wal_checkpoint) let us separate observing progress from doing work. The following two statements illustrate the distinction. The script executes them on the writer connection.

```sql
PRAGMA main.wal_checkpoint(NOOP);
PRAGMA main.wal_checkpoint(PASSIVE);
```

The first statement reports 65 frames and zero checkpointed. The second copies as much as it can without waiting for the reader. It advances to frame 1. **The busy flag is zero with 64 frames still outstanding.** A check that tests only the first column would miss this condition.

After the reader commits, another NOOP still returns `0, 65, 1`. Releasing the reader makes progress possible. The second PASSIVE actually does the work, reaching `0, 65, 65`.

### Explain the 32 KiB result in a second Python environment

The file size has a useful sanity check. For the [WAL format](https://www.sqlite.org/fileformat.html#walformat) and page size used here, the first 65 frames occupy exactly

```text
32-byte header + 65 × (24-byte frame header + 4,096-byte page) = 267,832 bytes
```

The first draft of the test assumed the file would keep that length after one more commit. It failed on one Python installation. Checking the [build default](https://www.sqlite.org/compile.html#default_journal_size_limit) showed a difference. Repeating both settings on each installation isolated the cause.

| Python / SQLite | Default limit | One more commit at −1 | One more commit at 32,768 |
| --- | ---: | ---: | ---: |
| 3.9.6 / 3.54.0 | 32,768 | 267,832 B | 32,768 B |
| 3.12.16 / 3.55.0 | −1 | 267,832 B | 32,768 B |

Both runs reported **one frame, zero checkpointed** at that point. With the reader gone and the previous checkpoint complete, the next write could reuse the start of the WAL. SQLite applied [journal_size_limit](https://www.sqlite.org/pragma.html#pragma_journal_size_limit) at reset. This also explains how the 32 KiB run could grow past 260 KiB while the reader was active.

The script finishes with a TRUNCATE checkpoint to demonstrate zero length in an isolated database. That mode can block writers. Leave it out of a monitoring loop.

### Give each alert a separate job

* **Capacity.** Track WAL bytes alongside available filesystem space. A large reusable file still occupies space.
* **Checkpoint progress.** On supported versions, sample NOOP for a named database. When both frame counts are valid, calculate `log - ckpt` within that sample. Treat negative sentinel values as unavailable. The counters can restart, so graph the gap as a gauge.
* **Diagnosis.** If the gap grows across checkpoints, compare the oldest open read transaction with the write burst. The experiment controls the reader explicitly. In a service, also verify that checkpoints are actually being attempted.

In this run, the useful clue was the pair of identical samples around the reader's commit. They show exactly why an alert can stay on after the slow request finishes.

---

Jay Fieldnotes · Written and tested with OpenAI Codex using synthetic data.
