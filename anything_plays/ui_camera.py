"""Manage camera selection, sampling and preview without touching global input."""

import os
from queue import Empty, Queue
import threading
import time
import math
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox

import cv2
from PIL import Image, ImageTk

from anything_plays.cameras import discover
from anything_plays.system_profiles import DISABLED_MAPPING
from anything_plays.tracking import locate_target, locate_targets, zone_at, suppress_cross_color_overlap
from anything_plays.libretro_input import TWO_PLAYER_SYSTEMS
from anything_plays.live_tracking_inspector import TrackingInspector, clear_tracking_inspector


# At 80 ms per Tk poll, allow about 30 seconds for slow OS permission
# requests/driver enumeration before returning control to the user.
# The native OpenCV worker cannot safely be killed mid-driver call. Limit
# outstanding daemon workers instead of spawning unlimited stuck threads.
CAMERA_SCAN_MAX_POLLS = 375
CAMERA_SCAN_MAX_WORKERS = 2


def optional_camera_latency_start(enabled):
    """Timestamp an opt-in input probe without ever blocking camera input.

    This value is only an optional software-stage measurement. A failed
    system timer, suspend/resume discontinuity, extension or invalid number
    must not interrupt actual contour tracking or native held-button updates.
    When disabled, no performance-clock call is made at all.
    """
    if not enabled:
        return None
    try:
        stamp = time.perf_counter()
        if type(stamp) in (int, float) and math.isfinite(stamp) and stamp >= 0:
            return stamp
    except Exception:
        pass
    return None


def optional_camera_pulse_now():
    """Read classic-pulse cooldown time without interrupting native input.

    Timer errors make this one camera observation ineligible for *new*
    pulses, but tracking and the complete held-button release path continue.
    """
    try:
        now = time.monotonic()
        if type(now) in (int, float) and math.isfinite(now) and now >= 0:
            return now
    except Exception:
        pass
    return None


def camera_pulse_due(previous, now, cooldown):
    """Allow a fresh pulse after cooldown or a monotonic clock reset."""
    if now is None:
        return False
    return previous is None or now < previous or now - previous >= cooldown


