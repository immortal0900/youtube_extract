#!/usr/bin/env python3
"""
SRT -> 순수 텍스트 전처리기 (srt-clean 스킬의 1단계)

역할: SRT 자막에서 '번호 줄'과 '타임스탬프 줄'을 떼어내고, 발화 텍스트만
남겨 하나의 흐름으로 이어 붙인다. 연속 중복 줄(자동 자막에서 흔함)은 제거한다.
의미를 바꾸는 작업(요약/군더더기 제거)은 하지 않는다 -- 그건 2단계 LLM의 몫.

사용법:
    python srt_to_text.py <input.srt> [output.txt]
출력:
    output 미지정 시 <input 경로에서 확장자 뺀 것>.raw.txt 로 저장 (UTF-8)
"""
import sys
import re
from pathlib import Path


def parse_srt(path: str) -> list[str]:
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"\n\s*\n", raw.strip())
    lines: list[str] = []
    for block in blocks:
        content = []
        for ln in block.strip().splitlines():
            ln = ln.strip()
            if not ln:
                continue
            if re.fullmatch(r"\d+", ln):       # 자막 인덱스 번호
                continue
            if "-->" in ln:                     # 타임스탬프 줄
                continue
            content.append(ln)
        if content:
            lines.append(" ".join(content))
    # 연속 중복 제거 (이전 줄과 완전히 동일하면 버림)
    dedup: list[str] = []
    for l in lines:
        if dedup and dedup[-1] == l:
            continue
        dedup.append(l)
    return dedup


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: python srt_to_text.py <input.srt> [output.txt]")
        sys.exit(1)
    inp = sys.argv[1]
    lines = parse_srt(inp)
    joined = " ".join(lines)
    out = sys.argv[2] if len(sys.argv) > 2 else str(Path(inp).with_suffix("")) + ".raw.txt"
    Path(out).write_text(joined, encoding="utf-8")
    print(f"[srt_to_text] segments={len(lines)} chars={len(joined)}")
    print(f"[srt_to_text] saved -> {out}")


if __name__ == "__main__":
    main()
