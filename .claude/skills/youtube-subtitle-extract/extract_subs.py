"""
YouTube 자막 추출 스크립트.

사용법:
    python extract_subs.py <URL_또는_video_id> [출력폴더=script] [언어목록=ko,en] [STT폴백=yes] [STT모델=medium]

전략 (계단식):
    1차: youtube-transcript-api (https://github.com/jdepoix/youtube-transcript-api)
         - YouTube의 timedtext API 호출, IP 차단 시 영어 원본은 받고 번역만 실패하기도 함
    2차 폴백: yt-dlp의 --write-auto-subs (1차 실패 시)
    3차 폴백 (자막 자체가 없는 영상): youtube-stt-extract 스킬을 subprocess로 호출
         - 음원 추출(youtube-audio-extract) → faster-whisper STT → SRT 생성
         - 기본 모델: medium (정확도/속도 균형, CPU에서 약 10~15분)
         - 끄려면 인수 STT폴백=no

요청한 언어가 직접 자동 자막으로 없으면 (예: 영어 영상의 ko 자막) 영문 원본을 ko로 번역 시도.
번역 endpoint가 IP 차단되면 해당 언어는 건너뛰고 가능한 것만 저장.
"""

import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable


YOUTUBE_ID_RE = re.compile(r"(?:v=|youtu\.be/|/shorts/)([A-Za-z0-9_-]{11})")


def extract_video_id(url_or_id: str) -> str:
    if len(url_or_id) == 11 and re.fullmatch(r"[A-Za-z0-9_-]{11}", url_or_id):
        return url_or_id
    m = YOUTUBE_ID_RE.search(url_or_id)
    if not m:
        raise ValueError(f"YouTube video id를 파싱할 수 없음: {url_or_id}")
    return m.group(1)


def try_transcript_api(video_id: str, langs: Iterable[str], out_dir: Path) -> list[Path]:
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api.formatters import SRTFormatter

    api = YouTubeTranscriptApi()
    formatter = SRTFormatter()
    saved: list[Path] = []

    transcript_list = api.list(video_id)
    available_codes = {t.language_code for t in transcript_list}
    print(f"[transcript-api] 사용 가능한 자막 언어 코드: {sorted(available_codes)}")

    for lang in langs:
        out_file = out_dir / f"{video_id}.{lang}.srt"
        try:
            if lang in available_codes:
                t = transcript_list.find_transcript([lang]).fetch()
            else:
                base = next(
                    (t for t in transcript_list if t.is_translatable),
                    None,
                )
                if base is None:
                    print(f"[transcript-api] {lang}: 직접 자막 없음 + 번역 가능한 자막도 없음. 건너뜀.")
                    continue
                print(f"[transcript-api] {lang}: 직접 자막 없음. {base.language_code}에서 번역 시도.")
                t = base.translate(lang).fetch()
            srt = formatter.format_transcript(t)
            out_file.write_text(srt, encoding="utf-8")
            print(f"[transcript-api] 저장: {out_file} (snippets={len(t.snippets)})")
            saved.append(out_file)
        except Exception as e:
            print(f"[transcript-api] {lang} 실패: {type(e).__name__}: {str(e).splitlines()[0]}")

    return saved


def try_ytdlp(url_or_id: str, langs: str, out_dir: Path) -> int:
    cmd = [
        "yt-dlp",
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs", langs,
        "--convert-subs", "srt",
        "--skip-download",
        "--ignore-no-formats-error",
        "--sleep-requests", "2",
        "-o", str(out_dir / "%(id)s.%(ext)s"),
        url_or_id,
    ]
    print(f"[yt-dlp 폴백] 명령: {' '.join(cmd)}")
    return subprocess.run(cmd).returncode


def try_stt_fallback(url_or_id: str, out_dir: Path, model: str) -> int:
    """3차 폴백: youtube-stt-extract 스킬의 extract_stt.py를 subprocess로 호출.

    음원 추출(youtube-audio-extract) → faster-whisper STT → SRT 생성까지 자동 수행한다.
    출력 파일은 out_dir/{video_id}.stt.{lang}.srt 형식.
    """
    stt_script = (Path(__file__).resolve().parents[1]
                  / "youtube-stt-extract" / "extract_stt.py")
    if not stt_script.exists():
        print(f"[stt 폴백] STT 스킬 스크립트를 찾을 수 없음: {stt_script}")
        return 1

    cmd = [sys.executable, str(stt_script), url_or_id, str(out_dir), model]
    print(f"[stt 폴백] 자막이 아예 없는 영상. STT로 자막 생성 시작 (모델: {model}).")
    print(f"[stt 폴백] 명령: {' '.join(cmd)}")
    return subprocess.run(cmd).returncode


def extract_subs(url_or_id: str, out_dir: str = "script", langs: str = "ko,en",
                 stt_fallback: str = "yes", stt_model: str = "medium") -> int:
    out_path = Path(out_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    video_id = extract_video_id(url_or_id)
    lang_list = [l.strip() for l in langs.split(",") if l.strip()]

    print(f"[extract_subs] video_id: {video_id}")
    print(f"[extract_subs] 출력 폴더: {out_path}")
    print(f"[extract_subs] 언어: {lang_list}")
    print(f"[extract_subs] STT 폴백: {stt_fallback} (모델: {stt_model})")

    saved: list[Path] = []
    try:
        saved = try_transcript_api(video_id, lang_list, out_path)
    except Exception as e:
        print(f"[transcript-api] 전체 실패: {type(e).__name__}: {e}")

    if saved:
        print(f"[extract_subs] 완료 (transcript-api). 저장 {len(saved)}개:")
        for p in saved:
            print(f"  - {p}")
        return 0

    print("[extract_subs] transcript-api 결과 없음. yt-dlp 폴백 시도.")
    rc = try_ytdlp(url_or_id, langs, out_path)

    ytdlp_files = list(out_path.glob(f"{video_id}.*.srt"))
    if rc == 0 and ytdlp_files:
        print(f"[extract_subs] 완료 (yt-dlp). 저장 {len(ytdlp_files)}개:")
        for p in ytdlp_files:
            print(f"  - {p}")
        return 0

    if stt_fallback != "yes":
        print(f"[extract_subs] 모든 자막 방법 실패. STT 폴백 비활성화(stt_fallback={stt_fallback}). 종료.")
        return rc if rc != 0 else 1

    print("[extract_subs] 자막을 어디서도 얻지 못함. 3차 STT 폴백으로 진행.")
    return try_stt_fallback(url_or_id, out_path, stt_model)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_subs.py <URL_또는_video_id> [출력폴더=script] "
              "[언어목록=ko,en] [STT폴백=yes] [STT모델=medium]")
        sys.exit(2)
    arg_url = sys.argv[1]
    arg_out = sys.argv[2] if len(sys.argv) > 2 else "script"
    arg_lang = sys.argv[3] if len(sys.argv) > 3 else "ko,en"
    arg_stt_fb = sys.argv[4] if len(sys.argv) > 4 else "yes"
    arg_stt_model = sys.argv[5] if len(sys.argv) > 5 else "medium"
    sys.exit(extract_subs(arg_url, arg_out, arg_lang, arg_stt_fb, arg_stt_model))
