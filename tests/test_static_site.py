"""公開版の一式。"""

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from railfare.static_site import build
from railfare.web import answer


class StaticSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.site = Path(folder.name) / "site"
        build(cls.site)

    def test_page_loads_the_engine_first(self):
        page = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertLess(page.index('<script src="engine.js?'), page.index("<script>\n"))
        self.assertIn("非公式・学習目的", page)

    def test_ready_made_answers(self):
        for name, address in (("stations.json", "/api/stations"), ("map.json", "/api/map")):
            with self.subTest(name):
                saved = json.loads((self.site / name).read_text(encoding="utf-8"))
                self.assertEqual(saved, json.loads(json.dumps(answer(address)[1])))

    def test_packed_program_gives_the_same_answer(self):
        address = "/api/fares?from=上野&to=宇都宮"
        with tempfile.TemporaryDirectory() as folder:
            with zipfile.ZipFile(self.site / "railfare.zip") as archive:
                archive.extractall(folder)
            code = "import json, sys; from railfare.web import answer; print(json.dumps(answer(sys.argv[1])))"
            done = subprocess.run(
                [sys.executable, "-c", code, address], cwd=folder, capture_output=True, text=True, check=True
            )
        self.assertEqual(json.loads(done.stdout), json.loads(json.dumps(answer(address))))

    def test_same_contents_make_the_same_files(self):
        with tempfile.TemporaryDirectory() as folder:
            build(Path(folder))
            for path in self.site.iterdir():
                self.assertEqual(path.read_bytes(), (Path(folder) / path.name).read_bytes(), path.name)


if __name__ == "__main__":
    unittest.main()
