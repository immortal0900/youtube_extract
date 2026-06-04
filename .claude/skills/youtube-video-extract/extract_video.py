"""
YouTube 영상 추출 스크립트 (최고 화질).

사용법:
    python extract_video.py <URL> [출력폴더=video] [자막임베드=no|yes]

yt-dlp 공식 권장 옵션:
    -f "bestvideo*+bestaudio/best" --merge-output-format mp4
"""

import subprocess
import sys
from pathlib import Path


def extract_video(url: str, out_dir: str = "video", embed_subs: str = "no") -> int:
    out_path = Path(out_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    cmd = [
        "yt-dlp",
        "--no-playlist",
        "-f", "bestvideo*+bestaudio/best",
        "--merge-output-format", "mp4",
        "-o", str(out_path / "%(id)s.%(ext)s"),
    ]

    if embed_subs == "yes":
        cmd += [
            "--write-auto-subs",
            "--sub-langs", "ko,en",
            "--embed-subs",
        ]

    cmd.append(url)

    print(f"[extract_video] URL: {url}")
    print(f"[extract_video] 출력 폴더: {out_path}")
    print(f"[extract_video] 자막 임베드: {embed_subs}")
    print(f"[extract_video] 명령: {' '.join(cmd)}")

    result = subprocess.run(cmd)
    if result.returncode == 0:
        print(f"[extract_video] 완료. 저장 위치: {out_path}")
    else:
        print(f"[extract_video] 실패 (exit={result.returncode}).")
    return result.returncode


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_video.py <URL> [출력폴더=video] [자막임베드=no|yes]")
        sys.exit(2)
    url_arg = sys.argv[1]
    out_arg = sys.argv[2] if len(sys.argv) > 2 else "video"
    embed_arg = sys.argv[3] if len(sys.argv) > 3 else "no"
    sys.exit(extract_video(url_arg, out_arg, embed_arg))
