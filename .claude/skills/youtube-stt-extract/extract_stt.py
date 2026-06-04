"""
YouTube STT 자막 생성 스크립트 (faster-whisper 기반).

사용법:
    python extract_stt.py <URL_또는_오디오_경로> [출력폴더=script] [모델사이즈=large-v3] [언어=auto]

흐름:
    1) 입력이 URL이면 youtube-audio-extract 스킬을 호출해 음원 다운로드 (audio/ 폴더)
    2) 입력이 로컬 오디오 파일이면 그대로 사용
    3) faster-whisper로 STT 수행
    4) segment를 SRT 표준 형식으로 변환해 저장

검증 출처:
    - faster-whisper GitHub README (SYSTRAN/faster-whisper)
    - WhisperModel(model_size, device, compute_type)
    - model.transcribe(audio_path, beam_size, language, vad_filter)
"""

import re
import subprocess
import sys
import time
from pathlib import Path

YOUTUBE_URL_RE = re.compile(r"^https?://", re.IGNORECASE)
AUDIO_SUFFIXES = {".mp3", ".m4a", ".webm", ".opus", ".wav", ".flac", ".ogg", ".aac"}


def is_url(s: str) -> bool:
    return bool(YOUTUBE_URL_RE.match(s))


def to_srt_ts(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms == 1000:
        s += 1
        ms = 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def segments_to_srt(segments_iter) -> tuple[str, int]:
    lines: list[str] = []
    count = 0
    for seg in segments_iter:
        count += 1
        text = (seg.text or "").strip()
        lines.append(str(count))
        lines.append(f"{to_srt_ts(seg.start)} --> {to_srt_ts(seg.end)}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines), count


def detect_device():
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda", "float16"
    except Exception:
        pass
    return "cpu", "int8"


def ensure_audio_from_url(url: str, project_root: Path) -> Path:
    audio_dir = project_root / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    extract_audio_py = project_root / ".claude" / "skills" / "youtube-audio-extract" / "extract_audio.py"
    if not extract_audio_py.exists():
        raise FileNotFoundError(
            f"음원 추출 스킬이 없어 URL을 처리할 수 없음: {extract_audio_py}"
        )

    print(f"[stt] URL 입력 감지. 음원 추출 스킬 호출: {extract_audio_py.name}")
    rc = subprocess.run(
        [sys.executable, str(extract_audio_py), url, str(audio_dir), "original"]
    ).returncode
    if rc != 0:
        raise RuntimeError(f"음원 추출 실패 (extract_audio.py exit={rc})")

    candidates = sorted(audio_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in candidates:
        if p.suffix.lower() in AUDIO_SUFFIXES:
            return p
    raise FileNotFoundError(f"음원 추출은 끝났지만 오디오 파일을 찾지 못함: {audio_dir}")


def _run_transcribe(model_size: str, audio_path: Path, language: str,
                    device: str, compute_type: str):
    from faster_whisper import WhisperModel

    t0 = time.time()
    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    print(f"[stt] 모델 로드 완료 ({time.time() - t0:.1f}s, device={device}, compute={compute_type})")

    lang_arg = None if language == "auto" else language
    print(f"[stt] transcribe 시작: {audio_path} (요청 언어: {language})")

    t1 = time.time()
    segments_iter, info = model.transcribe(
        str(audio_path), beam_size=5, language=lang_arg, vad_filter=True,
    )
    segments_list = list(segments_iter)
    elapsed = time.time() - t1
    return segments_list, info, elapsed


def transcribe_file(audio_path: Path, out_dir: Path, model_size: str, language: str) -> Path:
    device, compute_type = detect_device()
    print(f"[stt] 디바이스 1차 선택: {device}, compute_type: {compute_type}")
    print(f"[stt] 모델 로딩: {model_size} (첫 실행 시 Hugging Face Hub에서 다운로드)")

    try:
        segments_list, info, elapsed = _run_transcribe(
            model_size, audio_path, language, device, compute_type
        )
    except Exception as e:
        if device == "cuda":
            print(f"[stt] CUDA 실행 실패({type(e).__name__}: {e}). CPU(int8)로 재시도.")
            segments_list, info, elapsed = _run_transcribe(
                model_size, audio_path, language, "cpu", "int8"
            )
        else:
            raise

    detected_lang = info.language
    lang_prob = info.language_probability
    duration = getattr(info, "duration", None)
    if duration:
        print(f"[stt] 감지 언어: {detected_lang} (prob={lang_prob:.2f}), 음원 길이: {duration:.1f}s")
    else:
        print(f"[stt] 감지 언어: {detected_lang} (prob={lang_prob:.2f})")

    srt_text, n_segments = segments_to_srt(segments_list)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = audio_path.stem
    out_file = out_dir / f"{stem}.stt.{detected_lang}.srt"
    out_file.write_text(srt_text, encoding="utf-8")

    print(f"[stt] 완료. segments={n_segments}, transcribe={elapsed:.1f}s")
    print(f"[stt] 저장: {out_file}")
    return out_file


def extract_stt(arg_input: str, out_dir: str, model_size: str, language: str) -> int:
    project_root = Path(__file__).resolve().parents[3]
    out_path = (Path(out_dir) if Path(out_dir).is_absolute() else project_root / out_dir).resolve()

    if is_url(arg_input):
        audio_path = ensure_audio_from_url(arg_input, project_root)
    else:
        audio_path = Path(arg_input).resolve()
        if not audio_path.exists():
            print(f"[stt] 오디오 파일 없음: {audio_path}")
            return 2
        if audio_path.suffix.lower() not in AUDIO_SUFFIXES:
            print(f"[stt] 경고: 익숙한 오디오 확장자가 아님({audio_path.suffix}). 그래도 시도.")

    try:
        transcribe_file(audio_path, out_path, model_size, language)
        return 0
    except Exception as e:
        print(f"[stt] 실패: {type(e).__name__}: {e}")
        return 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_stt.py <URL_또는_오디오_경로> [출력폴더=script] [모델사이즈=large-v3] [언어=auto]")
        sys.exit(2)
    a_input = sys.argv[1]
    a_out = sys.argv[2] if len(sys.argv) > 2 else "script"
    a_model = sys.argv[3] if len(sys.argv) > 3 else "large-v3"
    a_lang = sys.argv[4] if len(sys.argv) > 4 else "auto"
    sys.exit(extract_stt(a_input, a_out, a_model, a_lang))
