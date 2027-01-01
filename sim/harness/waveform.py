"""Linear interpolation on the solver samples of an ASCII ngspice transient."""

from bisect import bisect_left


def read_waveform(stream, vectors=None):
    """Read selected vectors of an ASCII ngspice raw file from a binary stream."""
    names = []
    points = None
    for line in stream:
        if line.startswith(b"Values:"):
            break
        if line.startswith(b"No. Points:"):
            points = int(line.split(b":", 1)[1])
        fields = line.split()
        if len(fields) == 3 and fields[0].isdigit():
            names.append(fields[1].decode())
    else:
        raise ValueError("missing waveform values")

    if not names or len(set(names)) != len(names) or (vectors and not set(vectors).issubset(names)):
        raise ValueError("missing or duplicate waveform vectors")
    values = {name: [] for name in names if vectors is None or name in vectors}
    columns = [values.get(name) for name in names]
    tokens = (word for line in stream for word in line.split())
    count = 0
    for ordinal in tokens:
        if int(ordinal) != count:
            raise ValueError("missing waveform sample")
        for column in columns:
            value = next(tokens, None)
            if value is None:
                raise ValueError("incomplete waveform vectors")
            if column is not None:
                column.append(float(value))
        count += 1
    if points is not None and count != points:
        raise ValueError("incomplete waveform")
    return values


def crossings(t, v, level, rising=True):
    out = []
    for i in range(1, len(v)):
        a, b = v[i - 1], v[i]
        if (a < level <= b) if rising else (a >= level > b):
            out.append(t[i - 1] + (level - a) / (b - a) * (t[i] - t[i - 1]))
    return out


def sample(t, wave, when):
    if when < t[0] or when > t[-1]:
        raise ValueError("sample outside the saved waveform")
    i = bisect_left(t, when)
    if t[i] == when:
        return wave[i]
    return wave[i - 1] + (wave[i] - wave[i - 1]) * (when - t[i - 1]) / (t[i] - t[i - 1])
