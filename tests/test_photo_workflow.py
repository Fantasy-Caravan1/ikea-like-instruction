"""Photo lineage, symbolic figures and colour-evidence checks with synthetic inputs."""
import base64
import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageCms

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "ikea-like-instruction" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from build import build
from prep_photo import op_background


class PhotoWorkflowTest(unittest.TestCase):
    def test_background_strength_and_colour_evidence(self):
        rng = np.random.default_rng(4)
        pixels = rng.integers(0, 256, (60, 80, 3), dtype=np.uint8)
        mask = np.zeros(pixels.shape[:2], dtype=np.uint8)
        mask[10:40, 20:50] = 255
        for mode in ("fade", "grey", "blur"):
            with self.subTest(mode=mode):
                np.testing.assert_array_equal(op_background(pixels, mask, mode, 0), pixels)
                soft = op_background(pixels, mask, mode, 0.2)
                np.testing.assert_array_equal(soft[mask > 0], pixels[mask > 0])
                self.assertLessEqual(np.abs(soft.astype(int) - pixels).max(), 51)

        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            src, out = job / "raw.png", job / "detail.png"
            profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
            Image.fromarray(pixels).save(src, icc_profile=profile)
            cmd = [sys.executable, str(SCRIPTS / "prep_photo.py"), str(src), str(out),
                   "--preserve-color", "--crop", "5,5,60,50", "--subject", "15,5,30,30",
                   "--background", "fade", "--strength", "0.2"]
            subprocess.run(cmd, check=True, capture_output=True)
            with Image.open(out) as im:
                self.assertEqual(im.info["icc_profile"], profile)
                np.testing.assert_array_equal(np.asarray(im)[5:35, 15:45], pixels[10:40, 20:50])
            self.assertTrue(Path(str(out) + ".mask.png").is_file())
            self.assertNotEqual(subprocess.run(cmd + ["--auto-level"], capture_output=True).returncode, 0)

    def test_original_photo_across_parts_and_operations(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            orig = job / "part.png"
            crop = job / "detail.png"
            Image.new("RGB", (5, 5), "blue").save(orig)
            Image.new("RGB", (2, 3), "blue").save(crop)
            Path(str(crop) + ".edit.json").write_text(json.dumps({
                "source_sha256": hashlib.sha256(orig.read_bytes()).hexdigest(),
                "output_sha256": hashlib.sha256(crop.read_bytes()).hexdigest(),
            }), encoding="utf-8")
            sketch = job / "action.svg"
            sketch.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>', encoding="utf-8")
            fig = {"src": "detail.png"}
            schematic = {"kind": "schematic", "src": "action.svg", "source": "Fixture row 2", "caption": "Rotate once"}
            data = {
                "doc": {"number": "TEST", "title": "Part", "revision": "1", "mode": "photo"},
                "parts": [{"item": 1, "name": "Part", "qty": 1, "part_no": "P", "image": "part.png"}],
                "steps": [{"source": "Fixture row 1", "title": "Find the part", "figure": fig, "uses": [{"item": 1, "qty": 1}]},
                          {"source": "Fixture row 2", "title": "Rotate the part", "figure": schematic}],
            }

            def generate():
                payload = job / "instruction.json"
                payload.write_text(json.dumps(data), encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    return build(payload, job / "out")

            self.assertEqual(generate(), 0)
            report = job / "out" / "build-report.txt"
            self.assertIn("step 1: repeats the original photo used at part 1", report.read_text(encoding="utf-8"))
            fig["repeat_reason"] = "The part orientation must be checked at this operation."
            sketch.write_text(sketch.read_text().replace("10 10", "20 20"), encoding="utf-8")
            self.assertEqual(generate(), 0)
            self.assertIn("WARNINGS (0)", report.read_text(encoding="utf-8"))
            self.assertIn(fig["repeat_reason"], report.read_text(encoding="utf-8"))
            self.assertIn(base64.b64encode(sketch.read_bytes()).decode(), (job / "out" / "TEST-Part.html").read_text(encoding="utf-8"))
            del schematic["source"]
            self.assertEqual(generate(), 1)


if __name__ == "__main__":
    unittest.main()
