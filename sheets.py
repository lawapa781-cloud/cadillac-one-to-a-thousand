"""Find the seams of a 4 x 4 sheet. Model coefficients from the original project."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

MODEL = json.loads((Path(__file__).parent / "references/grid-model.json").read_text("utf8"))
SUFFIX = {".png", ".jpg", ".jpeg", ".webp"}


def images(folder):
    return sorted(p for p in folder.rglob("*") if p.is_file()
                  and p.suffix.lower() in SUFFIX and not p.name.startswith("."))


def read(path):
    with Image.open(path) as im:
        return np.asarray(ImageOps.exif_transpose(im).convert("RGB"))


def classify(block, x):
    """Test all candidate seam columns against texture on both sides."""
    def delta(i, j):
        return np.abs(block[:, x+i] - block[:, x+j]).mean(axis=-1)
    v = delta(-1, 0)
    left, right = delta(-2, -1), delta(0, 1)
    noise = (left + right + delta(-3, -2) + delta(1, 2)) / 4
    features = [np.minimum(v / 80, 1), np.minimum(delta(-2, 1) / 80, 1),
                v > noise * 1.4 + 3, v > 18, v < 3, np.log1p(v / (noise + 2)),
                v > np.maximum(left, right) + 2, np.log1p(noise), np.log1p(v),
                np.log1p(left + right)]
    return MODEL["bias"] + np.dot(MODEL["weights"], [a.mean(0) for a in features])


def axis(a):
    height, width = a.shape[:2]
    step, radius = width / 4, int(width / 4 * .18)
    cuts, check = [0], False
    for i in range(1, 4):
        middle = round(i * step)
        x = np.arange(middle - radius, middle + radius + 1)
        starts = [round((j + .04) * height / 4) for j in range(4)]
        votes = np.stack([classify(a[y:y+int(height*.23)], x) for y in starts])
        score = votes.clip(-12, 18).mean(0)
        rank = score - .035 * abs(x - middle)
        best = rank.argmax()
        check |= (sum(votes[:, best] > 0) < 2 or score[best] < 0 or
                  rank[best] - rank[abs(x - x[best]) > 3].max() < 1)
        cuts.append(int(x[best]))
    return cuts + [width], bool(check)


def split(path, margin=3):
    rgb = read(path)
    if min(rgb.shape[:2]) < 144:
        raise ValueError(f"{path.name} 太小，4×4 拼图短边至少 144 像素。")
    a = rgb.astype(np.int16)
    xs, rx = axis(a)
    ys, ry = axis(a.transpose(1, 0, 2))
    unit = min((min(np.diff(xs))-2*margin)//3, (min(np.diff(ys))-2*margin)//2)
    if unit < 1:
        raise ValueError(f"{path.name} 留边过大。")
    tiles = []
    for row in range(4):
        for col in range(4):
            x = (xs[col] + xs[col+1] - 3*unit)//2
            y = (ys[row] + ys[row+1] - 2*unit)//2
            tiles.append(rgb[y:y+2*unit, x:x+3*unit])
    return tiles, dict(x=xs, y=ys, review=rx or ry)
