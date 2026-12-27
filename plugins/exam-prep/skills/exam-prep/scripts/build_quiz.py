#!/usr/bin/env python3
"""문제 JSON을 검사하고, 바로 풀고 채점되는 HTML 한 파일로 만든다."""
import argparse
import json
import re
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "quiz.html"
NEEDED = {
    "ox": ("q", "a", "exp", "source"),
    "short": ("q", "a", "keys", "exp", "source"),
    "essay": ("q", "model", "points", "source"),
}


def norm(s):
    # assets/quiz.html의 norm()과 같은 규칙이어야 한다
    return re.sub(r"[\s.,·ㆍ・/()\[\]{}'\"“”‘’~\-–—:;]", "", s).lower()


def check(data):
    errors, warnings = [], []
    qs = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(qs, list) or not qs:
        return ["questions 목록이 비어 있어요"], []
    if not data.get("title"):
        errors.append("title이 없어요")
    seen = {}
    for n, q in enumerate(qs, 1):
        kind = q.get("type")
        if kind not in NEEDED:
            errors.append(f"{n}번: type은 ox, short, essay 중 하나여야 해요")
            continue
        missing = [f for f in NEEDED[kind] if not q.get(f)]
        if missing:
            errors.append(f"{n}번: 빠진 항목 {', '.join(missing)}")
            continue
        if q.get("stars", 1) not in (1, 2, 3):
            errors.append(f"{n}번: stars는 1~3이어야 해요")
        key = norm(q["q"])
        if key in seen:
            errors.append(f"{n}번: {seen[key]}번과 같은 문제예요")
        seen[key] = n
        if kind == "ox" and q["a"] not in ("O", "X"):
            errors.append(f"{n}번: a는 O 또는 X여야 해요")
        if kind == "short":
            keys = q["keys"]
            if not all(isinstance(g, list) and g and all(isinstance(k, str) and norm(k) for k in g) for g in keys):
                errors.append(f"{n}번: keys는 [[\"표현1\", \"표현2\"], ...] 모양이어야 해요")
                continue
            for g in keys:
                if not any(norm(k) in norm(q["a"]) for k in g):
                    errors.append(f"{n}번: 정답을 그대로 써도 {g} 칸이 틀려요")
                if any(len(norm(k)) < 2 for k in g):
                    warnings.append(f"{n}번: 한 글자 키워드는 틀린 답도 맞게 할 수 있어요 {g}")
        if kind == "essay" and not isinstance(q["points"], list):
            errors.append(f"{n}번: points는 목록이어야 해요")
    ox = [q.get("a") for q in qs if q.get("type") == "ox"]
    if len(ox) >= 4 and max(ox.count("O"), ox.count("X")) / len(ox) > 0.6:
        warnings.append(f"OX 답이 한쪽으로 몰렸어요 (O {ox.count('O')}개, X {ox.count('X')}개)")
    return errors, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("json_file")
    ap.add_argument("-o", "--out", default="quiz.html")
    args = ap.parse_args()
    try:
        data = json.loads(Path(args.json_file).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        sys.exit(f"JSON을 읽지 못했어요: {e}")
    errors, warnings = check(data)
    for w in warnings:
        print("[경고]", w)
    if errors:
        for e in errors:
            print("[오류]", e, file=sys.stderr)
        sys.exit(1)
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    title = data["title"].replace("&", "&amp;").replace("<", "&lt;")
    html = TEMPLATE.read_text(encoding="utf-8").replace("__TITLE__", title).replace("__DATA__", payload)
    Path(args.out).write_text(html, encoding="utf-8")
    c = [sum(q["type"] == t for q in data["questions"]) for t in ("ox", "short", "essay")]
    print(f"{args.out}: OX {c[0]}, 단답 {c[1]}, 서술 {c[2]}")


if __name__ == "__main__":
    main()
