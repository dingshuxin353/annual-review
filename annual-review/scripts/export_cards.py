"""Render the share-only document in an isolated local browser profile."""
import base64
import os
from pathlib import Path
import re
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def chrome():
    for name in ("google-chrome", "chromium", "chromium-browser", "msedge", "chrome"):
        binary = which(name)
        if binary:
            return binary
    for app in ("Google Chrome", "Chromium", "Microsoft Edge"):
        for folder in (Path("/Applications"), Path.home() / "Applications"):
            binary = folder / (app + ".app") / "Contents/MacOS" / app
            if binary.is_file():
                return str(binary)
    for folder in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(folder):
            for name in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
                binary = Path(os.environ[folder]) / name
                if binary.is_file():
                    return str(binary)
    return None


def render(album, browser, count):
    binary = browser or chrome()
    if not binary:
        raise RuntimeError("没有找到 Chrome、Chromium 或 Edge")
    with TemporaryDirectory(prefix="annual-cards-") as tmp:
        page = Path(tmp).resolve() / "cards.html"
        page.write_text(album, encoding="utf-8")
        result = subprocess.run([
            binary, "--headless", "--no-first-run", "--no-default-browser-check",
            "--disable-background-networking", "--disable-sync", "--disable-extensions",
            "--disable-component-update", "--disable-default-apps", "--disable-crash-reporter",
            "--user-data-dir=" + str(page.parent / "profile"),
            "--virtual-time-budget=30000", "--dump-dom", page.as_uri() + "#export"
        ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=90, check=False)
        matches = re.findall(rb'<pre class="jpeg">([a-zA-Z0-9+/=]+)</pre>', result.stdout)
        if result.returncode or len(matches) != count:
            raise RuntimeError("浏览器未完成排版，请核对所选图片和浏览器版本")
        images = {}
        for i, encoded in enumerate(matches, 1):
            data = base64.b64decode(encoded, validate=True)
            if not data.startswith(b"\xff\xd8\xff") or not data.endswith(b"\xff\xd9"):
                raise ValueError("图片导出不完整")
            images[f"{i:02d}.jpg"] = data
        return images


def export(album, target, count, browser):
    try:
        images = render(album, browser, count)
    except (subprocess.TimeoutExpired, OSError, RuntimeError, ValueError) as error:
        raise RuntimeError(f"自动导出未完成。{error}。可以打开 cards.html 手动保存分享图。") from error
    folder = target / "分享图"
    folder.mkdir()
    with ZipFile(target / "分享图.zip", "x") as archive:
        for name, data in images.items():
            (folder / name).write_bytes(data)
            archive.writestr(name, data)
    print(f"已生成 {count} 张 JPG 和压缩包", target / "分享图.zip")

