# Low-allocation, pixel-equivalent camera color matching (3.3.1 development)

The camera tracker is used for both primary and secondary objects, the
calibration sample lab, and read-only independent detection comparisons.
Its previous HSV mask computation widened three full-frame channels to
signed 16-bit data and allocated per-channel distance arrays, plus a
boolean mask, for every color detection.

The revised matcher uses OpenCV `inRange` on the existing HSV image.
It clamps saturation/value limits and splits hue into at most two intervals
where red wraps around 0/179. It preserves the original hue radius
`tolerance // 2 + 1`, saturation threshold
`max(35, tolerance * 3)`, and value threshold
`max(45, tolerance * 4)`. Contour filtering, object caps, center calculation,
control mapping and native game input are unchanged. No camera footage
or timing history is stored.

The new pixel-parity suite directly reproduces the old mask formula on
randomized HSV pixels, red boundary colors, low saturation, 1080p frames,
strided arrays, and real OpenCV contours. The suite checks original
single-object and multi-target center/area behaviors. The four native-host
CI lane runs these tests alongside the existing tracker contracts.

For **reproducible local benchmarking**, run:

```sh
python -m tools.benchmark_tracking_mask
```

This uses a deterministic synthetic 1080p frame with warmups and prints
median mask-only processing time for the old reference and the new
algorithm. It neither opens cameras nor launches emulators. Performance
depends on host CPU, OpenCV build and input colors; this benchmark is
**not** camera-to-screen latency, actual GameCube FPS or 30-minute
hardware acceptance. Physical device tests remain in issue #247.
