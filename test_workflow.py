"""Run with python -m unittest -v. Uses synthetic grids, no private footage."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from kinetics import camera, draw_rays, ignition, outline_clock
from sheets import split
from wall import LIVE, shapes, zones


class WorkflowTest(unittest.TestCase):
    def test_offcentre_seams(self):
        xs, ys = [0, 121, 247, 359, 480], [0, 82, 158, 241, 320]
        rgb = np.zeros((320, 480, 3), np.uint8)
        for r in range(4):
            for c in range(4):
                rgb[ys[r]:ys[r+1], xs[c]:xs[c+1]] = (r*65, c*65, (c+r)*37)
        with TemporaryDirectory() as temp:
            path = Path(temp)/"sheet.png"
            Image.fromarray(rgb).save(path)
            tiles, details = split(path)
        self.assertEqual(details["x"], xs)
        self.assertEqual(details["y"], ys)
        self.assertEqual(len(tiles), 16)
        self.assertTrue(all(np.ptp(t, axis=(0, 1)).sum() == 0 for t in tiles))

    def test_light_stays_on_seams(self):
        self.assertFalse(draw_rays((600, 260), 0, 0, 10, 4).any())
        ink = draw_rays((600, 260), 0, 0, 10, 5.4)
        y, x = np.nonzero(ink)
        self.assertGreater(len(y), 0)
        self.assertTrue(((abs(x-300) <= 3) | (abs(y-80) <= 3)).all())
        lamps = ignition(47)
        self.assertEqual(int((lamps < 4.12).sum()), 1)
        for c, r, cue in LIVE[1:]:
            self.assertAlmostEqual(lamps[r, c], cue)

    def test_camera_and_zones(self):
        self.assertTrue(np.allclose(camera(20), (30, 15.36, 42.45)))
        heights = [camera(i/30)[2] for i in range(601)]
        self.assertGreaterEqual(np.min(np.diff(heights)), -1e-8)
        self.assertEqual(zones().shape, (26, 40, 3))

    def test_logo_hole_and_islands(self):
        rgba = np.zeros((120, 200, 4), np.uint8)
        rgba[10:110, 10:120] = (40, 120, 200, 255)
        rgba[40:80, 40:80] = 0
        rgba[30:90, 150:190] = (220, 22, 30, 255)
        with TemporaryDirectory() as temp:
            path = Path(temp)/"mark.png"
            Image.fromarray(rgba).save(path)
            mask, inside, target = shapes(path)
        self.assertTrue(np.array_equal(mask, inside))
        clock, edge = outline_clock(mask)
        self.assertEqual(mask[312, 490], 0)
        self.assertGreater((edge[312] > 0).sum(), 5)
        self.assertEqual((clock.min(), clock.max()), (0., 1.))
        self.assertEqual(target.shape, (26, 40, 3))


if __name__ == "__main__":
    unittest.main()
