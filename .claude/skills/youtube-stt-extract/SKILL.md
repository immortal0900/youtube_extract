---
name: youtube-stt-extract
description: 자막조차 없는 YouTube 영상의 음원을 받아 faster-whisper로 음성을 텍스트화하여 SRT 자막을 생성한다. 한국어 트리거 "STT 자막", "whisper 자막", "자막 만들기", "음성 인식 자막", "transcribe", "자막 생성" 중 하나가 등장하면 발동. URL을 받으면 음원 추출(youtube-audio-extract 스킬 재사용)을 먼저 수행 후 STT 진행. 로컬 음원 파일 경로를 받으면 STT만 수행.
---

# YouTube STT 자막 생성 스킬 (자막 없는 영상 대응)

## 본질
YouTube의 자동 자막조차 없는 영상에서도 자막을 만드는 것이 목적이다. 검증된 STT 엔진 **faster-whisper**(SYSTRAN/faster-whisper, OpenAI Whisper의 CTranslate2 재구현, CPU에서 약 4배 빠름)에 음원을 통과시켜 SRT 자막 파일을 생성한다.

자막 추출과의 분담:
- **youtube-subtitle-extract**: YouTube에 이미 있는 자막 다운로드 (수동/자동/번역)
- **youtube-stt-extract** (이 스킬): YouTube에 자막이 없는 경우 음원을 처음부터 받아 적기

## 검증 출처
- **faster-whisper GitHub README** (github.com/SYSTRAN/faster-whisper)
  - `WhisperModel(model_size, device, compute_type)`
  - `model.transcribe(audio_path, beam_size, language, vad_filter)`
  - 반환: `(segments_iterator, info)`. Segment 속성: `.start`, `.end`, `.text`
- **CPU 권장 설정**: `device="cpu", compute_type="int8"` (메모리 약 1.5GB)
- **GPU 권장 설정**: `device="cuda", compute_type="float16"`
- SRT 포맷은 라이브러리가 직접 제공하지 않으므로 segment를 표준 SRT 시간 형식(`HH:MM:SS,mmm`)으로 직접 변환

## 모델 사이즈 선택

| 모델 | 디스크 | 메모리(CPU int8) | 정확도 | 속도 (24분 영상, CPU) |
|---|---|---|---|---|
| tiny | ~75 MB | ~0.5 GB | 낮음 | ~2-3분 |
| base | ~145 MB | ~0.6 GB | 보통 | ~4-6분 |
| small | ~480 MB | ~1.0 GB | 좋음 | ~10-15분 |
| medium | ~1.5 GB | ~2.5 GB | 매우 좋음 | ~25-40분 |
| large-v3 | ~3.1 GB | ~4 GB | 최고 | ~50-90분 |

**기본값: `large-v3`** (최고 정확도). 빠른 검증이 필요하면 `base`로 명시 지정. CPU 환경에서 large-v3는 24분 영상에 50-90분 소요되므로 첫 실행에 시간 여유 확보 필요.

## 사용 방법

### 1) Python 스크립트 - URL 입력 (음원 추출 + STT, 기본 large-v3)
```powershell
python .claude/skills/youtube-stt-extract/extract_stt.py "<URL>"
```

### 2) Python 스크립트 - 로컬 음원 파일 입력 (STT만)
```powershell
python .claude/skills/youtube-stt-extract/extract_stt.py "audio/is0zk47UjRc.webm"
```

### 3) 빠른 검증이 필요할 때만 base 명시
```powershell
python .claude/skills/youtube-stt-extract/extract_stt.py "audio/is0zk47UjRc.webm" script base en
```

### 인수 형식
```
python extract_stt.py <URL_또는_오디오_경로> [출력폴더=script] [모델사이즈=large-v3] [언어=auto]
```

언어: `auto`, `ko`, `en`, `ja` 등. `auto`면 faster-whisper가 첫 30초 음성으로 언어 감지.

## 출력
- 폴더: 기본 `script/`
- 파일: `{stem}.stt.{언어코드}.srt` (예: `is0zk47UjRc.stt.en.srt`)
- 콘솔에 감지된 언어, 처리 시간, segment 수 표시

## 사전 의존성
```powershell
pip install faster-whisper
```
ctranslate2(CPU 추론 백엔드), tokenizers, huggingface-hub 등이 함께 설치된다. GPU 사용 시 CUDA Toolkit + cuDNN 별도 설치 필요.

## 디바이스 자동 감지
스크립트가 시작 시 ctranslate2의 `get_cuda_device_count()`를 호출해 GPU 사용 가능 여부를 판단한다:
- GPU 있으면: `device=cuda, compute_type=float16`
- 없으면: `device=cpu, compute_type=int8`

## 작업 완료 알림 (Slack MCP)
스크립트가 종료되면 Claude는 등록된 Slack MCP의 `slack_send_message` 도구를 호출해 다음 채널에 결과를 알린다.

- 채널 ID: `C0B45N3FYLV` (워크스페이스: COMMAND_CENTER, 채널명: `#slack-mcp`)
- 메시지 템플릿: `:speech_balloon: STT 자막 [성공/실패] - {video_id_or_filename} - 모델: {model_size} - 감지언어: {lang} - 저장: {파일경로} - 처리시간: {초}s`

## 주의
- 첫 실행 시 모델이 Hugging Face Hub에서 다운로드된다 (수백 MB ~ 수 GB). 캐시 위치: `~/.cache/huggingface/hub/`
- 음원이 길수록 시간이 비례 증가. 24분 영상에 base 모델은 CPU에서 약 4-6분 소요.
- WAV/MP3/FLAC/WebM/M4A/Opus 등 ffmpeg가 디코딩 가능한 모든 포맷 입력 가능 (faster-whisper가 내부적으로 ffmpeg 사용).
- 결과는 ASR이므로 동음이의어, 고유명사, 전문용어는 오인식 가능. 정확도 최우선이면 `large-v3` + 사람 검수.
