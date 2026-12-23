"""准备照片成徽短片的可选 Python 环境。使用 --check 仅检查当前解释器。"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import venv

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def check():
    import imageio_ffmpeg
    import numpy as np
    from PIL import Image, ImageDraw
    import cv2

    # 用一段光弧同时验证路径、图像、数组、H.264 编码和 MP4 解码。
    cv2.setNumThreads(1)
    frames = []
    for i in range(12):
        image = Image.new("RGB", (160, 90))
        points = [(j, round(66 - 53*np.sin(np.pi*j/120))) for j in range(10 * (i + 1) + 1)]
        ImageDraw.Draw(image).line(points, "white", 3)
        frames.append(cv2.GaussianBlur(np.asarray(image), (3, 3), 0).tobytes())

    ff = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror"]
    with TemporaryDirectory() as folder:
        movie = str(Path(folder) / "test.mp4")
        subprocess.run(ff + [
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "160x90", "-r", "12",
            "-i", "pipe:0", "-c:v", "libx264", "-pix_fmt", "yuv420p", movie,
        ], input=b"".join(frames), check=True, timeout=45)
        output = subprocess.check_output(ff + [
            "-i", movie, "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1",
        ], timeout=45)
        decoded = np.frombuffer(output, dtype=np.uint8).reshape(12, 90, 160)
        if (decoded[-1] > 150).sum() <= (decoded[0] > 150).sum():
            raise RuntimeError("测试视频中没有检测到光线增长。")

    print("环境就绪，已写入并读回 12 帧 MP4。")
    print("后续运行合成脚本请使用", sys.executable)


def prepare():
    if not ENV.exists():
        print("1/3  在项目文件夹内创建独立环境 .venv", flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    elif ENV.is_symlink() or not (ENV / "pyvenv.cfg").is_file() or not PYTHON.is_file():
        raise RuntimeError("已有 .venv 无法使用。请保留它，换一个新文件夹解压后再试。")
    else:
        print("1/3  沿用本项目的 .venv", flush=True)
    print("2/3  安装或检查四个 Python 包", flush=True)
    subprocess.run([
        str(PYTHON), "-m", "pip", "install", "--only-binary=:all:",
        "-r", str(ROOT / "requirements.txt"),
    ], check=True)
    print("3/3  测试画线、编码和解码", flush=True)
    subprocess.run([str(PYTHON), str(Path(__file__).resolve()), "--check"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只测试当前 Python，不安装")
    options = parser.parse_args()
    try:
        if options.check:
            check()
        else:
            prepare()
    except (ImportError, ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        print("环境检查未通过。", error, file=sys.stderr)
        print("请把最后几行报错发给 DeepSeek 或 WorkBuddy，隐去用户名和其他私人信息。", file=sys.stderr)
        sys.exit(1)