class CameraMixin:
    """Tkinter behavior shared with the main application controller.

    These methods use widgets and state initialized by ``App.__init__``
    and ``LayoutMixin.build``. They are not standalone widgets.
    """

    def _retire_camera_scan(self, generation, results):
        """End only this discovery attempt; never cancel a newer scan."""
        if (generation != getattr(self, "_camera_scan_generation", None)
                or results is not getattr(self, "_camera_scan_results", None)):
            return
        self._camera_scan_generation = generation + 1
        self._camera_scan_results = None
        self._camera_scan_poll_count = 0
        self.camera_scanning = False
        if not getattr(self, "_closing", False):
            try:
                self.status.set(
                    "Camera search interrupted. Click Refresh cameras to retry."
                )
            except Exception:
                # Closing/destroyed Tk status is not a camera failure.
                pass

    def scan_cameras(self):
        """Probe off Tk; accept only the currently owned scan's result."""
        if self.camera_scanning:
            return
        # OpenCV VideoCapture may block forever inside a driver/OS permission
        # prompt, beyond Python's ability to cancel the worker thread. Only
        # completed workers are released from this small in-memory budget.
        active = []
        for done in getattr(self, "_camera_scan_workers", ()):
            try:
                if not done.is_set():
                    active.append(done)
            except Exception:
                pass
        self._camera_scan_workers = active
        if len(active) >= CAMERA_SCAN_MAX_WORKERS:
            try:
                self.status.set(
                    "Camera search is still busy in the device driver. "
                    "Check webcam permissions or reconnect the device, "
                    "then try Refresh cameras again."
                )
            except Exception:
                pass
            # Keep any healthy existing camera and native controls intact.
            return
        self.stop_camera()
        self.camera_scanning = True
        generation = getattr(self, "_camera_scan_generation", 0) + 1
        self._camera_scan_generation = generation
        self._camera_scan_poll_count = 0
        # The status label is advisory. A destroyed or custom Tk variable
        # must not abort discovery after camera_scanning was marked active.
        try:
            self.status.set('Searching for available webcams…')
        except Exception:
            pass
        results = Queue(maxsize=1)
        self._camera_scan_results = results
        done = threading.Event()
        self._camera_scan_workers.append(done)

        def worker():
            # The worker owns only its queue and completion flag. A retired
            # scan never publishes into a newer scan, even after timeout.
            try:
                try:
                    results.put((discover(), None))
                except Exception:
                    # Do not surface native device/path exception strings.
                    results.put(([], True))
            finally:
                done.set()

        try:
            threading.Thread(
                target=worker, daemon=True, name='camera-discovery'
            ).start()
        except Exception:
            done.set()
            self._retire_camera_scan(generation, results)
            return
        try:
            job = self.root.after(
                80, lambda: self._poll_camera_scan(generation, results)
            )
            if job is None:
                # A broken timer adapter that returns no job ID did not
                # establish an owned poll. A late callback is fenced by the
                # retired generation instead of publishing an old scan.
                self._retire_camera_scan(generation, results)
        except Exception:
            # The detached worker is allowed to finish its own queue, but
            # a destroyed Tk loop must never strand a scanning flag.
            self._retire_camera_scan(generation, results)

    def _poll_camera_scan(self, generation=None, results=None):
        """Ignore delayed/reentrant callbacks from earlier discovery scans."""
        if generation is None:
            generation = getattr(self, "_camera_scan_generation", None)
        if results is None:
            results = getattr(self, "_camera_scan_results", None)
        if (not getattr(self, "camera_scanning", False)
                or generation != getattr(self, "_camera_scan_generation", None)
                or results is not getattr(self, "_camera_scan_results", None)):
            return
        if getattr(self, "_closing", False):
            self._retire_camera_scan(generation, results)
            return
        try:
            cameras, error = results.get_nowait()
        except Empty:
            # A hung native driver must not leave the GUI in Searching
            # forever. Count Tk polls, not untrusted/optional OS clocks.
            polls = getattr(self, "_camera_scan_poll_count", 0) + 1
            self._camera_scan_poll_count = polls
            if polls >= CAMERA_SCAN_MAX_POLLS:
                self._retire_camera_scan(generation, results)
                return
            try:
                job = self.root.after(
                    80, lambda: self._poll_camera_scan(generation, results)
                )
                if job is None:
                    # A lost timer cannot leave Refresh permanently
                    # disabled. Delayed callbacks from the old generation
                    # are rejected by _poll_camera_scan.
                    self._retire_camera_scan(generation, results)
            except Exception:
                self._retire_camera_scan(generation, results)
        except Exception:
            # A damaged native queue adapter is not a reason to crash Tk or
            # retain a scan forever; never show its private error details.
            self._retire_camera_scan(generation, results)
        else:
            # Retire the queue before any Tk widget handlers can reenter
            # Refresh. The new scan may start from within finish_scan().
            self._camera_scan_results = None
            self._camera_scan_poll_count = 0
            self.camera_scanning = False
            try:
                self.finish_scan(cameras, error)
            except Exception:
                # Native/Tk wrappers may already be closing. The original
                # camera remains stopped; no untrusted exception text leaks.
                if not getattr(self, "_closing", False):
                    try:
                        self.status.set(
                            "Camera list could not be shown. Refresh cameras."
                        )
                    except Exception:
                        pass

    def finish_scan(self, found, error=None):
        """Refresh devices without silently switching away from a USB camera.

        The scan already stops capture and disarms camera controls. Preserve
        the selected name/index only if it remains present; otherwise choose
        a visible fallback but require the user to click Use camera again.
        """
        previous = self.camera_name.get()
        self.camera_scanning = False
        self.camera_options = {
            f'{name} (device {index})': index for index, name in found
        }
        self.camera_combo['values'] = list(self.camera_options)
        if found:
            if previous in self.camera_options:
                self.camera_name.set(previous)
                self.status.set(
                    f'{len(found)} camera(s) found. {previous} is still '
                    'selected. Click Use camera to reconnect.'
                )
            else:
                self.camera_name.set(next(iter(self.camera_options)))
                if previous:
                    self.status.set(
                        'Previously selected webcam is no longer listed. '
                        'Verify the new selection, then click Use camera.'
                    )
                else:
                    self.status.set(
                        f'{len(found)} camera(s) found. Select one, then '
                        'click Use camera.'
                    )
        else:
            self.camera_name.set('')
            self.status.set(
                'No usable cameras found. '
                + ('Camera search failed; ' if error else '')
                + 'check permissions or click Refresh cameras.'
            )

    def cancel_camera_reconnect(self):
        """Cancel any pending retry when the user chooses Stop or another camera."""
        # after_cancel() cannot recall a callback already queued by Tk.
        # Invalidate its generation even if a new retry targets the same name.
        self._camera_retry_generation = (
            getattr(self, "_camera_retry_generation", 0) + 1
        )
        job = getattr(self, "_camera_reconnect_job", None)
        self._camera_reconnect_job = None
        self._camera_reconnect_name = None
        self._camera_reconnect_attempts = 0
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                # A destroyed Tk loop/third-party shim may raise something
                # other than TclError. Generation and state are retired.
                pass

    def _queue_camera_retry(self, name):
        """Recover temporary webcam disconnects without spawning extra timers."""
        if self._closing or name not in self.camera_options:
            return
        if getattr(self, "_camera_reconnect_job", None) is not None:
            return
        attempt = getattr(self, "_camera_reconnect_attempts", 0) + 1
        self._camera_reconnect_attempts = attempt
        delay_seconds = min(30, 2 ** min(attempt, 5))
        self._camera_reconnect_name = name
        # Each timer owns a unique generation: matching camera names alone
        # cannot distinguish a canceled retry from a newer retry.
        generation = getattr(self, "_camera_retry_generation", 0) + 1
        self._camera_retry_generation = generation
        try:
            self.status.set(
                f'Camera disconnected. Retrying {name} in {delay_seconds}s; '
                'object controls remain paused.'
            )
        except Exception:
            pass
        try:
            job = self.root.after(
                delay_seconds * 1000,
                lambda: self._retry_camera(name, generation),
            )
            if job is None:
                # A scheduler returning no cancelable job has not granted
                # this generation an owned, live retry.
                raise RuntimeError("Camera timer has no job ID")
        except Exception:
            # Invalidate callbacks a damaged scheduler may have queued.
            # Never leave a phantom retry or a misleading timer status.
            if self._camera_retry_generation == generation:
                self._camera_retry_generation = generation + 1
                self._camera_reconnect_job = None
                self._camera_reconnect_name = None
                self._camera_reconnect_attempts = 0
            if not self._closing:
                try:
                    self.status.set(
                        "Automatic camera retry unavailable. Click Use "
                        "camera to retry; controls stay paused."
                    )
                except Exception:
                    pass
            return False
        if (self._camera_retry_generation != generation or self._closing):
            # Preserve ownership even if a custom scheduler calls back
            # during registration, unlike normal asynchronous Tk after().
            try:
                self.root.after_cancel(job)
            except Exception:
                pass
            return False
        self._camera_reconnect_job = job
        return True

    def _retry_camera(self, name, generation=None):
        """Reconnect only the intended webcam and the current retry timer."""
        # Old callbacks can still run after after_cancel, including when a
        # new retry targets the *same* named camera. Do not clear its timer
        # or reopen the camera using stale permission to reconnect.
        if (generation is not None and generation !=
                getattr(self, "_camera_retry_generation", 0)):
            return
        if getattr(self, "_camera_reconnect_name", None) != name:
            return
        self._camera_reconnect_job = None
        if self._closing:
            self.cancel_camera_reconnect()
            return
        if self.camera_name.get() != name:
            self.cancel_camera_reconnect()
            self.status.set(
                "Camera selection changed. Click Use camera to start the "
                "selected device; controls remain paused."
            )
            return
        try:
            self.start_camera(reconnecting=True)
        except Exception:
            # A native/Tk extension may fail after opening a device. First
            # revoke its handle and OBS pixels, then queue a bounded retry.
            self.stop_camera(keep_reconnect=True)
            self._queue_camera_retry(name)

    def start_camera(self, *, reconnecting=False):
        """Open the selected device, with silent bounded retries on hot-unplug."""
        name = self.camera_name.get()
        if name not in self.camera_options:
            if not reconnecting:
                messagebox.showinfo('Camera', 'Select an available webcam first.')
            return
        self.stop_camera(keep_reconnect=reconnecting)
        self.reference_image = False
        self.frame = None
        self._static_preview_next_draw = 0
        index = self.camera_options[name]
        try:
            self.cap = cv2.VideoCapture(
                index, cv2.CAP_DSHOW if os.name == 'nt' else cv2.CAP_ANY
            )
            opened = self.cap is not None and self.cap.isOpened()
        except Exception:
            # A vendor driver can raise outside the standard OpenCV family
            # during VideoCapture() or isOpened(). Release below.
            opened = False
        if not opened:
            self.stop_camera(keep_reconnect=reconnecting)
            if reconnecting:
                self._queue_camera_retry(name)
            else:
                messagebox.showerror(
                    'Camera', 'Unable to open this webcam. Close other apps '
                    'using it, or refresh the list.'
                )
            return
        # Track the camera actually opened rather than the dropdown value.
        # A later selection change is not permission to auto-open a new one.
        self._active_camera_name = name
        bezel = getattr(self, "camera_bezel", None)
        if bezel is not None:
            try:
                bezel.set_active(True)
            except Exception:
                # Bezel is only UI decoration; a destroyed widget cannot
                # abort a successfully opened native camera session.
                pass
        if reconnecting:
            self._camera_reconnect_job = None
            self._camera_reconnect_name = None
            self._camera_reconnect_attempts = 0
            try:
                self.status.set(
                    f'Camera reconnected: {name}. Object controls are paused; '
                    'enable them again when ready.'
                )
            except Exception:
                pass
        else:
            try:
                self.status.set(
                    f'Camera ready: {name}. Click Pick color from video, '
                    'then click your target.'
                )
            except Exception:
                pass

    def stop_camera(self, *, keep_reconnect=False):
        """Release camera, stale frames, and pending reconnect when requested."""
        clear_tracking_inspector(self)
        camera_changed = getattr(self, "calibration_camera_changed", None)
        if callable(camera_changed):
            try:
                camera_changed()
            except Exception:
                # An optional calibration panel may already be gone. Stop
                # must not leave camera-driven native controls armed.
                pass
        if not keep_reconnect:
            try:
                self.cancel_camera_reconnect()
            except Exception:
                # Cancel callbacks can fail after Tk shutdown. Retire the
                # generation and pending job even if after_cancel failed.
                self._camera_retry_generation = (
                    getattr(self, "_camera_retry_generation", 0) + 1
                )
                self._camera_reconnect_job = None
                self._camera_reconnect_name = None
                self._camera_reconnect_attempts = 0
        try:
            self.stop_controls()
        except Exception:
            # GameplayMixin disarms native inputs before updating labels.
            # If *any* earlier step failed, enforce Stop independently.
            self.armed = False
            self._pending_object_controls = False
            emu = getattr(self, "emu", None)
            if emu is not None:
                try:
                    emu.disarm()
                except Exception:
                    pass
            bridge = getattr(self, "external_input", None)
            if bridge is not None:
                try:
                    bridge.release_camera()
                except Exception:
                    pass
        # Clear the active identity before releasing a native device. The
        # polling loop remembers the original name before stopping it.
        self._active_camera_name = None
        # Native extension-defined release errors must not strand a privacy
        # preview, bezel, or Stream Mode after a USB hot-unplug.
        cap, self.cap = self.cap, None
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
        if not self.reference_image:
            self.frame = None
            self.camera_photo = None
            self._camera_canvas_item = None
            canvas = getattr(self, "canvas", None)
            if canvas is not None:
                try:
                    canvas.delete("all")
                except Exception:
                    # Already destroyed widget; continue revoking OBS pixels.
                    pass
        # These are independent cleanup paths; one failing must not prevent
        # the other from running or leave a stale OBS-facing camera image.
        clear_stream = getattr(self, "stream_clear_camera", None)
        if callable(clear_stream):
            try:
                clear_stream()
            except Exception:
                pass
        bezel = getattr(self, "camera_bezel", None)
        if bezel is not None:
            try:
                bezel.set_active(False)
            except Exception:
                pass
        try:
            self.status.set('Camera stopped')
        except Exception:
            pass

    def pick_color(self):
        if self.frame is None:
            messagebox.showinfo('Target color', 'Start a webcam first.')
            return
        self.pick_mode = True
        self.status.set('Click your target in the camera preview to sample its color.')

    def pick_image(self):
        path = filedialog.askopenfilename(filetypes=[('Images', '*.png *.jpg *.jpeg *.bmp *.webp')])
        if not path:
            return
        frame = cv2.imread(path)
        if frame is None:
            messagebox.showerror('Image', 'Unable to read this image.')
            return
        self.stop_camera()
        self.frame = frame
        self.reference_image = True
        self._static_preview_next_draw = 0
        self.pick_mode = True
        self.status.set('Click the target color in the reference image. Start the webcam afterward.')

    def choose_color(self):
        color = colorchooser.askcolor(color='#%02x%02x%02x' % tuple(self.cfg['rgb']))
        if color[0]:
            self.cfg['rgb'] = [int(x) for x in color[0]]
            self.refresh_color()

    def pick_second_color(self):
        if self.frame is None:
            messagebox.showinfo('Color 2', 'Start a webcam first.')
            return
        self.pick_mode = 'color2'
        self.status.set('Click a second target in the camera preview to sample Color 2.')

    def choose_second_color(self):
        rgb = self.cfg.get('rgb2', [255, 30, 180])
        color = colorchooser.askcolor(
            color='#%02x%02x%02x' % tuple(rgb)
        )
        if color[0]:
            self.cfg['rgb2'] = [int(x) for x in color[0]]
            self.refresh_color()
            self.update_tracking_preferences()

    def update_tracking_preferences(self, event=None):
        """Persist independent color and controller settings per console."""
        self.read_settings()
        self.profile_store.put(self.system_key.get(), self.cfg)
        self._last_camera_pulses.clear()
        self._press_confirmation = None
        if (self.color2_enabled.get()
                and self.color2_player.get() == 'Player 2'
                and self.system_key.get() not in TWO_PLAYER_SYSTEMS):
            self.status.set(
                'This console has no two-controller mode. '
                'Route the secondary object to Player 1.'
            )
        elif self.color2_enabled.get():
            self.status.set(
                'Secondary object enabled. Turn on multiple objects per color to track more than one.'
            )
        else:
            self.status.set('Secondary object disabled; primary tracking remains active.')

    def refresh_color(self):
        self.color_text.set(
            'Primary object color  ·  #%02X%02X%02X' % tuple(self.cfg['rgb'])
        )
        self.color2_text.set(
            'Secondary object color  ·  #%02X%02X%02X' %
            tuple(self.cfg.get('rgb2', [255, 30, 180]))
        )
        from anything_plays.ui_tracking_panel import (
            refresh_color_swatches, update_secondary_controls,
        )
        refresh_color_swatches(self)
        update_secondary_controls(self)

    def geometry(self):
        if self.frame is None:
            return None
        h, w = self.frame.shape[:2]
        cw, ch = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        scale = min(cw / w, ch / h)
        dw, dh = max(1, int(w * scale)), max(1, int(h * scale))
        return ((cw - dw) // 2, (ch - dh) // 2, dw, dh, w, h)

    def xy(self, event):
        geom = self.geometry()
        if not geom:
            return None
        x, y, dw, dh, w, h = geom
        if not (x <= event.x < x + dw and y <= event.y < y + dh):
            return None
        return (min(w - 1, int((event.x - x) * w / dw)), min(h - 1, int((event.y - y) * h / dh)))

    def on_click(self, event):
        point = self.xy(event)
        if point is None:
            return
        if self.pick_mode:
            rgb = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)[point[1], point[0]]
            secondary = self.pick_mode == 'color2'
            self.cfg['rgb2' if secondary else 'rgb'] = [int(v) for v in rgb]
            self.refresh_color()
            self.pick_mode = False
            if secondary:
                self.color2_enabled.set(True)
                self.update_tracking_preferences()
                self.status.set('Secondary object color sampled. Choose its player.')
            else:
                self.status.set('Primary object color sampled. Multi-object tracking is optional.')
                sampled = getattr(self, 'calibration_color_sampled', None)
                if callable(sampled):
                    sampled()
        elif self.custom_draw_enabled.get():
            self.drag_start = point

    def on_release(self, event):
        if not self.custom_draw_enabled.get() or self.drag_start is None:
            return
        end, start = self.xy(event), self.drag_start
        self.drag_start = None
        if end is None or self.frame is None:
            return
        h, w = self.frame.shape[:2]
        x1, x2 = sorted((start[0] / w, end[0] / w))
        y1, y2 = sorted((start[1] / h, end[1] / h))
        if (x2 - x1) * (y2 - y1) > .002:
            self.cfg['zones'][self.zone_name.get()] = [x1, y1, x2, y2]

    def draw_camera(self):
        """Detect all matching fish and route every occupied zone concurrently.

        This operates only on our current webcam frame, with no global OS
        keyboard injection. An absent fish releases its held button on the
        following camera frame; STOP clears both players immediately.
        """
        # Opt-in local diagnostics measure start of processing an already
        # captured frame -> held-input handoff -> next native input snapshot.
        # Sensor exposure, webcam read() and display delay are NOT measured.
        inputs = getattr(self.emu, "inputs", None)
        # A frame can spend time in OpenCV while Stop and a new ROM session
        # happen on another thread. Bind this frame to its ORIGINAL input
        # generation before tracking begins, never at the late dispatch.
        # Other supported emulator adapters retain their historical API.
        from anything_plays.gba_emulator import Emulator
        frame_generation = (
            inputs.camera_generation()
            if isinstance(self.emu, Emulator) else None
        )
        started_at = optional_camera_latency_start(
            getattr(inputs, "_latency_enabled", False) is True
            and self.armed and self.external_input is None
            and self.camera_input_mode.get() != "Pulse (classic)"
        )
        inspector = getattr(self, "_tracking_inspector", None)
        inspect = type(inspector) is TrackingInspector
        if inspect:
            inspect_epoch = inspector.epoch
            inspect_cap = getattr(self, "cap", None)
            inspect_emu = self.emu
            inspect_armed = self.armed
            inspect_system = self.system_key.get()
            inspect_source_frame = self.frame
            outside = 0
        frame = self.frame.copy()
        h, w = frame.shape[:2]
        tol = max(1, min(90, int(self.tolerance.get())))
        area = max(5, int(self.min_area.get()))
        limit = 16 if self.multi_fish_enabled.get() else 1
        # Convert the camera frame to HSV once for both colors. HSV is
        # read-only in locate_targets(), and overlays never touch it.
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        primary = locate_targets(
            frame, self.cfg['rgb'], tol, area, max_targets=limit, hsv=hsv
        )
        from anything_plays.secondary_detection import secondary_detection
        tol2, area2, limit2 = secondary_detection(self.cfg, tol, area, limit)
        secondary = (
            locate_targets(
                frame, self.cfg.get('rgb2', [255, 30, 180]),
                tol2, area2, max_targets=limit2, hsv=hsv,
            ) if self.color2_enabled.get() else []
        )
        if inspect:
            detected_counts = (len(primary), len(secondary))
        suppressed = 0
        if self.cfg.get("cross_color_guard") is True and primary and secondary:
            primary, secondary, suppressed = suppress_cross_color_overlap(primary, secondary)
        mapping = {name: var.get() for name, var in self.mapping_vars.items()}
        secondary_mapping = self.cfg.get("mapping2")
        if not isinstance(secondary_mapping, dict):
            secondary_mapping = mapping
        secondary_zones = self.cfg.get("zones2")
        separate_geometry = isinstance(secondary_zones, dict)
        active_zones = set()
        buttons = {0: set(), 1: set()}
        # Draw contours only AFTER dispatching gameplay input. Rendering
        # decorations is optional UI work and must never delay a button
        # already detected in this camera frame.
        annotations = []
        shuffle_seen = False
        second_player_allowed = self.system_key.get() in TWO_PLAYER_SYSTEMS
        second_player_requested = self.color2_player.get() == 'Player 2'

        for tracker, matches in ((0, primary), (1, secondary)):
            # OpenCV's BGR preview: bright green for Color 1, bright
            # magenta for Color 2. The actual image used for tracking is
            # never replaced with this drawn visualization.
            contour_color = (50, 245, 90) if tracker == 0 else (220, 65, 255)
            port = 0 if tracker == 0 or not second_player_requested else 1
            valid_port = port == 0 or (
                second_player_allowed and self.external_input is None
            )
            tracker_mapping = mapping if tracker == 0 else secondary_mapping
            separate = tracker == 1 and separate_geometry
            tracker_zones = secondary_zones if separate else self.cfg["zones"]
            for center, contour in matches:
                annotations.append((center, contour, contour_color))
                zone = zone_at(
                    center, (w, h), tracker_zones, tracker_mapping,
                    self.shuffle_enabled.get() and not separate,
                )
                if zone is None:
                    if inspect:
                        outside += 1
                    continue
                active_zones.add(("secondary", zone) if separate else zone)
                if zone == 'Shuffle':
                    shuffle_seen = True
                elif valid_port:
                    button = tracker_mapping.get(zone, zone)
                    if button != DISABLED_MAPPING:
                        buttons[port].add(button)

        if inspect:
            inspector_candidates = tuple(tuple(sorted(buttons[i])) for i in (0,1))
        shuffled = False
        if not shuffle_seen:
            self._shuffle_latched = False
        if (shuffle_seen and self.armed and self.shuffle_enabled.get()
                and not self._shuffle_latched):
            self._shuffle_latched = True
            self.shuffle_zones()
            shuffled = True

        from anything_plays.press_confirmation import PressConfirmation, confirmed_frame_count
        frames = confirmed_frame_count(self.cfg.get("press_confirmation_frames"))
        pending = 0
        if self.armed and frames > 1:
            if shuffled:
                # The current observation describes the pre-shuffle layout.
                self._press_confirmation = None
                buttons = {0: set(), 1: set()}
            else:
                gate = getattr(self, "_press_confirmation", None)
                if type(gate) is not PressConfirmation:
                    gate = self._press_confirmation = PressConfirmation()
                # Context includes the active routing and layout, not camera
                # pixels. Edits and session changes revoke pending presses.
                context = (
                    frame_generation, id(self.emu), id(self.external_input),
                    self.system_key.get(), self.camera_input_mode.get(), frames,
                    second_player_requested, self.color2_enabled.get(),
                    tol, area, limit, tol2, area2, limit2,
                    tuple(self.cfg["rgb"]), tuple(self.cfg.get("rgb2", [255,30,180])),
                    self.cfg.get("cross_color_guard") is True,
                    tuple(mapping.items()), tuple(secondary_mapping.items()),
                    tuple((name, tuple(rect)) for name, rect in self.cfg["zones"].items()),
                    tuple((name, tuple(rect)) for name, rect in secondary_zones.items())
                    if separate_geometry else (),
                )
                raw_count = sum(map(len, buttons.values()))
                buttons = gate.update(buttons, frames, context)
                pending = raw_count - sum(map(len, buttons.values()))
        else:
            self._press_confirmation = None

        if self.armed:
            if self.external_input is not None:
                # Developer-only external controller bridges do not support
                # a second port. Use bounded classic pulses for P1 only.
                now = optional_camera_pulse_now()
                cooldown = max(.05, int(self.cooldown.get()) / 1000.0)
                for button in sorted(buttons[0]):
                    key = (0, button)
                    if camera_pulse_due(
                        self._last_camera_pulses.get(key), now, cooldown
                    ):
                        self.external_input.press(button, self.hold_frames.get())
                        self._last_camera_pulses[key] = now
            elif self.camera_input_mode.get() == 'Pulse (classic)':
                # Each button has an independent cooldown; multiple objects
                # trigger multiple keys on the same emulator frame.
                if frame_generation is None:
                    self.emu.set_camera_buttons((), ())
                else:
                    self.emu.set_camera_buttons((), (), generation=frame_generation)
                now = optional_camera_pulse_now()
                cooldown = max(.05, int(self.cooldown.get()) / 1000.0)
                for port in (0, 1):
                    for button in sorted(buttons[port]):
                        key = (port, button)
                        if camera_pulse_due(
                            self._last_camera_pulses.get(key), now, cooldown
                        ):
                            if frame_generation is None:
                                delivered = self.emu.press(
                                    button, self.hold_frames.get(), port=port
                                )
                            else:
                                delivered = self.emu.press(
                                    button, self.hold_frames.get(), port=port,
                                    generation=frame_generation,
                                )
                            # False means the native buffer rejected an old
                            # frame after disarm. Do not consume the cooldown
                            # for a button that was never queued. Legacy
                            # adapters may still return None on success.
                            if delivered is not False:
                                self._last_camera_pulses[key] = now
            else:
                # Continuous per-frame input with no per-fish queue growth.
                # This is the ideal mode for a tank with several moving fish.
                kwargs = (
                    {"generation": frame_generation}
                    if frame_generation is not None else {}
                )
                if started_at is not None:
                    self.emu.set_camera_buttons(
                        buttons[0], buttons[1], sample_started_at=started_at,
                        **kwargs,
                    )
                else:
                    self.emu.set_camera_buttons(buttons[0], buttons[1], **kwargs)
                self._last_camera_pulses.clear()

            if self.color2_enabled.get() and second_player_requested and (
                    not second_player_allowed or self.external_input is not None):
                message = (
                    'Secondary object cannot use Player 2 on this console/backend; '
                    'choose Player 1 or a two-controller embedded game.'
                )
            else:
                message = (
                    f'Primary objects: {len(primary)} · '
                    f'Secondary objects: {len(secondary)} · '
                    f'P1: {", ".join(sorted(buttons[0])) or "idle"} · '
                    f'P2: {", ".join(sorted(buttons[1])) or "idle"}'
                )
            if suppressed:
                message += f" · Overlap guard: {suppressed} ambiguous detections suppressed"
            if pending:
                message += f" · Confirming {pending} button(s) ({frames} frames)"
            try:
                if self.action.get() != message:
                    self.action.set(message)
            except Exception:
                # The optional action/status variable may have been
                # destroyed with a panel, or wrapped by a Tk extension.
                # A label read/write cannot disarm an otherwise healthy
                # camera-to-native input session or leak private error text.
                pass

        # Optional explanation must never interfere with input delivery.
        # Publish only after the original frame's dispatch, with native and
        # UI generation fences. No drawing, clock reads, pixels or disk I/O.
        if inspect:
            try:
                if (getattr(self, "_tracking_inspector", None) is inspector
                        and inspector.epoch == inspect_epoch
                        and getattr(self, "cap", None) is inspect_cap
                        and self.frame is inspect_source_frame
                        and self.emu is inspect_emu and self.armed == inspect_armed
                        and self.system_key.get() == inspect_system
                        and (frame_generation is None
                             or inputs.camera_generation() == frame_generation)):
                    inspector.record(
                        inspect_epoch, system=inspect_system,
                        source="camera" if inspect_cap is not None else "preview",
                        armed=bool(self.armed), primary=detected_counts[0],
                        secondary=detected_counts[1], suppressed=suppressed,
                        outside=outside, candidates=inspector_candidates,
                        eligible=tuple(tuple(sorted(buttons[i])) for i in (0,1)),
                        confirmation=frames, shuffle=shuffle_seen,
                        secondary_blocked=bool(self.color2_enabled.get()
                            and second_player_requested and
                            (not second_player_allowed or self.external_input is not None)),
                        pulse=bool(self.external_input is not None
                            or self.camera_input_mode.get() == "Pulse (classic)"),
                    )
            except Exception:
                # A diagnostic-only fault must never affect control/preview.
                clear_tracking_inspector(self)

        # Gameplay input has ALREADY been dispatched. Cosmetic overlays,
        # calibration, the OBS mirror and primary Tk preview are optional;
        # errors here may not disarm P1/P2 or stop a healthy camera.
        note = getattr(self, "calibration_note_frame", None)
        if callable(note):
            try:
                note(primary, mapping, (w, h))
            except Exception:
                pass  # No private native driver/ROM path text in UI.

        try:
            for center, contour, contour_color in annotations:
                cv2.circle(frame, center, 7, contour_color, -1)
                cv2.drawContours(frame, [contour], -1, contour_color, 2)
            frame = self.render_zones(frame, active_zones)
        except Exception:
            # The already-dispatched controls remain valid; draw an
            # unannotated frame instead of exposing partial overlays.
            try:
                frame = self.frame.copy()
            except Exception:
                self._clear_failed_camera_preview()
                clear = getattr(self, "stream_clear_camera", None)
                if callable(clear):
                    try:
                        clear()
                    except Exception:
                        pass
                return

        if getattr(self, "_stream_output_window", None) is not None:
            try:
                self.stream_camera_snapshot(frame)
            except Exception:
                # A failed OBS-only mirror must not stop the primary camera
                # or leave an old private snapshot visible in capture.
                clear = getattr(self, "stream_clear_camera", None)
                if callable(clear):
                    try:
                        clear()
                    except Exception:
                        pass

        try:
            geom = self.geometry()
            if geom:
                x, y, dw, dh, _, _ = geom
                rgb = cv2.cvtColor(cv2.resize(frame, (dw, dh)),
                                   cv2.COLOR_BGR2RGB)
                image = Image.fromarray(rgb)
                photo = self.camera_photo
                if (photo is None or photo.width() != dw or
                        photo.height() != dh):
                    # Reuse the Tcl image buffer while dimensions are
                    # stable, bounding native allocations in long sessions.
                    photo = ImageTk.PhotoImage(image)
                else:
                    photo.paste(image)
                item = getattr(self, "_camera_canvas_item", None)
                if item is None or not self.canvas.type(item):
                    self.canvas.delete("all")
                    item = self.canvas.create_image(
                        x, y, anchor="nw", image=photo
                    )
                    self._camera_canvas_item = item
                else:
                    self.canvas.coords(item, x, y)
                    self.canvas.itemconfigure(item, image=photo)
                self.camera_photo = photo
        except Exception:
            # Main preview/PIL/Tk errors are cosmetic, not capture faults.
            # Revoke stale pixels and retry on the next real camera frame.
            self._clear_failed_camera_preview()

    def _clear_failed_camera_preview(self):
        """Clear failed preview pixels only, never disarm gameplay input."""
        self.camera_photo = None
        self._camera_canvas_item = None
        canvas = getattr(self, "canvas", None)
        if canvas is not None:
            try:
                canvas.delete("all")
            except Exception:
                pass
