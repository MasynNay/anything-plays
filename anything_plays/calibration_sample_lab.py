"""Bounded, user-annotated calibration experiments on a single local image."""
from dataclasses import dataclass
import math

MAX_SAMPLE_PIXELS = 1920 * 1080
MAX_CANDIDATES = 24


@dataclass(frozen=True)
class SampleResult:
    tolerance: int
    min_area: int
    target_hit: bool
    other_matches: int
    visible_matches: int
    capped_matches: int


def sample_candidates(tolerance, min_area):
    if (type(tolerance) is not int or not 1 <= tolerance <= 90
            or type(min_area) is not int or not 5 <= min_area <= 50000):
        raise ValueError("Invalid current detection settings.")
    tolerances = sorted({max(1,min(90,tolerance+d)) for d in (-12,-6,0,6,12,24)})
    areas = sorted({max(5,min(50000,round(min_area*f))) for f in (.5,1,2,4)})
    return tuple((t,a) for t in tolerances for a in areas)


def evaluate_sample(frame, rgb, point, tolerance, min_area, max_targets):
    """Evaluate up to 24 settings with at most six full detector passes.

    Area filtering after descending-area ordering is equivalent to filtering
    before truncation to the same cap. Only sixteen matches per tolerance
    are retained temporarily, so counts are capped observations, not a
    census of every matching component. Nothing is dispatched or persisted.
    """
    import cv2
    from anything_plays.tracking import locate_targets
    if (getattr(frame,"ndim",0) != 3 or frame.shape[2] != 3
            or not frame.size or str(frame.dtype) != "uint8"
            or frame.shape[0]*frame.shape[1] > MAX_SAMPLE_PIXELS):
        raise ValueError("Use a valid sample of 1080p pixel count or less.")
    if (not isinstance(rgb,(tuple,list)) or len(rgb)!=3
            or any(type(c) is not int or not 0<=c<=255 for c in rgb)):
        raise ValueError("Invalid target color.")
    if (not isinstance(point,(tuple,list)) or len(point)!=2
            or any(type(v) not in (float,int) or not math.isfinite(v) for v in point)
            or not 0<=point[0]<frame.shape[1] or not 0<=point[1]<frame.shape[0]):
        raise ValueError("Select a point inside the sample.")
    if type(max_targets) is not int or not 1<=max_targets<=16:
        raise ValueError("Invalid detection limit.")
    candidates = sample_candidates(tolerance,min_area)
    hsv = cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
    rows = []
    for tol in sorted({t for t,_ in candidates}):
        areas = [a for t,a in candidates if t==tol]
        detections = locate_targets(frame,rgb,tol,min(areas),max_targets=16,hsv=hsv)
        measured = [(cv2.contourArea(contour),
                     cv2.pointPolygonTest(contour,tuple(map(float,point)),False)>=0)
                    for _,contour in detections]
        for area in areas:
            eligible = [hit for size,hit in measured if size>=area]
            live = eligible[:max_targets]
            rows.append(SampleResult(tol,area,any(live),
                sum(not hit for hit in eligible),len(live),len(eligible)))
    return tuple(rows)


def suggest_sample(rows, current_tolerance, current_area):
    """Prefer a visible marked target, fewer other matches, then minimal edits.

    Never recommend a setting without a marked target hit. A recommendation
    describes this sample only and cannot establish real-world accuracy.
    """
    hits = [row for row in rows if row.target_hit]
    if not hits:
        return None
    return min(hits,key=lambda row:(
        row.other_matches,
        abs(row.tolerance-current_tolerance),
        abs(row.min_area-current_area),
        row.tolerance,
        row.min_area,
    ))
