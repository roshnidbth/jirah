import cv2, numpy as np
from jirah import page as P


def paper():
    im = np.full((800, 1200, 3), 245, np.uint8)
    [
        cv2.putText(im, t, at, cv2.FONT_HERSHEY_SIMPLEX, 0.9, (30, 30, 30), 2, cv2.LINE_AA)
        for t, at in (
            ("Account No.", (80, 200)),
            ("77273094224362", (420, 200)),
            ("IFSC", (80, 270)),
            ("NVGB0979565", (420, 270)),
        )
    ]
    cv2.line(im, (60, 225), (1140, 225), (120, 120, 120), 1)
    return im


def test_a_point_grows_into_the_whole_value_and_no_further():
    box, ink = P.ink_box(cv2.cvtColor(paper(), cv2.COLOR_BGR2GRAY), 520, 190, chars=14)
    assert ink
    assert 405 <= box[0] <= 425 and 640 <= box[2] <= 690 and box[1] > 160 and box[3] < 225


def test_blank_paper_is_noticed():
    assert P.ink_box(cv2.cvtColor(paper(), cv2.COLOR_BGR2GRAY), 900, 600)[1] is False


def test_covering_removes_the_value_and_nothing_else():
    im = paper()
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    box, _ = P.ink_box(g, 520, 190, chars=14)
    out = P.cover(im, box)
    x0, y0, x1, y1 = box
    assert np.ptp(out[y0:y1, x0:x1]) == 0
    out[y0:y1, x0:x1] = im[y0:y1, x0:x1]
    assert (out == im).all()


def test_every_spot_is_shown_together_with_its_label():
    im = paper()
    boxes = [P.ink_box(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 520, y, chars=14)[0] for y in (190, 260)]
    areas = P.neighbourhoods(im.shape, boxes)
    assert sorted(k for _, mine, _ in areas for k in mine) == [0, 1]
    for area, mine, _ in areas:
        assert all(
            area[0] <= 80 and area[1] <= boxes[k][1] and area[2] >= boxes[k][2] and area[3] >= boxes[k][3] for k in mine
        )


def test_a_leaning_page_is_turned_straight():
    im = np.full((900, 1200, 3), 240, np.uint8)
    for k in range(12):
        cv2.putText(
            im,
            f"Field number {k}          value {k * 7919}",
            (120, 90 + 62 * k),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (30, 30, 30),
            2,
            cv2.LINE_AA,
        )
    assert P.straighten(im)[0] is im  # a level page is left alone
    H = cv2.getPerspectiveTransform(
        np.float32([[0, 0], [1200, 0], [1200, 900], [0, 900]]),
        np.float32([[90, 10], [1230, 130], [1160, 1000], [20, 960]]),
    )
    photo = cv2.warpPerspective(im, H, (1300, 1050), borderValue=(90, 100, 110))
    flat, T = P.straighten(photo)
    for k in range(12):
        (_, a), (_, b) = P.move(P.move([(130, 80 + 62 * k), (900, 80 + 62 * k)], H), T)
        assert abs(a - b) < 9, (k, a, b)
    assert np.allclose(P.move(P.move([(300, 200)], T), np.linalg.inv(T)), [(300, 200)])


def test_a_clean_copy_loses_the_stamp_but_not_the_print_or_the_handwriting():
    im = paper()
    before = im.copy()
    cv2.putText(im, "Asha Devi", (420, 420), cv2.FONT_HERSHEY_SCRIPT_SIMPLEX, 1.4, (150, 60, 20), 2, cv2.LINE_AA)
    hand = im.copy()
    cv2.circle(im, (560, 200), 90, (150, 40, 80), 6, cv2.LINE_AA)
    cv2.circle(im, (560, 200), 70, (150, 40, 80), 3, cv2.LINE_AA)
    copy, T, done = P.clean(im)
    assert "stamps taken off the print" in done
    look = lambda x: cv2.warpPerspective(copy, np.linalg.inv(T), (x.shape[1], x.shape[0]))
    flat = look(im).max(2).astype(int)
    print_ = before.max(2) < 60
    ring = (im.astype(int) != hand.astype(int)).any(2) & (before.min(2) > 200)
    assert flat[print_].mean() < 110 and flat[ring].mean() > 200
    pen = (hand.astype(int) != before.astype(int)).any(2) & (hand.min(2) < 60)
    assert look(im)[pen].min(1).mean() < 120


def test_a_clean_copy_of_a_dark_blurred_photo_is_bright_and_sharper():
    im = paper()
    shade = np.linspace(0.35, 0.8, 1200)[None, :, None]
    dark = cv2.GaussianBlur((im * shade).astype(np.uint8), (0, 0), 2.5)
    copy, T, done = P.clean(dark)
    assert {"evenly lit", "sharpened"} <= set(done)
    assert np.median(copy) > 235
    edge = lambda x: np.percentile(np.abs(np.diff(x[..., 1].astype(int), axis=1)), 99.8)
    assert edge(copy) > 1.5 * edge(dark)


def test_a_clean_page_is_left_almost_alone():
    im = np.full((1000, 1500, 3), 250, np.uint8)
    [
        cv2.putText(
            im,
            f"Field number {k}          value {k * 7919}",
            (120, 90 + 62 * k),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (30, 30, 30),
            2,
        )
        for k in range(12)
    ]
    copy, T, done = P.clean(im)
    assert done == [] and np.allclose(T, np.eye(3)) and np.abs(copy.astype(int) - im).mean() < 12


def test_fold_shadows_go_and_print_stays():
    im = np.full((900, 1400, 3), 250, np.uint8)
    [
        cv2.putText(
            im,
            f"Account number {k}: 7727 3094 2243 6{k}",
            (90, 120 + 75 * k),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (25, 25, 25),
            2,
            cv2.LINE_AA,
        )
        for k in range(9)
    ]
    cv2.line(im, (80, 60), (1320, 60), (30, 30, 30), 5)
    x, y = np.arange(1400), np.arange(900)
    fold = np.maximum(np.exp(-(((x - 1000) / 7) ** 2))[None], np.exp(-(((y - 230) / 7) ** 2))[:, None]) * 0.6
    ring = np.exp(-(((np.hypot(x[None] - 500, y[:, None] - 600) - 160) / 9) ** 2)) * 0.5
    worn = np.clip(im * (1 - fold[..., None]), 0, 255)
    worn = np.clip(worn * (1 - ring[..., None]) + np.array([70, 110, 150]) * ring[..., None], 0, 255).astype(np.uint8)
    copy, _, done = P.clean(worn)
    assert "fold shadows and stains lightened" in done
    bare = cv2.erode((im.min(2) > 240).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    band, print_ = bare & (np.maximum(fold, ring) > 0.3), im.max(2) < 60
    assert 250 - copy[band].mean() < 0.45 * (250 - worn[band].mean())
    assert copy[print_].mean() < 75  # most of the shade is gone, the print is still dark
    same, _, done = P.clean(im)
    assert not done and np.abs(same.astype(int) - im).max() <= 6  # a printed line is not a shadow
