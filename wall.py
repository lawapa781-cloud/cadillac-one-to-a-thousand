"""Load a local album, rank by colour and distance, build the two print layers."""
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from sheets import images, read, split

ROOT = Path(__file__).resolve().parent
ROWS, COLS = 26, 40
# (column, row, onset). Coordinates are zero-based.
LIVE = [(20, 8, 0), (20, 7, 4.17), (19, 8, 4.39), (21, 8, 5.86),
        (20, 9, 5.45), (19, 7, 4.63), (21, 7, 6.), (19, 9, 5.60), (21, 9, 6.27)]
PALETTE = dict(G=(178, 123, 65), K=(29, 26, 29), R=(135, 40, 41),
               B=(42, 74, 121), W=(203, 206, 211))


def fit(rgb, h):
    """Centre crop to 3:2 and downsample with area filtering."""
    y, x = rgb.shape[:2]
    d = min(y, x*2//3)
    if d < 2:
        raise ValueError("照片尺寸过小。")
    a, b = (x-d*3//2)//2, (y-d)//2
    crop = rgb[b:b+d, a:a+d*3//2]
    return cv2.resize(crop, (h*3//2, h), interpolation=cv2.INTER_AREA if d > h else cv2.INTER_CUBIC)


def zones():
    y, x = np.indices((ROWS, COLS))
    grid = np.where(y < 12,
        np.where(x < 20, np.where((y >= 6) & (y < 9), "K", "G"),
                 np.where(x < 27, np.where(y < 8, "R", "B"),
                          np.where(y < 6, "B", np.where(y == 6, "W", "R")))),
        np.where(x >= 20, np.where((y >= 16) & (y < 20), "K", "G"),
                 np.where(x < 13, np.where(y < 17, "R", "B"),
                          np.where(y == 12, "W", np.where(y < 17, "B", "R")))))
    return np.array([[PALETTE[k] for k in row] for row in grid], np.float32)


def shapes(logo, scale=24):
    """Return two masks in wall coordinates and colour targets for the photos."""
    h, w = ROWS*scale, 60*scale
    target = zones()
    if logo and logo.exists():
        with Image.open(logo) as im:
            rgba = im.convert("RGBA")
            if rgba.getextrema()[3][0] >= 128 or rgba.getextrema()[3][1] < 128:
                raise ValueError("logo.png 需同时有透明背景和不透明图案。")
            rgba = ImageOps.contain(rgba.crop(rgba.getchannel("A").getbbox()),
                                    (w-2*scale, h-scale), Image.Resampling.LANCZOS)
        sheet = np.zeros((h, w, 4), np.uint8)
        y, x = (h-rgba.height)//2, (w-rgba.width)//2
        sheet[y:y+rgba.height, x:x+rgba.width] = np.asarray(rgba)
        alpha = sheet[:, :, 3].astype(np.float32) / 255
        weight = cv2.resize(alpha, (COLS, ROWS), interpolation=cv2.INTER_AREA)
        sums = cv2.resize(sheet[:, :, :3] * alpha[..., None], (COLS, ROWS),
                          interpolation=cv2.INTER_AREA)
        target = np.where(weight[..., None] > .025, sums/np.maximum(weight[..., None], .025),
                          np.array([72, 80, 86], np.float32))
        outside = (alpha >= .5).astype(np.uint8)*255
        return outside, outside.copy(), target
    # Smooth intersections of the top, shoulders, side and point, in photo heights.
    def rounded(a, b, k):
        return np.minimum(a, b) - (.25 / k)*np.maximum(0, k-abs(a-b))**2
    y, x = np.indices((h, w), dtype=np.float32)/scale
    x = abs(x-30)
    def shield(top, tip, shoulder, slope, side, taper, rise, radius):
        a = (shoulder - slope*(y-top) - x) / np.hypot(1, slope)
        b = (side - taper*(y-6) - x) / np.hypot(1, taper)
        c = (tip - y - rise*x) / np.hypot(1, rise)
        edge = rounded(-rounded(-a, -b, .10), c, radius)
        return ((y >= top) & (edge >= 0)).astype(np.uint8)*255
    return (shield(.26, 25.72, 28.78, .716, 24.67, .202, .251, 3.24),
            shield(3, 24.50, 23.96, .668, 21.956, .204, .260, 2.73), target)


def example():
    """A small demo reuses only the eight frames printed in the guide."""
    board = read(ROOT / "references/storyboard.jpg")
    def frame(n):
        y, x = 6+402*(n//2), 6+710*(n%2)
        return board[y:y+396, x:x+704]
    far, mid = frame(5), frame(2)
    sample = []
    for r in range(ROWS):
        for c in range(COLS):
            x, y = round(33+15.94*c), round(36+10.63*r)
            sample.append((f"demo-{r}-{c}", far[y+1:y+10, x+1:x+15]))
    close = {0: cv2.copyMakeBorder(frame(0), 37, 37, 0, 0, cv2.BORDER_REPLICATE)}
    for i, (c, r, _) in enumerate(LIVE[1:], 1):
        x, y = round(297.49+(c-20)*112.03), round(162.59+(r-8)*74.69)
        close[i] = mid[y+2:y+72, x+3:x+109]
    return sample, close


def demo_details(wall):
    # Use the larger thumbnails of the intermediate shots at medium distance.
    board = read(ROOT / "references/storyboard.jpg")
    for origin, left, top, step in [((6, 810), 347.57, 113.94, 18.59),
                                    ((716, 408), 320.89, 117.65, 54.665)]:
        ox, oy = origin
        for r in range(ROWS):
            for c in range(COLS):
                x, y = round(left+(c-20)*step*1.5), round(top+(r-8)*step)
                w, h = round(step*1.5), round(step)
                if x < 0 or y < 0 or x+w >= 704 or y+h >= 396:
                    continue
                tile = board[oy+y+2:oy+y+h-2, ox+x+2:ox+x+w-2]
                if tile.mean() > 16:
                    wall[r*48:r*48+48, c*72:c*72+72] = fit(tile, 48)


def album(folder, out, cfg):
    if folder is None:
        return example()
    margin = int(cfg.get("margin", 3))
    if not 0 <= margin <= 50:
        raise ValueError("margin 应为 0 至 50 之间的整数。")
    shots, reports, close = [], {}, {}
    for p in images(folder / "photos"):
        shots.append((p.relative_to(folder).as_posix(), fit(read(p), 144)))
    for p in images(folder / "sheets"):
        cells, report = split(p, margin)
        key = p.relative_to(folder).as_posix()
        reports[key] = report
        if report["review"]:
            print("请复核拼图接缝", key, flush=True)
            review_dir = out / "review"
            review_dir.mkdir(exist_ok=True)
            report["contact"] = f"review/{len(reports):03}.jpg"
            contact = np.full((4*164, 4*244, 3), 35, np.uint8)
            for j, cell in enumerate(cells):
                x, y = j % 4 * 244, j // 4 * 164
                contact[y:y+160, x:x+240] = fit(cell, 160)
            Image.fromarray(contact).save(out/report["contact"], quality=93)
        for n, rgb in enumerate(cells, 1):
            shots.append((f"{key}#{n:02}", fit(rgb, 144)))
    save(out / "seams.json", reports)
    if not shots:
        raise ValueError("请放入 photos/ 单张照片或 sheets/ 的 4×4 拼图。试跑请用 --demo。")
    for p in images(folder / "focus"):
        if p.stem in {f"{n:02}" for n in range(1, 10)}:
            i = int(p.stem)-1
            close[i] = fit(read(p), 1440 if i == 0 else 480)
    if 0 not in close:
        allowed = [(name, tile) for name, tile in shots if name not in cfg.get("exclude", [])]
        if not allowed:
            raise ValueError("全部照片已排除。")
        name, first = allowed[0]
        close[0] = fit(read(folder/name), 1440) if name.startswith("photos/") else first
        print("未指定 focus/01，使用第一张可用素材做底图。")
    return shots, close


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf8")


def images_for_index(folder, i):
    return any(p.stem == f"{i+1:02}" for p in images(folder/"focus"))


def make_wall(folder, out, cfg):
    rng = np.random.default_rng(int(cfg["seed"]))
    shots, close = album(folder, out, cfg)
    outer, inner, target = shapes(folder / "logo.png" if folder else None)
    tiles = [fit(rgb, 48) for _, rgb in shots]
    means = np.array([rgb.mean((0, 1)) for rgb in tiles], dtype=np.float32)
    uses = np.zeros(len(tiles), int)
    log = []
    skip = set(cfg.get("exclude", []))
    fixed = set(cfg.get("no_mirror", []))
    banned = np.array([name in skip for name, _ in shots])
    if banned.all():
        raise ValueError("全部照片已排除。")
    def place(mapping, active, layer):
        result = np.zeros((ROWS*48, COLS*72, 3), np.uint8)
        recent = []
        for r, c in sorted(zip(*np.nonzero(active)), key=lambda p: np.hypot(p[0]-8, (p[1]-20)*1.5)):
            score = np.linalg.norm(means - mapping[r, c], axis=1) + 6*uses
            score += rng.uniform(0, 11, len(tiles))
            for x, y, idx in recent:
                dist = (c-x)**2*2.25 + (r-y)**2
                if dist < 36:
                    score[idx] += 500 if dist < 4 else (36-dist)*2
            score[banned] = np.inf
            idx = int(score.argmin())
            key = shots[idx][0]
            flip = bool(cfg["mirror"] and uses[idx] % 2 and key not in fixed)
            tile = tiles[idx][:, ::-1] if flip else tiles[idx]
            result[r*48:(r+1)*48, c*72:(c+1)*72] = tile
            recent.append((int(c), int(r), idx))
            uses[idx] += 1
            log.append([layer, int(r+1), int(c+1), key, flip])
        return result
    wall = place(target, np.ones((ROWS, COLS), bool), "wall")
    if folder is None:
        demo_details(wall)
    band = cv2.subtract(outer, inner)
    active = cv2.resize(band, (COLS, ROWS), interpolation=cv2.INTER_AREA) > 0
    rim = place(np.full_like(target, PALETTE["W"]), active, "rim") if active.any() else None
    for i, (c, r, _) in enumerate(LIVE):
        if folder and (folder/"clips"/f"{i+1:02}.mp4").is_file() and not images_for_index(folder, i):
            cap = cv2.VideoCapture(str(folder/"clips"/f"{i+1:02}.mp4"))
            ok, first = cap.read()
            cap.release()
            if ok:
                close[i] = fit(cv2.cvtColor(first, cv2.COLOR_BGR2RGB), 480)
        if i in close:
            wall[r*48:(r+1)*48, c*72:(c+1)*72] = fit(close[i], 48)
    save(out / "layout.json", dict(columns=["layer","row","column","source","mirror"],
                                    placements=log, focus=[i+1 for i in close]))
    print(f"{len(shots)} 张候选，实际选中 {np.count_nonzero(uses)} 张，"
          f"{len(log)} 个底图格位（含边框），另有 {len(close)} 张近景。", flush=True)
    return wall, rim, outer, inner, close
