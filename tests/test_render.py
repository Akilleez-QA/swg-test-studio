"""Synthetic pixels only. Run python3 -B -m unittest -v test_render.py."""

import unittest

from swg_test_studio.render import baseline, compare


AREA = (1, 1, 2, 2)
# Independent hand-specified reference for the middle two columns of rows 1–2.
CROP = bytes((10, 20, 30, 80, 90, 100, 150, 160, 170, 210, 220, 230))
REF = (4, 3, AREA, CROP)
RGB = bytes(12) + b'abc' + CROP[:6] + b'def' + b'ghi' + CROP[6:] + b'jkl'
FRAME = (4, 3, RGB)
INVALID = dict(verdict="invalid", changed=None, pixels=None)


def altered(*changes):
    pixels = bytearray(RGB)
    for x, y, color in changes:
        start = (4 * y + x) * 3
        pixels[start:start + 3] = bytes(color)
    return 4, 3, bytes(pixels)


def check(frame=FRAME, reference=REF, **options):
    parameters = dict(region=AREA, tolerance=(1, 2, 3), expect="same",
                      max_same=0, min_changed=2)
    return compare(frame, reference, **{**parameters, **options})


class RenderTests(unittest.TestCase):
    def test_bound_panel_coordinates_top_down_no_row_padding(self):
        self.assertEqual(baseline(FRAME, list(AREA)), REF)
        self.assertEqual(baseline(FRAME, (0, 1, 4, 2)), (4, 3, (0, 1, 4, 2), RGB[12:]))
        self.assertEqual(baseline(FRAME, (3, 1, 1, 2))[3], b'defjkl')
        outside = altered((1, 0, (99, 25, 33)), (3, 2, (0, 0, 0)))
        self.assertEqual(check(outside, region=list(AREA)), dict(verdict="match", changed=0, pixels=4))
        self.assertEqual(check(outside, expect="changed")["verdict"], "mismatch")

    def test_channel_limits_inclusive_and_unsigned_absolute(self):
        inside = altered((1, 1, (9, 22, 27)), (2, 2, (211, 218, 233)))
        self.assertEqual(check(inside, tolerance=[1, 2, 3])["changed"], 0)
        for color in ((8, 20, 30), (10, 23, 30), (10, 20, 26), (255, 255, 255)):
            with self.subTest(color=color):
                result = check(altered((1, 1, color)), expect="changed", min_changed=1)
                self.assertEqual(result, dict(verdict="match", changed=1, pixels=4))

    def test_same_changed_and_gap_are_independent_of_polarity(self):
        before = baseline(FRAME, AREA)
        one = altered((2, 1, (0, 0, 0)))
        two = altered((2, 1, (0, 0, 0)), (1, 2, (230, 240, 250)))
        for expectation in ("same", "changed"):
            self.assertEqual(check(one, before, expect=expectation),
                             dict(verdict="ambiguous", changed=1, pixels=4))
        self.assertEqual(check(one, before, max_same=1)["verdict"], "match")
        self.assertEqual(check(one, before, max_same=1, expect="changed")["verdict"], "mismatch")
        self.assertEqual(check(two, before, expect="changed"), dict(verdict="match", changed=2, pixels=4))
        self.assertEqual(check(two, before), dict(verdict="mismatch", changed=2, pixels=4))
        self.assertEqual(check(FRAME, baseline(two, AREA), expect="changed")["changed"], 2)

    def test_all_pixels_changed_and_full_frame_supported(self):
        area = (0, 0, 4, 3)
        inverted = (4, 3, bytes(255 - n for n in RGB))
        result = check(inverted, baseline(FRAME, area), region=area, tolerance=(0, 0, 0),
                       expect="changed", min_changed=12)
        self.assertEqual(result, dict(verdict="match", changed=12, pixels=12))

    def test_flat_panel_never_satisfies_either_direction(self):
        for flat in (bytes(3), bytes((255, 255, 255)), bytes((170, 15, 230))):
            candidate = altered(*[(x, y, flat) for x in (1, 2) for y in (1, 2)])
            self.assertIsNone(baseline(candidate, AREA))
            for expectation in ("same", "changed"):
                self.assertEqual(check(candidate, expect=expectation), INVALID)
                self.assertEqual(check(reference=(4, 3, AREA, flat * 4), expect=expectation), INVALID)
                self.assertEqual(check((4, 3, flat * 12), expect=expectation), INVALID)

    def test_low_contrast_at_configured_sensitivity_is_unusable(self):
        noise = bytes((5, 6, 7, 6, 8, 10)) * 2
        candidate = (4, 3, RGB[:15] + noise[:6] + RGB[21:27] + noise[6:] + RGB[33:])
        self.assertEqual(check(candidate, expect="changed"), INVALID)
        self.assertEqual(check(reference=(4, 3, AREA, noise), expect="changed"), INVALID)
        self.assertEqual(check(tolerance=(255, 255, 255)), INVALID)
        self.assertEqual(check(tolerance=(255, 255, 0))["verdict"], "match")

    def test_missing_malformed_short_long_padded_or_mutable_frames(self):
        for frame in (None, (), (4, 3), (4, 3, RGB, 1), (4, 3, None), (4, 3, ""),
                      (4, 3, b""), (4, 3, RGB[:-1]), (4, 3, RGB + bytes(3)),
                      (4, 3, RGB + bytes(12)), (4, 3, bytearray(RGB)), (4, 3, memoryview(RGB)),
                      (4.0, 3, RGB), (-4, 3, RGB), (4, 0, RGB), (True, 3, RGB), (10**60, 3, RGB)):
            self.assertIsNone(baseline(frame, AREA))
            self.assertEqual(check(frame, expect="changed"), INVALID)

    def test_wrong_frame_geometry_reference_location_or_byte_count(self):
        self.assertEqual(check((3, 4, RGB)), INVALID)
        for reference in (None, (), FRAME, (3, 4, AREA, CROP), (4, 3, (2, 1, 2, 2), CROP),
                          (4, 3, (1, 1, 2, 2.0), CROP), (4, 3, AREA, CROP[:-1]),
                          (4, 3, AREA, CROP + b'x'), (4, 3, AREA, bytearray(CROP)),
                          (4, 3, AREA, None), (4, 3, None, CROP)):
            self.assertEqual(check(reference=reference), INVALID)

    def test_invalid_and_out_of_bounds_regions_do_not_clip(self):
        for region in (None, (), [1, 1, 2], (1, 1, 2, 2, 0), (True, 1, 2, 2),
                       (1, 1.0, 2, 2), (-1, 1, 2, 2), (1, -1, 2, 2), (1, 1, 0, 2),
                       (1, 1, -1, 2), (1, 1, 2, 0), (3, 1, 2, 2), (1, 2, 2, 2),
                       (4, 0, 1, 2), (0, 3, 2, 1), (0, 0, 1, 1), (0, 0, 2**40, 1)):
            self.assertIsNone(baseline(FRAME, region))
            self.assertEqual(check(region=region), INVALID)
        self.assertEqual(check(region=(0, 1, 2, 2)), INVALID)

    def test_invalid_assertion_cannot_default_to_a_pass(self):
        for controls in (dict(expect=None), dict(expect=True), dict(expect="different"),
                         dict(max_same=-1), dict(max_same=False), dict(max_same=2),
                         dict(max_same=3), dict(min_changed=0), dict(min_changed=5),
                         dict(min_changed=1.0), dict(min_changed=True), dict(min_changed=None)):
            self.assertEqual(check(**controls), INVALID)
        for tolerance in (None, 1, [1, 2], [1, 2, 3, 4], (1, 2, 256), (-1, 2, 3),
                          (1.0, 2, 3), (1, False, 3), "123", (1, 2, None)):
            self.assertEqual(check(tolerance=tolerance), INVALID)


if __name__ == "__main__":
    unittest.main()
