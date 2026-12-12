from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from demo import resume
from despike import Trace


class Signal(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'sensor.db'

    def open_trace(self):
        trace = Trace(self.path)
        self.addCleanup(trace.close)
        return trace

    def test_reopen_after_process_exit(self):
        before, rows = resume(self.path)
        self.assertEqual(before, (4, 2, 0))
        self.assertEqual(rows[2], (2, 900, 11))
        self.assertEqual([row[2] for row in rows], [10, 11, 11, 10, 11, 12])
        self.assertEqual(self.open_trace().progress(), (6, 6, 1))

    def test_window_boundaries(self):
        trace = self.open_trace()
        with trace.batch():
            for index, value in enumerate([0, 0, 3, 0, 0, -4, 0, 0]):
                trace.append(index, [value])
            trace.finish(8)
        self.assertEqual([item[2] for item in trace.read()], [0, 0, 3, 0, 0, 0, 0, 0])

    def test_snapshot_before_finalization(self):
        writer, reader = self.open_trace(), self.open_trace()
        with writer.batch():
            writer.append(0, [7, 7, -300, 7])
        reader.db.execute('BEGIN')
        self.assertEqual(reader.read(2), [])
        with writer.batch():
            writer.append(4, [7])
        self.assertEqual(reader.read(2), [])
        reader.db.commit()
        self.assertEqual(reader.read(2), [(2, -300, 7)])

    def test_gaps_rollback_and_short_trace(self):
        trace = self.open_trace()
        with self.assertRaises(ValueError), trace.batch():
            trace.append(0, [1])
            trace.append(2, [3])
        with trace.batch():
            trace.append(0, [1, 2, 32767])
            trace.finish(3)
        self.assertEqual(trace.read(2), [(2, 32767, 32767)])
        with self.assertRaises(ValueError), trace.batch():
            trace.append(3, [8])
