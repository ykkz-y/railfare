import unittest

from railfare import spec_tables


class SpecTablesTest(unittest.TestCase):
    def test_document_matches_code(self):
        self.assertEqual(
            spec_tables.PATH.read_text(encoding="utf-8"),
            spec_tables.render(),
            "python3 -m railfare.spec_tables で作り直してください",
        )


if __name__ == "__main__":
    unittest.main()
