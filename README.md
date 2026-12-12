# Recoverable sensor despiking

`Trace(path)` accepts contiguous signed 16-bit sensor samples into a SQLite WAL database. In `with trace.batch()` call `append(start, values)` with 1–4096 samples. `finish(length)` permanently seals the trace. An escaping error rolls back the batch. Use one connection per client and call `close()` after use.

`read(start)` returns finalized `(position, raw, corrected)` triples. For each complete five-sample window, replace the middle value by the median only when its distance exceeds three times the median absolute deviation, using a deviation floor of one. Windows always use raw input. The first two samples pass through immediately, and the last pending samples pass through at seal. `progress()` returns received count, finalized count and sealed flag. All input is retained.

Python 3.11 standard library with SQLite. The synthetic demo interrupts a child during a premature seal. Reopening yields `(4, 2, 0)` and resuming changes the isolated value 900 to 11 while preserving its raw measurement.

```sh
python3 -B -m unittest -v
python3 -B demo.py
```
