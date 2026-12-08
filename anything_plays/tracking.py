"""Pure camera-frame analysis for color tracking and input-zone hit testing.

This module never opens cameras or presses buttons. Keeping recognition separate
from side effects makes a dropped frame or a tracking regression testable.
"""

import cv2
import numpy as np

from anything_plays.system_profiles import DISABLED_MAPPING


MAX_TRACKED_OBJECTS = 16


def _hsv_color_mask(hsv, rgb, tolerance):
    """Return the exact legacy color mask with bounded uint8 intermediates.

    OpenCV's inRange evaluates hue/saturation/value together in native code.
    The previous three int16 channel copies, three distance arrays and
    boolean merge all scaled with camera resolution. Hue still wraps at
    red's 0/179 boundary; saturation and value thresholds are unchanged.
    This is a detector optimization, not a changed tracking sensitivity.
    """
    target = cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0, 0]
    hue, saturation, value = (int(channel) for channel in target)
    radius = tolerance // 2 + 1
    s_delta = max(35, tolerance * 3)
    v_delta = max(45, tolerance * 4)
    s_lo, s_hi = max(0, saturation - s_delta), min(255, saturation + s_delta)
    v_lo, v_hi = max(0, value - v_delta), min(255, value + v_delta)

    def segment(lo, hi):
        return cv2.inRange(hsv, (lo, s_lo, v_lo), (hi, s_hi, v_hi))

    if radius < 0:
        return np.zeros(hsv.shape[:2], dtype=np.uint8)
    if radius >= 90:
        return segment(0, 179)
    lo, hi = hue - radius, hue + radius
    if lo < 0:
        return cv2.bitwise_or(segment(0, hi), segment(lo + 180, 179))
    if hi > 179:
        return cv2.bitwise_or(segment(lo, 179), segment(0, hi - 180))
    return segment(lo, hi)


def locate_targets(frame, rgb, tolerance, min_area, *,
                   max_targets=MAX_TRACKED_OBJECTS, hsv=None):
    """Find multiple *independent* matching fish, not only the largest one.

    Each connected color component is a separate fish. Sort by area so noise
    cannot flood the input buffer; cap tracking to 16 objects per color.
    Coordinates and contour data belong to the supplied, unmodified frame.
    Hue distance wraps safely around red's HSV boundary. An optional
    precomputed HSV frame lets dual-color tracking reuse one BGR conversion;
    the single-color and legacy callers retain identical behavior.
    """
    limit = max(1, min(MAX_TRACKED_OBJECTS, int(max_targets)))
    if hsv is None:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = _hsv_color_mask(hsv, rgb, tolerance)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    eligible = (contour for contour in contours
                if cv2.contourArea(contour) >= min_area)
    matches = []
    for contour in sorted(eligible, key=cv2.contourArea, reverse=True)[:limit]:
        moments = cv2.moments(contour)
        if not moments["m00"]:
            continue
        center = (
            int(moments["m10"] / moments["m00"]),
            int(moments["m01"] / moments["m00"]),
        )
        matches.append((center, contour))
    return matches


def locate_target(frame, rgb, tolerance, min_area):
    """Backward-compatible largest-fish API for old saved profiles/tests."""
    matches = locate_targets(frame, rgb, tolerance, min_area, max_targets=1)
    return matches[0] if matches else (None, None)

def zone_at(center, frame_size, zones, mapping, shuffle_enabled):
    """Return the first enabled zone containing *center* (including edges).

    ``mapping`` contains effective button names or ``(None)``. The ordering
    of ``zones`` is preserved to match previously saved overlapping layouts.
    """
    if center is None:
        return None
    width, height = frame_size
    if width <= 0 or height <= 0:
        return None
    x, y = center[0] / width, center[1] / height
    for name, (left, top, right, bottom) in zones.items():
        if name == "Shuffle" and not shuffle_enabled:
            continue
        if name != "Shuffle" and mapping.get(name, name) == DISABLED_MAPPING:
            continue
        if left <= x <= right and top <= y <= bottom:
            return name
    return None


def suppress_cross_color_overlap(primary, secondary):
    """Suppress both detections when their shapes strongly suggest one target.

    This conservative, opt-in heuristic does not claim persistent object
    identity. Bounding-box overlap and mutual center containment distinguish
    obvious double detections from nearby independent objects. Work is
    bounded by the existing per-color target limit; no full-frame masks,
    image copies, or historical camera data are retained.
    """
    one, two = tuple(primary), tuple(secondary)
    if not one or not two:
        return list(one), list(two), 0

    def describe(match):
        center, contour = match
        x,y,w,h = cv2.boundingRect(contour)
        return center, contour, (x,y,x+w,y+h), w*h, min(w,h)

    a = [describe(match) for match in one]
    b = [describe(match) for match in two]
    blocked_one, blocked_two = set(), set()
    for i, (ca, contour_a, ra, area_a, span_a) in enumerate(a):
        for j, (cb, contour_b, rb, area_b, span_b) in enumerate(b):
            if not area_a or not area_b:
                continue
            overlap = (max(0,min(ra[2],rb[2])-max(ra[0],rb[0]))
                       * max(0,min(ra[3],rb[3])-max(ra[1],rb[1])))
            if overlap < .70 * min(area_a,area_b):
                continue
            dx,dy = ca[0]-cb[0],ca[1]-cb[1]
            if dx*dx+dy*dy > (.45*min(span_a,span_b))**2:
                continue
            if (cv2.pointPolygonTest(contour_a, tuple(map(float,cb)), False) < 0
                    or cv2.pointPolygonTest(contour_b, tuple(map(float,ca)), False) < 0):
                continue
            blocked_one.add(i)
            blocked_two.add(j)
    return ([match for i,match in enumerate(one) if i not in blocked_one],
            [match for j,match in enumerate(two) if j not in blocked_two],
            len(blocked_one)+len(blocked_two))
