"""Exact color-mask regression against pre-3.3.1 HSV behavior.

All tests use generated pixels, not real camera footage or ROMs.
"""
import unittest
import cv2
import numpy as np

from anything_plays.tracking import (
    _hsv_color_mask, locate_targets, locate_target,
)


def old_color_mask(hsv, rgb, tolerance):
    """Pinned numerical formula from the original 3.3.0 detector."""
    target = cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0, 0]
    hue, saturation, value = (int(channel) for channel in target)
    hue_image = hsv[:, :, 0].astype(np.int16)
    hue_distance = np.abs(hue_image - hue)
    hue_distance = np.minimum(hue_distance, 180 - hue_distance)
    saturation_distance = np.abs(hsv[:, :, 1].astype(np.int16) - saturation)
    value_distance = np.abs(hsv[:, :, 2].astype(np.int16) - value)
    return (
        (hue_distance <= tolerance // 2 + 1)
        & (saturation_distance <= max(35, tolerance * 3))
        & (value_distance <= max(45, tolerance * 4))
    ).astype(np.uint8) * 255


def old_targets(frame, rgb, tolerance, min_area, *, max_targets=16, hsv=None):
    """Old contour pipeline: ensure no center, contour or cap regressions."""
    if hsv is None:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = old_color_mask(hsv, rgb, tolerance)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    eligible = (c for c in contours if cv2.contourArea(c) >= min_area)
    matches = []
    for contour in sorted(eligible, key=cv2.contourArea, reverse=True)[:max_targets]:
        moments = cv2.moments(contour)
        if not moments["m00"]:
            continue
        matches.append(((int(moments["m10"] / moments["m00"]),
                         int(moments["m01"] / moments["m00"])), contour))
    return matches


class LowAllocationMaskTests(unittest.TestCase):
    @staticmethod
    def hsv_frame(width=167, height=101):
        rng = np.random.default_rng(338)
        image = np.empty((height, width, 3), np.uint8)
        image[:, :, 0] = rng.integers(0, 180, (height, width), dtype=np.uint8)
        image[:, :, 1:] = rng.integers(0, 256, (height, width, 2), dtype=np.uint8)
        return image

    def test_mask_is_pixel_exact_across_red_wrap_and_saturation_extremes(self):
        hsv = self.hsv_frame()
        original = hsv.copy()
        colors = (
            [255, 0, 0], [255, 18, 1], [255, 0, 22],
            [255, 0, 255], [0, 255, 0], [0, 0, 255],
            [0, 0, 0], [255, 255, 255], [27, 64, 93],
        )
        for color in colors:
            for tol in (0, 1, 2, 3, 6, 10, 20, 45, 75, 89, 90, 180, 360):
                with self.subTest(color=color, tolerance=tol):
                    old = old_color_mask(hsv, color, tol)
                    new = _hsv_color_mask(hsv, color, tol)
                    np.testing.assert_array_equal(new, old)
                    self.assertEqual(new.dtype, np.uint8)
        np.testing.assert_array_equal(hsv, original)

    def test_single_pixel_and_strided_hsv_match_old_formula(self):
        src = self.hsv_frame(16, 12)
        for sample in (src[:1, :1, :], src[::2, ::3, :]):
            before = sample.copy()
            for color in ([255, 0, 0], [12, 88, 210]):
                for tol in (1, 20, 90):
                    np.testing.assert_array_equal(
                        _hsv_color_mask(sample, color, tol),
                        old_color_mask(sample, color, tol),
                    )
            np.testing.assert_array_equal(sample, before)

    def test_1080p_frame_keeps_exact_pixel_masks(self):
        hsv = self.hsv_frame(1920, 1080)
        for rgb, tol in (([255, 10, 0], 20), ([0, 30, 255], 14), ([8, 9, 12], 90)):
            with self.subTest(rgb=rgb):
                np.testing.assert_array_equal(
                    _hsv_color_mask(hsv, rgb, tol),
                    old_color_mask(hsv, rgb, tol),
                )

    def test_detected_contours_centers_and_caps_match_original(self):
        frame = np.zeros((240, 480, 3), dtype=np.uint8)
        for x,y,rgb in (
            (10,10,(0,0,255)), (110,40,(0,0,255)), (220,115,(255,0,0)),
            (310,140,(255,0,0)), (390,20,(0,0,255)),
        ):
            cv2.rectangle(frame, (x,y),(x+45,y+50),rgb,-1)
        source = frame.copy()
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        for rgb in ([255,0,0], [0,0,255], [255,15,0]):
            for area in (5, 100, 2200, 9000):
                for cap in (1, 2, 16):
                    with self.subTest(rgb=rgb,area=area,cap=cap):
                        old = old_targets(frame, rgb, 20, area, max_targets=cap, hsv=hsv)
                        new = locate_targets(frame, rgb, 20, area,
                                             max_targets=cap, hsv=hsv)
                        self.assertEqual(len(old), len(new))
                        for (old_center, old_contour), (new_center, new_contour) in zip(old, new):
                            self.assertEqual(old_center, new_center)
                            np.testing.assert_array_equal(old_contour, new_contour)
        np.testing.assert_array_equal(frame, source)

    def test_legacy_single_fish_api_preserved(self):
        frame = np.zeros((80,90,3), np.uint8)
        cv2.rectangle(frame, (10,15), (45,50), (0,0,255), -1)
        target, contour = locate_target(frame, [255,0,0], 20, 5)
        self.assertIsNotNone(contour)
        self.assertEqual(target, old_targets(frame,[255,0,0],20,5,max_targets=1)[0][0])


if __name__ == "__main__":
    unittest.main()
