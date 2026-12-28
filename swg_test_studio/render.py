"""Pure RGB24 checks for one approved client surface.

Frames are (width, height, bytes), tightly packed in top-down RGB order.
The caller binds the reference, surface identity, timing and authorization.
Only compare(...)["verdict"] == "match" satisfies an assertion.
"""

__all__ = ("baseline", "compare")


def _integers(value, size):
    return (type(value) in (tuple, list) and len(value) == size
            and all(type(n) is int for n in value))


def _bounds(width, height, region):
    if (type(width) is not int or type(height) is not int
            or width <= 0 or height <= 0 or not _integers(region, 4)):
        return False
    x, y, w, h = region
    return (0 <= x < width and 0 <= y < height
            and 0 < w <= width - x and 0 < h <= height - y)


def _visible(rgb, tolerance):
    # Require spatial contrast in at least one channel at the requested
    # sensitivity. A solid color (even a non-grey one) carries no panel detail.
    for channel, allowance in enumerate(tolerance):
        samples = rgb[channel::3]
        if max(samples) - min(samples) > allowance:
            return True
    return False


def _crop(frame, region):
    if type(frame) is not tuple or len(frame) != 3:
        return None
    width, height, rgb = frame
    if (not _bounds(width, height, region) or type(rgb) is not bytes
            or width > len(rgb) // 3 or height > len(rgb) // 3
            or len(rgb) != 3 * width * height):
        return None
    x, y, w, h = region
    stride = 3 * width
    start = y * stride + 3 * x
    row_bytes = 3 * w
    if w == width:
        return rgb[start:start + h * stride]
    result = bytearray(row_bytes * h)
    for row in range(h):
        offset = start + row * stride
        result[row * row_bytes:(row + 1) * row_bytes] = rgb[offset:offset + row_bytes]
    return bytes(result)


def baseline(frame, region):
    """Extract (width, height, region, crop_bytes) or None. Grants no approval."""
    pixels = _crop(frame, region)
    if pixels is None or not _visible(pixels, (0, 0, 0)):
        return None
    return frame[0], frame[1], tuple(region), pixels


def compare(frame, reference, *, region, tolerance, expect, max_same, min_changed):
    """Compare a panel with a bound reference, or an after frame with a before crop.

    Region is (x, y, width, height). Count a pixel once if the absolute delta
    in any channel exceeds its corresponding (red, green, blue) allowance.
    Positive and negative assertions share the same validity and ambiguity rules.
    """
    invalid = {"verdict": "invalid", "changed": None, "pixels": None}
    if (type(reference) is not tuple or len(reference) != 4
            or type(frame) is not tuple or len(frame) != 3
            or type(expect) is not str or expect not in ("same", "changed")
            or not _integers(tolerance, 3) or not all(0 <= n <= 255 for n in tolerance)
            or type(max_same) is not int or type(min_changed) is not int):
        return invalid
    width, height, area, approved = reference
    if (not _bounds(width, height, area) or not _integers(region, 4)
            or tuple(region) != tuple(area) or not _bounds(frame[0], frame[1], region)
            or frame[:2] != (width, height) or type(approved) is not bytes):
        return invalid
    if (area[2] > len(approved) // 3 or area[3] > len(approved) // 3):
        return invalid
    total = area[2] * area[3]
    if len(approved) != 3 * total or not 0 <= max_same < min_changed <= total:
        return invalid
    current = _crop(frame, region)
    if current is None or not _visible(approved, tolerance) or not _visible(current, tolerance):
        return invalid

    red, green, blue = tolerance
    changed = 0
    if current != approved:
        for i in range(0, len(approved), 3):
            if (abs(current[i] - approved[i]) > red
                    or abs(current[i + 1] - approved[i + 1]) > green
                    or abs(current[i + 2] - approved[i + 2]) > blue):
                changed += 1
    if changed <= max_same:
        observed = "same"
    elif changed >= min_changed:
        observed = "changed"
    else:
        return {"verdict": "ambiguous", "changed": changed, "pixels": total}
    verdict = "match" if observed == expect else "mismatch"
    return {"verdict": verdict, "changed": changed, "pixels": total}
