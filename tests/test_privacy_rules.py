import io

import numpy as np
from PIL import Image

from app.privacy import blur_faces, filter_photo
from app.rules import DEFAULT_RULE, load_rules, search


def test_blur_changes_only_the_box():
    rng = np.random.default_rng(0)
    img = rng.integers(0, 255, (200, 200, 3), dtype=np.uint8)
    out = blur_faces(img, [(80, 80, 40, 40)])
    assert not np.array_equal(out[80:120, 80:120], img[80:120, 80:120])
    assert np.array_equal(out[:40, :40], img[:40, :40])


def test_filter_strips_metadata_and_reads_time():
    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9003] = "2026:07:14 13:05:00"
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), "gray").save(buf, "JPEG", exif=exif)
    p = filter_photo(buf.getvalue())
    assert p.exif_time == "2026-07-14T13:05:00"
    assert not Image.open(io.BytesIO(p.jpeg)).getexif()


def test_rule_library():
    rules = load_rules()
    for rid in DEFAULT_RULE.values():
        assert rid in rules, rid
    assert search("helmet hard hat")[0].rule_id == "DM-PPE-01"
