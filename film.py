"""One photo to a thousand. Run python film.py --demo for a local MP4."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
from datetime import datetime

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageFont, ImageDraw

from kinetics import camera, draw_rays, ease, ignition, outline_clock, signal
from wall import LIVE, fit, make_wall, save

DEFAULTS = dict(seed=47, mirror=False, no_mirror=[], exclude=[], margin=3,
                title="", subtitle="", font="", gain=.22, hero_event=4.12)
TIMES = [.90, 4.65, 6.55, 7.90, 9.53, 11.57, 14.25, 18.90]


def font_at(folder, cfg, text, size):
    cjk = any(ord(c) > 255 for c in text)
    if cfg["font"]:
        return ImageFont.truetype(str(folder/cfg["font"]), size)
    names = (["/System/Library/Fonts/Supplemental/Songti.ttc",
              "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simsun.ttc",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
              "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"]
             if cjk else ["/System/Library/Fonts/Helvetica.ttc", "C:/Windows/Fonts/arial.ttf",
                          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for name in names:
        if Path(name).is_file():
            return ImageFont.truetype(name, size)
    if cjk:
        raise ValueError("请在 config.json 的 font 中指定可显示中文的本地字体文件。")
    return ImageFont.load_default(size=size)


def caption(folder, cfg, w, h, n):
    text = str(cfg["subtitle" if n else "title"]).strip()
    if not text:
        return None
    # Supersample type, including tracking, to keep preview and master aligned.
    layer = Image.new("L", (w*2, h//4))
    draw = ImageDraw.Draw(layer)
    size = (31 if n else 37)*w/960
    while True:
        face = font_at(folder, cfg, text, max(6, round(size)))
        gap = size*(.18 if n else .102)
        widths = [face.getlength(c)+gap for c in text]
        width = sum(widths)-gap
        if width <= w*1.84:
            break
        size *= .91
        if size < 8:
            raise ValueError("片尾文字过长。请缩短后再试。")
    x = w-width/2
    for char, advance in zip(text, widths):
        draw.text((x, h/8), char, font=face, anchor="lm", fill=209 if n else 246)
        x += advance
    a = np.asarray(layer.resize((w, h//8), Image.Resampling.LANCZOS))
    return round(h*(.877 if n else .82))-len(a)//2, a


class Scene:
    def __init__(self, folder, out, cfg, width):
        self.w, self.h = width, width*9//16
        self.size = self.w, self.h
        self.titles = [caption(folder, cfg, self.w, self.h, n) for n in range(2)]
        self.wall, self.rim, self.outer, self.inner, self.close = make_wall(folder, out, cfg)
        self.clock, self.edge = outline_clock(self.outer)
        self.inner_clock, self.inside = (outline_clock(self.inner) if self.rim is not None
                                         else (None, None))
        self.cues = ignition(cfg["seed"])
        self.captures = {}
        self.hero_rate = float(cfg["hero_event"])/4.12
        if not 0 < self.hero_rate <= 6/4.12:
            raise ValueError("hero_event 应大于 0 且不超过 6 秒。")
        if folder:
            for i in range(9):
                path = folder / "clips" / f"{i+1:02}.mp4"
                if not path.exists():
                    continue
                cap = cv2.VideoCapture(str(path))
                fps = cap.get(cv2.CAP_PROP_FPS)
                if not cap.isOpened() or not fps > 0 or not np.isfinite(fps):
                    raise ValueError(f"不能读取 {path.name}，请转为固定帧率 H.264。")
                self.captures[i] = [cap, fps, -1, None]
        yy, xx = np.indices((self.h, self.w), dtype=np.float32)
        light = np.exp(-((xx/self.w-.40)**2*6+(yy/self.h-.22)**2*3))
        self.bg = (np.array([3, 4, 6])+light[..., None]*[13, 15, 19]).astype("uint8")

    def close_clips(self):
        for cap, *_ in self.captures.values():
            cap.release()

    def live(self, i, seconds):
        if i not in self.captures:
            return self.close.get(i)
        record = self.captures[i]
        cap, fps, idx, cached = record
        wanted = int(min(6, max(0, seconds))*fps)
        while idx < wanted:
            ok, frame = cap.read()
            if not ok:
                if cached is None:
                    raise ValueError(f"第 {i+1} 段视频没有可读画面。")
                idx = math.inf
                break
            idx += 1
            cached = fit(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB),
                         min(1440 if not i else 480, max(4, frame.shape[0]//2*2)))
        record[2:] = idx, cached
        return cached

    def frame(self, t):
        w, h = self.size
        cx, cy, view = camera(t)
        s = h/view
        x, y = w/2-cx*s, h/2-cy*s

        def project(rgb, unit, flags=cv2.INTER_LINEAR, left=x, top=y, border=0):
            zoom = s/unit
            # Map pixel centres rather than corners so all layers share one transform.
            M = np.array([[zoom, 0, left+(zoom-1)/2], [0, zoom, top+(zoom-1)/2]])
            return cv2.warpAffine(rgb, M, self.size, flags=flags, borderValue=border)

        img = project(self.wall, 48)
        if t < 11.65:
            for i, (c, r, cue) in enumerate(LIVE):
                if t < cue or (i not in self.close and i not in self.captures):
                    continue
                alpha = 1-ease(8.25, 10.75, t) if not i else 1-ease(9.75, 11.65, t)
                if alpha <= 0:
                    continue
                close = self.live(i, t*self.hero_rate if i == 0 else t-cue)
                left, top = x+s*c*1.5, y+s*r
                a, b = max(0, round(left)), min(w, round(left+s*1.5))
                u, v = max(0, round(top)), min(h, round(top+s))
                if b <= a or v <= u:
                    continue
                # Avoid resizing the whole, mostly off-screen, hero frame.
                z = s/close.shape[0]
                M = np.array([[z, 0, left-a+(z-1)/2], [0, z, top-u+(z-1)/2]])
                clip = cv2.warpAffine(close, M, (b-a, v-u), borderMode=cv2.BORDER_REPLICATE)
                img[u:v, a:b] = cv2.addWeighted(img[u:v, a:b], 1-alpha, clip, alpha, 0)
        if t < 12.2:
            age = signal(t)-self.cues
            power = .042 + .958*ease(-.045, .31, age) + .105*np.exp(-((age-.28)/.18)**2)
            grid = np.repeat(np.repeat(power.astype("float32"), 2, 0), 3, 1)
            gain = project(grid, 2, cv2.INTER_NEAREST)
            img = cv2.multiply(img, cv2.merge([gain]*3), dtype=cv2.CV_8U)

        if view > 15:
            u, v = max(0, round(y)), min(h, round(y+26*s))
            a, b = max(0, round(x)), min(w, round(x+60*s))
            img[:u] = self.bg[:u]
            img[v:] = self.bg[v:]
            img[:, :a] = self.bg[:, :a]
            img[:, b:] = self.bg[:, b:]

        if t >= 4.12:
            ink = draw_rays(self.size, x, y, s, t)
            if self.rim is None:
                ink = cv2.convertScaleAbs(ink, alpha=1-ease(10.9, 12.7, t))
            if t >= 11.4:
                age = (t-11.64)-4.66*project(self.clock, 24)
                alpha = project(self.outer, 24).astype(np.float32)/255
                if self.rim is not None:
                    inside = project(self.inner, 24).astype(np.float32)/255
                    develop = ease(-.22, .12, age)*(alpha-inside).clip(0, 1)
                    paper = project(self.rim, 48)
                    img = blend(img, cv2.convertScaleAbs(paper, alpha=.84), develop)
                    ink = (ink*(1-(1-inside)*ease(-.23,.11,age))).astype("uint8")
                    inner_age = (t-11.60)-4.66*project(self.inner_clock, 24)
                    ink = cv2.max(ink, trace(self.inside, inner_age, project, .70))
                shade = (1-alpha)*ease(-1.02, .08, age)
                img = blend(img, self.bg, shade)
                ink = cv2.max(ink, trace(self.edge, age, project, 1.0))
            if t > 7.6:
                ink = cv2.dilate(ink, np.ones((2, 2), np.uint8)) if w >= 1500 else ink
            bloom = cv2.GaussianBlur(ink, (0, 0), max(.9, w/520))
            far = cv2.resize(ink, (w//4, h//4), interpolation=cv2.INTER_AREA)
            far = cv2.resize(cv2.GaussianBlur(far, (0, 0), max(1, w/530)), self.size)
            shine = cv2.addWeighted(ink, .96, bloom, .9, 0)
            shine = cv2.addWeighted(shine, 1, far, .94, 0)
            img = cv2.add(img, cv2.merge([cv2.convertScaleAbs(shine, alpha=.91), shine, shine]))
        if t > 16.87:
            for n, item in enumerate(self.titles):
                if item is None:
                    continue
                top, layer = item
                start = 17.08 if n else 16.87
                sl = img[top:top+len(layer)]
                cv2.addWeighted(sl, 1., cv2.merge([layer]*3), ease(start, start+.75, t), 0, dst=sl)
        return img


def trace(edge, age, project, level):
    line = project(cv2.dilate(edge, np.ones((3, 3), np.uint8)), 24)
    brightness = ease(-.045, .04, age)*(level + .46*np.exp(-((age-.06)/.11)**2))
    return (line*brightness).clip(0, 255).astype("uint8")


def blend(base, overlay, alpha):
    weight = alpha.astype(np.float32)
    return cv2.blendLinear(base, overlay, 1-weight, weight)


def movie(scene, dest, fps, sound, gain):
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    command = [ff, "-nostdin", "-v", "error", "-xerror", "-f", "rawvideo", "-pix_fmt",
               "rgb24", "-s", f"{scene.w}x{scene.h}", "-r", str(fps), "-i", "pipe:0"]
    if sound:
        command += ["-i", str(sound), "-map", "0:v:0", "-map", "1:a:0", "-af",
                    f"volume={gain},apad,atrim=0:20,afade=t=in:d=0.3,afade=t=out:st=18.8:d=1.2",
                    "-c:a", "aac", "-b:a", "160k"]
    command += ["-map_metadata", "-1", "-vcodec", "libx264", "-crf", "17", "-preset",
                "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as enc:
        for frame in range(20*fps):
            if frame % (fps*4) == 0:
                print(f"{frame//fps} / 20 秒", flush=True)
            enc.stdin.write(scene.frame(frame/fps).tobytes())
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("FFmpeg 导出失败。")
    raw = imageio_ffmpeg.read_frames(str(dest), pix_fmt="gray", bits_per_pixel=8)
    try:
        meta = next(raw)
        count = sum(1 for _ in raw)
    finally:
        raw.close()
    if count != 20*fps or abs(meta["fps"]-fps) > .01 or meta["size"] != scene.size:
        raise ValueError(f"解码复核失败，请检查 {dest.name}。")
    print(f"复核通过，{count} 帧，{fps} fps，{scene.w}×{scene.h}。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="用指南中的低清分镜试跑")
    mode.add_argument("--init", type=Path, help="建立空项目，不覆盖已有目录")
    mode.add_argument("--project", type=Path, help="用自己的素材制作")
    parser.add_argument("--stills", action="store_true", help="只导出八帧预览")
    parser.add_argument("--full", action="store_true", help="1920×1080，默认 60 fps")
    parser.add_argument("--fps", type=int, choices=(15, 24, 25, 30, 60))
    args = parser.parse_args()
    if args.init:
        args.init.mkdir(parents=True, exist_ok=False)
        for sub in ("photos", "sheets", "focus", "clips"):
            (args.init/sub).mkdir()
        save(args.init/"config.json", DEFAULTS)
        print("项目已建立", args.init)
        return
    cv2.setNumThreads(2)
    folder = args.project
    cfg = DEFAULTS.copy()
    if folder:
        cfg.update(json.loads((folder/"config.json").read_text("utf-8-sig")))
    else:
        cfg.update(title="ONE TO A THOUSAND", mirror=True)
        print("演示用的是分镜缩略图，静态开场，无声。")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out = (folder or Path("projects/demo"))/"output"/stamp
    out.mkdir(parents=True)
    save(out/"settings.json", cfg)
    width, fps = (1920, 60) if args.full else (768, 15)
    sound = next((folder/f"ambience.{ext}" for ext in ("wav","m4a","mp3")
                  if folder and (folder/f"ambience.{ext}").is_file()), None)
    print("输出目录", out, flush=True)
    scene = Scene(folder, out, cfg, width)
    try:
        if args.stills:
            shots = [scene.frame(t) for t in TIMES]
            grid = np.vstack([np.hstack(shots[i:i+2]) for i in range(0, 8, 2)])
            Image.fromarray(grid).save(out/"storyboard.jpg", quality=93)
            Image.fromarray(shots[-1]).save(out/"final.png")
        else:
            gain = float(cfg["gain"])
            if not 0 <= gain <= 1:
                raise ValueError("gain 应在 0 和 1 之间。")
            name = "film.mp4" if args.full else "preview.mp4"
            movie(scene, out/name, args.fps or fps, sound, gain)
            print("音轨", sound.name if sound else "无声")
    finally:
        scene.close_clips()
    print("完成", out.resolve())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, cv2.error) as err:
        sys.exit(f"未完成，请检查以下信息\n{err}")
