"""Check that a decision number identifies one indexed record."""

import re
import unittest
from pathlib import Path


SPEC = Path(__file__).resolve().parents[2] / "spec"


class DecisionIndexTests(unittest.TestCase):
    def test_each_decision_has_a_unique_number_and_index_entry(self):
        records = sorted((SPEC / "decisions").glob("[0-9][0-9][0-9][0-9]-*.md"))
        by_number = {}
        for record in records:
            number = record.name.split("-", 1)[0]
            by_number.setdefault(number, []).append(record.name)
        duplicates = {number: names for number, names in by_number.items() if len(names) > 1}
        self.assertEqual(duplicates, {})

        index = (SPEC / "README.md").read_text()
        links = re.findall(r"\]\(decisions/([^()\n]+\.md)\)", index)
        self.assertCountEqual(links, [record.name for record in records])
