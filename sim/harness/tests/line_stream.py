"""A waveform that can only be read line by line, shared by the reducer tests.

`lines_only(path)` patches `Path.open` and `Path.read_bytes` for one block, for
`test_rest_probe.py`, `test_rest_summary.py` and `test_endpoint_trace.py`.
Inside it `path` opens as a stream that yields its binary lines unchanged and
fails the test on any bulk read, so a reducer that buffers the whole capture
cannot pass. `fail_after` makes the read fail with EIO after that many lines.
The block's value lists the mode of every open of `path`, which stays empty if
the capture is reached some other way. Every other path opens as usual. The
name carries no `test_` prefix so discovery does not collect it.
"""
import errno
from contextlib import contextmanager
from pathlib import Path
from unittest import mock


class LineStream:
    def __init__(self, stream, fail_after):
        self._stream, self._left = stream, fail_after

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self._stream.close()

    def __iter__(self):
        return self

    def __next__(self):
        if self._left is not None:
            if not self._left:
                raise OSError(errno.EIO, "Input/output error")
            self._left -= 1
        return next(self._stream)

    def _bulk(self, *args):
        raise AssertionError("the waveform was not read line by line")

    read = read1 = readall = readinto = readlines = _bulk


@contextmanager
def lines_only(path, fail_after=None):
    opened = []
    open_path, read_path = Path.open, Path.read_bytes

    def open_(file, mode="r", *args, **kwargs):
        stream = open_path(file, mode, *args, **kwargs)
        if file != path:
            return stream
        opened.append(mode)
        return LineStream(stream, fail_after)

    def read_bytes(file):
        if file == path:
            raise AssertionError("the waveform was read whole")
        return read_path(file)

    with (
        mock.patch.object(Path, "open", open_),
        mock.patch.object(Path, "read_bytes", read_bytes),
    ):
        yield opened
