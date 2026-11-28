"""Single-source Stream Output: pixel isolation and live-source revocation."""
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import MagicMock, Mock, patch

import numpy as np
from PIL import Image, ImageChops

from anything_plays import ui_stream
from anything_plays.ui_stream import (
    StreamMixin, StreamPanelResizeCache, DEFAULT_STREAM,
    compose_stream_output, stream_panel_boxes,
)
from anything_plays.ui_theme import ThemeMixin
from anything_plays.stream_scenes import starter_scene, strict_scene

THEMES = ThemeMixin.THEMES
GAME = (251, 1, 157)
CAMERA = (19, 249, 199)


class SingleSourceCompositionTests(unittest.TestCase):
    def test_single_panel_is_bounded_and_uses_full_width(self):
        for layout in ("Game only", "Camera only"):
            for width, height in ((320, 400), (1180, 720), (1920, 1600)):
                (x0, y0, x1, y1), = stream_panel_boxes((width, height), layout)
                self.assertTrue(0 <= x0 < x1 <= width)
                self.assertTrue(0 <= y0 < y1 <= height)
                self.assertGreater(x1-x0, width * .85)

    def test_hidden_pixels_never_appear_even_when_swap_is_on(self):
        game = Image.new("RGB", (64, 48), GAME)
        camera = Image.new("RGB", (64, 48), CAMERA)
        cache = StreamPanelResizeCache()
        for layout, visible, hidden in (
            ("Game only", GAME, CAMERA), ("Camera only", CAMERA, GAME),
        ):
            for swapped in (False, True):
                with self.subTest(layout=layout, swapped=swapped):
                    opts = dict(DEFAULT_STREAM, layout=layout, swap_screens=swapped)
                    kw = dict(size=(420, 500), settings=opts, themes=THEMES,
                              game_active=True, camera_active=True)
                    actual = compose_stream_output(game, camera, resize_cache=cache, **kw)
                    expected = compose_stream_output(game, camera, **kw)
                    self.assertIsNone(ImageChops.difference(actual, expected).getbbox())
                    self.assertIn(visible, actual.getdata())
                    self.assertNotIn(hidden, actual.getdata())
                    self.assertEqual(set(cache._entries),
                                     {"GAME"} if layout == "Game only" else {"CAMERA"})

    def test_hidden_reference_image_is_not_rendered(self):
        reference = Image.new("RGB", (64, 48), CAMERA)
        frame = compose_stream_output(None, reference, size=(420,500),
            settings={"layout":"Game only"}, themes=THEMES, camera_reference=True)
        self.assertNotIn(CAMERA, frame.getdata())

    def test_single_source_static_chassis_reuses_without_source_pixels(self):
        cache = StreamPanelResizeCache()
        for i in range(40):
            frame = compose_stream_output(Image.new("RGB", (20, 20), GAME),
                Image.new("RGB", (20, 20), CAMERA), size=(400,500),
                settings={"layout":"Game only"}, themes=THEMES,
                game_active=True, camera_active=True, resize_cache=cache)
        self.assertEqual(cache.chassis_builds, 1)
        self.assertEqual(cache.chassis_hits, 39)
        self.assertNotIn(GAME, cache._chassis_image.getdata())
        self.assertNotIn(CAMERA, cache._chassis_image.getdata())

    def test_starters_round_trip_new_layouts(self):
        for name, layout in (("Gameplay only", "Game only"),
                             ("Camera only", "Camera only")):
            scene = starter_scene(name, DEFAULT_STREAM, THEMES)
            self.assertEqual(scene["layout"], layout)
            self.assertEqual(strict_scene(scene, THEMES), scene)


