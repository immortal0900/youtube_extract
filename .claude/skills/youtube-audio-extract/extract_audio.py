"""
YouTube 음원 추출 스크립트 (최고 사양).

사용법:
    python extract_audio.py <URL> [출력폴더=audio] [모드=original|flac]

모드:
    original (기본) : bestaudio 원본 컨테이너 그대로 다운로드 (변환 없음, 추가 손실 0)
    flac            : -x 변환으로 FLAC 무손실 컨테이너에 담아 저장

yt-dlp 공식 권장 옵션:
    -f bestaudio (원본)
    -x --audio-format flac --audio-quality 0 -f bestaudio (FLAC 변환)
"""

import subprocess
import sys
from pathlib import Path


def extract_audio(url: str, out_dir: str = "audio", mode: str = "original") -> int:
    out_path = Path(out_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    base_cmd = [
        "yt-dlp",
        "--no-playlist",
        "-f", "bestaudio",
        "-o", str(out_path / "%(id)s.%(ext)s"),
    ]

    if mode == "flac":
        cmd = base_cmd + [
            "-x",
            "--audio-format", "flac",
            "--audio-quality", "0",
            url,
        ]
    elif mode == "original":
        cmd = base_cmd + [url]
    else:
        print(f"[extract_audio] 알 수 없는 모드: {mode}. 'original' 또는 'flac' 사용.")
        return 2

    print(f"[extract_audio] URL: {url}")
    print(f"[extract_audio] 출력 폴더: {out_path}")
    print(f"[extract_audio] 모드: {mode}")
    print(f"[extract_audio] 명령: {' '.join(cmd)}")

    result = subprocess.run(cmd)
    if result.returncode == 0:
        print(f"[extract_audio] 완료. 저장 위치: {out_path}")
    else:
        print(f"[extract_audio] 실패 (exit={result.returncode}).")
    return result.returncode


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_audio.py <URL> [출력폴더=audio] [모드=original|flac]")
        sys.exit(2)
    url_arg = sys.argv[1]
    out_arg = sys.argv[2] if len(sys.argv) > 2 else "audio"
    mode_arg = sys.argv[3] if len(sys.argv) > 3 else "original"
    sys.exit(extract_audio(url_arg, out_arg, mode_arg))
