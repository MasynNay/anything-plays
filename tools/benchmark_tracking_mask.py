"""Local, synthetic mask-only benchmark; no camera or ROM input."""
import statistics
import time

import cv2
import numpy as np
from anything_plays.tracking import _hsv_color_mask


def original_mask(hsv, rgb, tolerance):
    target = cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0, 0]
    h, s, v = (int(c) for c in target)
    hd = np.abs(hsv[:, :, 0].astype(np.int16) - h)
    hd = np.minimum(hd, 180 - hd)
    sd = np.abs(hsv[:, :, 1].astype(np.int16) - s)
    vd = np.abs(hsv[:, :, 2].astype(np.int16) - v)
    return ((hd <= tolerance // 2 + 1)
            & (sd <= max(35, tolerance * 3))
            & (vd <= max(45, tolerance * 4))).astype(np.uint8) * 255


def sample(func, frame, rgb, tolerance, repetitions=25):
    for _ in range(4):
        func(frame, rgb, tolerance)
    times = []
    for _ in range(repetitions):
        started = time.perf_counter()
        func(frame, rgb, tolerance)
        times.append((time.perf_counter() - started) * 1000)
    return statistics.median(times)


def main():
    rng = np.random.default_rng(338)
    hsv = np.empty((1080, 1920, 3), dtype=np.uint8)
    hsv[:, :, 0] = rng.integers(0, 180, hsv.shape[:2], dtype=np.uint8)
    hsv[:, :, 1:] = rng.integers(0, 256, (1080, 1920, 2), dtype=np.uint8)
    rgb, tolerance = [255, 10, 0], 20
    old = original_mask(hsv, rgb, tolerance)
    new = _hsv_color_mask(hsv, rgb, tolerance)
    if not np.array_equal(old, new):
        raise RuntimeError("Mismatch: do not interpret benchmark timings.")
    old_ms = sample(original_mask, hsv, rgb, tolerance)
    new_ms = sample(_hsv_color_mask, hsv, rgb, tolerance)
    print("Synthetic 1080p HSV mask only (median of 25 repeats, milliseconds)")
    print(f"Original: {old_ms:.3f} ms")
    print(f"Revised:  {new_ms:.3f} ms")
    print(f"Ratio:    {old_ms / new_ms:.2f}x (host-specific, not gameplay FPS)")


if __name__ == "__main__":
    main()