class SingleSourceLifecycleTests(unittest.TestCase):
    def setUp(self):
        class App(StreamMixin):
            THEMES = THEMES
        self.app = App()
        a = self.app
        a.theme_name = SimpleNamespace(get=lambda: "Dark")
        a.initialize_stream_mode({})
        a.root = Mock()
        a._stream_output_window = Mock()
        a._stream_output_window.winfo_screenwidth.return_value = 1920
        a._stream_output_window.winfo_screenheight.return_value = 1080
        a._stream_canvas = MagicMock()
        a._stream_canvas.winfo_exists.return_value = True
        a._stream_canvas.winfo_width.return_value = 420
        a._stream_canvas.winfo_height.return_value = 500
        a._stream_canvas.create_image.return_value = 1
        a._stream_resize_cache = StreamPanelResizeCache()
        a.cap = Mock()
        a.cap.isOpened.return_value = True
        a.frame = None
        a.reference_image = False
        a.emu = SimpleNamespace(running=True, lock=MagicMock(),
            stop_event=threading.Event(), frame_serial=1, session_generation=1,
            frame=np.full((24, 32, 3), GAME, dtype=np.uint8))
        a.uses_embedded_emulator = Mock(return_value=True)
        a._stream_options_updated = Mock()

    def set_layout(self, layout):
        self.app._commit_stream_options(dict(self.app._stream_options, layout=layout))

    def test_hide_camera_immediately_revokes_photo_and_cache_without_stop(self):
        a = self.app
        a._stream_camera_frame = Image.new("RGB", (20,20), CAMERA)
        a._stream_camera_last_snapshot = 1.0
        a._stream_photo = object()
        a._stream_resize_cache.contained("CAMERA", a._stream_camera_frame, (0,0,20,20))
        self.set_layout("Game only")
        self.assertIsNone(a._stream_camera_frame)
        self.assertIsNone(a._stream_photo)
        self.assertNotIn("CAMERA", a._stream_resize_cache._entries)
        self.assertTrue(a.emu.running)
        a.cap.isOpened.assert_not_called()
        with patch.object(ui_stream.cv2, "cvtColor") as convert:
            a.stream_camera_snapshot(np.zeros((24,32,3), np.uint8))
        convert.assert_not_called()
        self.set_layout("Side by side")
        a._stream_options_updated.assert_called_with(force_camera_snapshot=True)

    def test_camera_only_does_not_copy_game_or_probe_embedded_backend(self):
        a = self.app
        a._stream_game_frame = Image.new("RGB", (20,20), GAME)
        a._stream_game_serial = 1
        self.set_layout("Camera only")
        self.assertIsNone(a._stream_game_frame)
        self.assertIsNone(a._stream_game_serial)
        with patch("anything_plays.ui_stream.ImageTk.PhotoImage"):
            self.assertTrue(a._render_stream_frame())
        a.emu.lock.__enter__.assert_not_called()
        a.uses_embedded_emulator.assert_not_called()

    def test_game_only_does_not_query_camera_or_convert_camera(self):
        a = self.app
        self.set_layout("Game only")
        with patch("anything_plays.ui_stream.ImageTk.PhotoImage"):
            self.assertTrue(a._render_stream_frame())
        a.cap.isOpened.assert_not_called()
        self.assertIsNotNone(a._stream_game_frame)

    def test_layout_change_during_composition_rejects_stale_photo(self):
        a = self.app
        a._stream_camera_frame = Image.new("RGB", (20,20), CAMERA)
        a.reference_image = True
        a.frame = object()
        def compose(*args, **kwargs):
            self.set_layout("Game only")
            return Image.new("RGB", (420,500), CAMERA)
        with (
            patch("anything_plays.ui_stream.compose_stream_output", side_effect=compose),
            patch("anything_plays.ui_stream.ImageTk.PhotoImage") as photo,
        ):
            self.assertFalse(a._render_stream_frame())
        photo.assert_not_called()
        self.assertIsNone(a._stream_camera_frame)
        self.assertIsNone(a._stream_photo)

    def test_layout_change_away_and_back_during_conversion_rejects_old_game(self):
        a = self.app
        def convert(_fresh):
            self.set_layout("Camera only")
            self.set_layout("DS stacked")
            return Image.new("RGB", (32,24), GAME)
        with (
            patch("anything_plays.ui_stream.Image.fromarray", side_effect=convert),
            patch("anything_plays.ui_stream.ImageTk.PhotoImage") as photo,
        ):
            self.assertFalse(a._render_stream_frame())
        photo.assert_not_called()
        self.assertIsNone(a._stream_game_frame)

    def test_hidden_camera_conversion_cannot_reattach_after_mode_switch(self):
        a = self.app
        def convert(_fresh):
            self.set_layout("Game only")
            return Image.new("RGB", (32,24), CAMERA)
        with (
            patch("anything_plays.ui_stream.cv2.cvtColor", return_value=np.zeros((24,32,3), np.uint8)),
            patch("anything_plays.ui_stream.Image.fromarray", side_effect=convert),
        ):
            a.stream_camera_snapshot(np.zeros((24,32,3), np.uint8))
        self.assertIsNone(a._stream_camera_frame)


if __name__ == "__main__":
    unittest.main()
