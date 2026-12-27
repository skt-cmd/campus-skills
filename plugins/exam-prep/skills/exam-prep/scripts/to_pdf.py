#!/usr/bin/env python3
"""요약본 HTML을 A4 PDF로 바꾸고, 원하면 책갈피를 단 합본도 만든다.

컴퓨터에 깔린 Chrome·Edge·Chromium을 쓴다. 못 찾으면 CHROME_PATH로 알려 준다.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def find_browser():
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge", "microsoft-edge"]
    paths = [os.environ.get("CHROME_PATH")] + [shutil.which(n) for n in names]
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        root = os.environ.get(base)
        if root:
            paths += [Path(root) / "Google/Chrome/Application/chrome.exe", Path(root) / "Microsoft/Edge/Application/msedge.exe"]
    paths += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    return next((str(p) for p in paths if p and Path(p).exists()), None)


def convert(browser, src, dst):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
               "--no-pdf-header-footer", f"--print-to-pdf={dst.resolve()}", src.resolve().as_uri()]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.insert(1, "--no-sandbox")  # root로 도는 컨테이너에서만 필요하다
        dst.unlink(missing_ok=True)
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=120)
    if not dst.exists():
        sys.exit(f"{src} 변환 실패\n{r.stderr[-800:]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="+")
    ap.add_argument("--merge", metavar="PDF", help="합본 파일 이름")
    args = ap.parse_args()
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        sys.exit("pypdf가 필요해요: pip install pypdf")
    browser = find_browser()
    if not browser:
        sys.exit("Chrome이나 Edge를 찾지 못했어요. HTML을 브라우저로 열고 인쇄 → PDF로 저장해도 돼요.")
    writer, total = PdfWriter(), 0
    for name in args.html:
        src = Path(name)
        if not src.exists():
            sys.exit(f"파일이 없어요: {src}")
        dst = src.with_suffix(".pdf")
        convert(browser, src, dst)
        reader = PdfReader(dst)
        print(f"{dst}: {len(reader.pages)}쪽")
        writer.append(reader, import_outline=False)
        writer.add_outline_item(src.stem, total)
        total += len(reader.pages)
    if args.merge:
        writer.write(args.merge)
        print(f"{args.merge}: 합본 {total}쪽")


if __name__ == "__main__":
    main()
