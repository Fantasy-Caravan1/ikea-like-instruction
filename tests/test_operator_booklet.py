"""Page-boundary regression checks using synthetic figures in a private temp folder."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "ikea-like-instruction" / "scripts"))
from build import build


class OperatorBookletTest(unittest.TestCase):
    def test_legacy_tools_keep_process_settings_at_point_of_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            (job / "fixture.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>', encoding="utf-8")
            step = {"title": "Position the fixture", "source": "Example, row 1",
                    "figure": {"src": "fixture.svg", "geometry": "measured"},
                    "tools": ["ordinary", "press", "jig"]}
            data = {"doc": {"number": "TEST", "title": "Fixture", "revision": "A", "mode": "illustration"},
                    "steps": [step], "tools": [{"id": "ordinary", "name": "Routine driver"},
                                               {"id": "press", "name": "Press", "spec": "20 kPa"},
                                               {"id": "jig", "name": "Alignment jig J7", "source": "Row 1"}]}
            src = job / "input.json"
            src.write_text(json.dumps(data), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build(src, job / "out"), 0)
            booklet = (job / "out" / "TEST-Fixture.html").read_text(encoding="utf-8")
            self.assertNotIn(">Tools<", booklet)
            self.assertNotIn("Routine driver", booklet)
            step_page = booklet.split('<section class="sheet ')[-1]
            self.assertIn("20 kPa", step_page)
            self.assertIn("Alignment jig J7", step_page)
            step["tools"].remove("press")
            src.write_text(json.dumps(data), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertNotEqual(build(src, job / "out"), 0)

    def test_final_page_is_always_an_operation(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            (job / "fixture.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20">'
                '<path d="M2 10h16" stroke="black"/></svg>', encoding="utf-8")
            step = {"title": "Check alignment", "source": "Fixture, requirement 1",
                    "figure": {"src": "fixture.svg", "geometry": "measured"}}
            job_data = {"doc": {"number": "TEST", "title": "Fixture", "revision": "A", "mode": "illustration"},
                        "steps": [step]}
            for state in ("pending approval", "approved", "open item"):
                with self.subTest(state=state):
                    if state == "approved":
                        job_data["signoff"] = {"approved": {"name": "Reviewer", "date": "2000-01-01"}}
                    if state == "open item":
                        job_data["open_items"] = [{"text": "Confirm fixture position", "source": "Fixture, row 2"}]
                        step["inset"] = {"src": "fixture.svg", "caption": "Align edges", "source": "Fixture, detail A"}
                    src = job / "input.json"
                    src.write_text(json.dumps(job_data), encoding="utf-8")
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(build(src, job / "out"), 0)
                    booklet = (job / "out" / "TEST-Fixture.html").read_text(encoding="utf-8")
                    sheets = booklet.split('<section class="sheet ')[1:]
                    self.assertEqual(len(sheets), 3)
                    self.assertIn("Check alignment", sheets[-1])
                    self.assertNotIn("Revision and sign-off", booklet)
                    self.assertNotIn("see page", booklet)
                    self.assertNotIn('class="draftbar"', booklet)
                    self.assertEqual("DRAFT" in sheets[0], state == "open item")
                    self.assertTrue(all("DRAFT" not in page for page in sheets[1:]))
                    if state == "open item":
                        report = (job / "out" / "build-report.txt").read_text(encoding="utf-8")
                        self.assertIn("Confirm fixture position", report)
                        self.assertIn("Fixture, detail A", report)
                        self.assertIn("data:image/svg+xml;base64,", sheets[-1])
                        self.assertIn("<figcaption>Align edges</figcaption>", sheets[-1])


if __name__ == "__main__":
    unittest.main()
