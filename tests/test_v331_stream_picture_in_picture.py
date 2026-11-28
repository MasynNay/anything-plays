"""Picture-in-picture geometry, layering, cache isolation and creator scenes."""
import unittest
from PIL import Image, ImageChops

from anything_plays.ui_stream import (
    DEFAULT_STREAM, OVERLAY_LAYOUTS, StreamPanelResizeCache,
    compose_stream_output, stream_panel_boxes, validate_stream_settings,
    stream_layout_sources,
)
from anything_plays.stream_scenes import strict_scene, starter_scene
from anything_plays.ui_theme import ThemeMixin

THEMES = ThemeMixin.THEMES
GAME = (251, 1, 157)
CAMERA = (19, 249, 199)


class PictureInPictureTests(unittest.TestCase):
    def setUp(self):
        self.game = Image.new("RGB", (64, 48), GAME)
        self.camera = Image.new("RGB", (64, 48), CAMERA)

    def render(self, layout, *, size=(1180, 720), cache=None, game=True,
               camera=True, reference=False, **options):
        return compose_stream_output(
            self.game, self.camera, size=size,
            settings=dict(DEFAULT_STREAM, layout=layout, **options),
            themes=THEMES, game_active=game, camera_active=camera,
            camera_reference=reference, resize_cache=cache,
        )

    def test_all_four_corners_remain_inside_primary_panel(self):
        for size in ((320,400), (760,980), (1180,720), (1920,400), (1920,1600)):
            for layout in OVERLAY_LAYOUTS:
                for share in (30,53,70):
                    with self.subTest(size=size, layout=layout, share=share):
                        (a,b,c,d), (x,y,u,v) = stream_panel_boxes(size, layout, share)
                        self.assertTrue(a < x < u < c and b < y < v < d)
                        self.assertEqual((x-a < c-u), layout.endswith("left"))
                        self.assertEqual((y-b < d-v), "top" in layout)
                        self.assertGreaterEqual(u-x, 116)
                        self.assertGreaterEqual(v-y, 100)

    def test_size_control_shrinks_inset_without_moving_anchored_corner(self):
        for layout in OVERLAY_LAYOUTS:
            first, large = stream_panel_boxes((1180,720), layout, 30)
            main, small = stream_panel_boxes((1180,720), layout, 70)
            self.assertEqual(first, main)
            self.assertGreater(large[2]-large[0], small[2]-small[0])
            self.assertGreater(large[3]-large[1], small[3]-small[1])
            self.assertEqual(large[0 if layout.endswith("left") else 2],
                             small[0 if layout.endswith("left") else 2])
            self.assertEqual(large[1 if "top" in layout else 3],
                             small[1 if "top" in layout else 3])

    def test_inset_pixels_and_chrome_are_above_primary_video(self):
        # Use matching source dimensions to make both central samples clear.
        for layout in OVERLAY_LAYOUTS:
            for swap in (False, True):
                with self.subTest(layout=layout, swap=swap):
                    frame = self.render(layout, show_labels=False, swap_screens=swap,
                                        border_color="#fa9933")
                    _, (x,y,u,v) = stream_panel_boxes(frame.size, layout, 53)
                    primary, secondary = (CAMERA,GAME) if swap else (GAME,CAMERA)
                    self.assertEqual(frame.getpixel(((x+u)//2,(y+v)//2)), secondary)
                    self.assertEqual(frame.getpixel(((x+u)//2,y+1)), (250,153,51))
                    self.assertIn(primary, frame.getdata())

    def test_missing_inset_is_opaque_and_does_not_show_revoked_camera(self):
        for layout in OVERLAY_LAYOUTS:
            frame = self.render(layout, camera=False, show_labels=False)
            _, (x,y,u,v) = stream_panel_boxes(frame.size, layout, 53)
            self.assertNotEqual(frame.getpixel(((x+u)//2,(y+v)//2)), GAME)
            self.assertNotIn(CAMERA, frame.getdata())

    def test_cache_path_matches_ordered_composition_at_extreme_sizes(self):
        cache = StreamPanelResizeCache()
        # Seed a real dual-screen chassis, then switch into an overlay.
        self.render("DS stacked", cache=cache)
        self.assertIsNotNone(cache._chassis_image)
        for size in ((320,400), (1180,720), (1920,400)):
            for layout in OVERLAY_LAYOUTS:
                for swap in (False, True):
                    for labels in (False, True):
                        options = dict(size=size, swap_screens=swap, show_labels=labels,
                                       border_width=16, game_size=70)
                        actual = self.render(layout, cache=cache, **options)
                        expected = self.render(layout, **options)
                        self.assertIsNone(ImageChops.difference(actual, expected).getbbox())
                        self.assertIsNone(cache._chassis_image)
                        self.assertLessEqual(len(cache._entries), 2)

    def test_overlay_to_single_source_clears_hidden_fit_and_pixels(self):
        cache = StreamPanelResizeCache()
        self.render("Overlay bottom right", cache=cache)
        self.assertEqual(set(cache._entries), {"GAME","CAMERA"})
        frame = self.render("Game only", cache=cache)
        self.assertEqual(set(cache._entries), {"GAME"})
        self.assertNotIn(CAMERA, frame.getdata())
        self.assertIsNotNone(cache._chassis_image)

    def test_reference_image_and_swapped_missing_game(self):
        frame = self.render("Overlay top left", camera=False, reference=True,
                            show_labels=False)
        self.assertIn(CAMERA, frame.getdata())
        frame = self.render("Overlay top left", game=False, swap_screens=True)
        self.assertIn(CAMERA, frame.getdata())
        self.assertNotIn(GAME, frame.getdata())

    def test_all_overlay_settings_are_portable_without_schema_changes(self):
        for layout in OVERLAY_LAYOUTS:
            self.assertEqual(stream_layout_sources(layout), ("GAME","CAMERA"))
            settings = dict(DEFAULT_STREAM, layout=layout, game_size=42)
            self.assertEqual(strict_scene(settings, THEMES), settings)
            self.assertEqual(validate_stream_settings(settings, THEMES), settings)
        for name, layout, swap in (
            ("Gameplay with camera inset", "Overlay bottom right", False),
            ("Camera with gameplay inset", "Overlay top right", True),
        ):
            scene = starter_scene(name, DEFAULT_STREAM, THEMES)
            self.assertEqual(scene["layout"], layout)
            self.assertEqual(scene["swap_screens"], swap)
            self.assertEqual(strict_scene(scene, THEMES), scene)


if __name__ == "__main__":
    unittest.main()
