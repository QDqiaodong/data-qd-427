from contextlib import contextmanager
import sqlite3
from statistics import median


class Trace:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        if self.db.execute('PRAGMA journal_mode=WAL').fetchone()[0] != 'wal':
            self.db.close()
            raise ValueError('WAL required')
        self.db.executescript('''
            PRAGMA synchronous=FULL;
            CREATE TABLE IF NOT EXISTS samples(
                position INTEGER PRIMARY KEY, raw INTEGER NOT NULL, corrected INTEGER);
            CREATE TABLE IF NOT EXISTS seal(length INTEGER PRIMARY KEY);
        ''')

    def close(self):
        self.db.close()

    @contextmanager
    def batch(self):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            yield self

    def _check(self, position):
        if not self.db.in_transaction:
            raise RuntimeError('open a batch')
        if self.db.execute('SELECT 1 FROM seal').fetchone():
            raise ValueError('trace sealed')
        expected = self.db.execute('SELECT coalesce(max(position)+1,0) FROM samples').fetchone()[0]
        if type(position) is not int or position != expected:
            raise ValueError('noncontiguous trace')

    def append(self, position, values):
        self._check(position)
        if not isinstance(values, (list, tuple)) or not 1 <= len(values) <= 4096 or any(
                type(value) is not int or not -32768 <= value <= 32767 for value in values):
            raise ValueError('expected a block of signed 16-bit samples')
        history = [row[0] for row in self.db.execute(
            'SELECT raw FROM samples WHERE position>=? ORDER BY position', (position - 4,))]
        for index, value in enumerate(values, position):
            self.db.execute('INSERT INTO samples VALUES (?,?,?)', (index, value, value if index < 2 else None))
            history.append(value)
            if len(history) == 5:
                center = median(history)
                deviation = median(abs(item - center) for item in history)
                raw = history[2]
                corrected = center if abs(raw - center) > 3 * max(1, deviation) else raw
                self.db.execute('UPDATE samples SET corrected=? WHERE position=?', (corrected, index - 2))
                history.pop(0)

    def finish(self, length):
        self._check(length)
        self.db.execute('UPDATE samples SET corrected=raw WHERE corrected IS NULL')
        self.db.execute('INSERT INTO seal VALUES (?)', (length,))

    def read(self, start=0):
        return self.db.execute('''SELECT position,raw,corrected FROM samples
            WHERE position>=? AND corrected IS NOT NULL ORDER BY position''', (start,)).fetchall()

    def progress(self):
        return self.db.execute('''SELECT coalesce(max(position)+1,0), count(corrected),
            EXISTS(SELECT 1 FROM seal) FROM samples''').fetchone()
