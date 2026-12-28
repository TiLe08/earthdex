import io
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import location_guard as guard  # noqa: E402
import protect  # noqa: E402


def run(*args, answers=()):
    out = io.StringIO()
    with patch.object(sys, "argv", ["protect", *map(str, args)]), patch("builtins.input", side_effect=answers), redirect_stdout(out):
        return protect.main(), out.getvalue()


class ProtectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def test_sketch_output_passes_the_checker(self):
        for size, height in ((3, 0.1), (67, 0.7), (143, 2.26), (1450, 12), (90000, 900)):
            code, out = run("sketch", "--shape", "ring", "--setting", "forest", "--size", size, "--height", height)
            self.assertEqual(code, 0)
            self.assertEqual(guard.check_sketch(yaml.safe_load(out[out.index("sketch:"):])["sketch"]), [])

    def test_the_submission_guide_lists_every_choice(self):
        guide = (Path(__file__).resolve().parents[1] / "report-earth-discovery.md").read_text()
        for line, names in (("  - Shapes: ", "shapes"), ("  - Settings: ", "settings")):
            text = guide.split(line)[1].split("\n")[0]
            for name in guard.SKETCH[names]:
                self.assertIn(f"`{name}`", text)

    def test_chart_output_is_always_coarse_enough(self):
        rng = random.Random(1)
        for n in range(300):
            count, scale, base = rng.randint(1, 80), 10 ** rng.uniform(-3, 4), rng.uniform(-500, 500)
            series = [{"label": str(k), "points": [[i * scale, base + rng.gauss(0, scale)] for i in range(count)]} for k in range(rng.randint(1, 3))]
            coarse = guard.coarse_series(series)
            self.assertEqual(guard.check_chart({"series": coarse}), [], (n, coarse))

    def test_chart_reads_csv(self):
        path = self.dir / "p.csv"
        path.write_text("distance_m,height_m\n" + "".join(f"{i * 1.37},{i * i * 0.0113}\n" for i in range(40)))
        code, out = run("chart", path)
        self.assertEqual(code, 0)
        plot = yaml.safe_load(out[out.index("viewer_data:"):])["viewer_data"]["plot"]
        self.assertEqual(plot["x_label"], "distance_m")
        self.assertEqual(guard.check_chart(plot), [])
        self.assertTrue(guard.check_chart({"series": [{"label": "a", "points": [[i * 1.37, i * i * 0.0113] for i in range(10)]}]}))

    def test_seal_can_be_checked_later(self):
        path = self.dir / "real.png"
        path.write_bytes(b"private picture")
        code, out = run("seal", path)
        self.assertEqual(code, 0)
        seal = out.split("- ")[1].split()[0]
        secret = next(w for w in out.split("this order:")[1].split() if len(w) == 64)
        self.assertEqual(run("seal", "--verify", path, answers=[secret, seal])[0], 0)
        path.write_bytes(b"another picture")
        self.assertEqual(run("seal", "--verify", path, answers=[secret, seal])[0], 1)


if __name__ == "__main__":
    unittest.main()
