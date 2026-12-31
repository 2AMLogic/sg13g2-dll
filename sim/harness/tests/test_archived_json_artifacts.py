"""Every gzipped JSON artifact in the result archives still parses.

Text redaction applied to an archive can match the digits of a float and leave
the file unreadable.
"""

import gzip
import json
import unittest
from pathlib import Path

SIM = Path(__file__).resolve().parents[2]


class ArchivedJsonArtifactsTest(unittest.TestCase):
    def test_gzipped_json_artifacts_parse(self):
        paths = sorted(SIM.glob("*/results/**/*.json.gz"))
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(path=str(path.relative_to(SIM))):
                json.loads(gzip.decompress(path.read_bytes()))


if __name__ == "__main__":
    unittest.main()
