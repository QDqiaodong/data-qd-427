from contextlib import closing
from multiprocessing import get_context
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from despike import Trace


def premature(path):
    trace = Trace(path)
    with trace.batch():
        trace.append(4, [99])
        trace.finish(5)
        os._exit(31)


def resume(path):
    with closing(Trace(path)) as trace, trace.batch():
        trace.append(0, [10, 11, 900, 10])
    child = get_context('spawn').Process(target=premature, args=(path,))
    child.start()
    child.join(8)
    if child.is_alive():
        child.kill()
        child.join()
        raise TimeoutError('writer stuck')
    if child.exitcode != 31:
        raise RuntimeError(child.exitcode)
    with closing(Trace(path)) as trace:
        before = trace.progress()
        with trace.batch():
            trace.append(4, [11, 12])
            trace.finish(6)
        return before, trace.read()


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        print('recovered progress and corrected trace', resume(Path(folder) / 'sensor.db'))
