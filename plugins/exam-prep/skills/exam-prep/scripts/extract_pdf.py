#!/usr/bin/env python3
"""강의 PDF에서 글자를 뽑고 빨강·파랑 글씨와 형광펜을 표시한다."""
import argparse
import colorsys
import re
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError:
    sys.exit("pymupdf가 필요해요: pip install pymupdf")

MIN_CHARS = 40  # 이보다 글자가 적으면 그림 위주의 쪽으로 본다


def natural(path):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", Path(path).name)]


def hue_name(rgb):
    """색을 빨강·파랑·노랑계열로 나눈다. 검정·회색·흰색은 None."""
    h, s, v = colorsys.rgb_to_hsv(*rgb)
    h *= 360
    if s < 0.45 or v < 0.35:
        return None
    if h < 18 or h > 335:
        return "빨강"
    if 195 <= h <= 260:
        return "파랑"
    return None


def is_marker(rgb):
    """형광펜으로 칠한 듯한 밝은 노랑·연두인지 본다."""
    h, s, v = colorsys.rgb_to_hsv(*rgb)
    return 45 <= h * 360 <= 140 and s > 0.3 and v > 0.8


def highlight_boxes(page):
    boxes = []
    for annot in page.annots() or []:
        if annot.type[1] == "Highlight":
            pts = annot.vertices or []
            quads = [pts[i:i + 4] for i in range(0, len(pts), 4)]
            boxes += [pymupdf.Quad(q).rect for q in quads if len(q) == 4] or [annot.rect]
    for d in page.get_drawings():
        fill = d.get("fill")
        # 배경 도형이 아니라 글줄 크기의 색칠만 형광펜으로 본다
        if fill and len(fill) == 3 and is_marker(fill) and d["rect"].height < 60:
            boxes.append(d["rect"])
    return boxes


def covered(bbox, boxes):
    r = pymupdf.Rect(bbox)
    area = r.get_area()
    return area > 0 and any((r & b).get_area() / area > 0.4 for b in boxes)


def page_text(page):
    boxes = highlight_boxes(page)
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            out, last = "", ()
            for span in line["spans"]:
                text = span["text"]
                if not text.strip():
                    out += text
                    continue
                c = span["color"]
                rgb = ((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
                marks = tuple(m for m in (hue_name(rgb), covered(span["bbox"], boxes) and "형광펜") if m)
                if marks != last:
                    if last:
                        out += "[/]"
                    out += "".join(f"[{m}]" for m in marks)
                    last = marks
                out += text
            if last:
                out += "[/]"
            if out.strip():
                lines.append(out.strip())
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdfs", nargs="+")
    ap.add_argument("-o", "--out", default="work")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--render-all", action="store_true", help="모든 쪽을 그림으로도 저장한다")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    failed = False
    for pdf in sorted(args.pdfs, key=natural):
        try:
            doc = pymupdf.open(pdf)
            if doc.needs_pass:
                raise ValueError("암호가 걸려 있어요")
        except Exception as e:
            print(f"[실패] {pdf}: {e}", file=sys.stderr)
            failed = True
            continue
        stem = Path(pdf).stem
        parts, images = [f"# {stem}\n"], []
        for i, page in enumerate(doc, 1):
            text = page_text(page)
            plain = re.sub(r"\[[^\]]*\]|\s", "", text)
            parts.append(f"\n## {i}쪽\n\n{text}")
            if args.render_all or len(plain) < MIN_CHARS:
                img = out / f"{stem}_p{i:03}.png"
                page.get_pixmap(dpi=args.dpi).save(img)
                images.append(img.name)
                parts.append(f"\n(그림으로 저장: {img.name})")
        target = out / f"{stem}.md"
        target.write_text("\n".join(parts) + "\n", encoding="utf-8")
        body = "\n".join(parts)
        counts = ", ".join(f"{m} {body.count(f'[{m}]')}곳" for m in ("빨강", "파랑", "형광펜"))
        print(f"{target}: {len(doc)}쪽 ({counts})")
        if images:
            print("  직접 열어 볼 쪽: " + ", ".join(images))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
