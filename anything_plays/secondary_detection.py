"""Independent secondary detection limits and read-only sample analysis."""
SECONDARY_FIELDS = frozenset(("tolerance", "min_area", "max_targets"))


def validate_secondary_detection(value):
    """Require a complete, bounded configuration; no silent partial overrides."""
    if type(value) is not dict or set(value) != SECONDARY_FIELDS:
        raise ValueError("Invalid secondary detection settings.")
    for key, minimum, maximum in (
        ("tolerance", 1, 90), ("min_area", 5, 50000), ("max_targets", 1, 16),
    ):
        if type(value[key]) is not int or not minimum <= value[key] <= maximum:
            raise ValueError("Invalid secondary detection " + key + ".")
    return dict(value)


def secondary_detection(profile, tolerance, min_area, max_targets):
    """Legacy profiles inherit all primary settings; invalid overrides do too."""
    try:
        settings = validate_secondary_detection(profile.get("secondary_detection"))
    except ValueError:
        return tolerance, min_area, max_targets
    return settings["tolerance"], settings["min_area"], settings["max_targets"]


def sample_detection(frame, primary_rgb, secondary_rgb, primary, candidate, *, guard=False):
    """Compare two detection configurations on one local frame.

    Return only aggregate counts. Never mutate the caller's frame, store pixels,
    dispatch inputs, write files or open a camera.
    """
    import cv2
    from anything_plays.tracking import locate_targets, suppress_cross_color_overlap
    if (frame is None or getattr(frame, "ndim", 0) != 3
            or frame.shape[2] != 3 or not frame.size
            or str(frame.dtype) != "uint8"):
        raise ValueError("A valid camera or reference image is required.")
    if frame.shape[0] * frame.shape[1] > 4096 * 4096:
        raise ValueError("Sample image exceeds the analysis size limit.")
    candidate = validate_secondary_detection(candidate)
    pt, pa, pl = primary
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    one = locate_targets(frame, primary_rgb, pt, pa, max_targets=pl, hsv=hsv)
    inherited = locate_targets(frame, secondary_rgb, pt, pa, max_targets=pl, hsv=hsv)
    two = locate_targets(frame, secondary_rgb, candidate["tolerance"], candidate["min_area"],
                         max_targets=candidate["max_targets"], hsv=hsv)
    result = {"primary": len(one), "inherited_secondary": len(inherited),
              "candidate_secondary": len(two), "candidate_after_guard": len(two),
              "primary_after_guard": len(one), "suppressed": 0}
    if guard:
        a, b, count = suppress_cross_color_overlap(one, two)
        result.update(candidate_after_guard=len(b), primary_after_guard=len(a),
                      suppressed=count)
    return result
