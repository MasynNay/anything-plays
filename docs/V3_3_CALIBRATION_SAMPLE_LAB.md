# Camera sample tuning lab

Development source feature, not in the public 3.3.0 installers.

Open **Guided camera calibration**, start the camera, sample the primary target color, then select **Open sample tuning lab**. The lab takes one local frozen camera image, up to 1080p pixel count. Click the intended target in the image and choose Analyze sample. The lab evaluates up to 24 nearby tolerance/minimum-contour-area combinations using up to six color-detector passes and one HSV conversion. The current single/multiple-target limit is respected.

The table reports whether the marked point is inside a contour that would be selected by the primary detector, other matching components (capped at 16), and matches under the current target limit. It suggests a candidate with a marked-target hit and fewer other matches, preferring minimal edits to existing settings. No recommendation is shown if none contains the marked point. This is evidence for one image, not a verified identity, a false-positive rate, or a real-world accuracy score. The experiment evaluates the primary detector in isolation, before optional cross-color suppression and input stabilization.

Select a candidate and confirm Stage selected to place those two values into the existing calibration wizard. This pauses object controls, clears outdated observations, and requires live review before saving through the normal wizard. Canceling calibration restores the original settings. No camera image is written to disk or uploaded, and analysis itself does not dispatch inputs. The snapshot becomes invalid when the camera or sampled color changes; close and reopen if the tuning or target limit changes.

Verification covers candidate limits, actual OpenCV contours, exact primary detector parity, selection and recommendation behavior, image immutability, and real Tk staging/cancellation. Physical lighting, moving targets, and responsiveness still require hardware testing.
