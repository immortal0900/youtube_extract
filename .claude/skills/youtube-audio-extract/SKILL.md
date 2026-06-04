---
name: youtube-audio-extract
description: YouTube 영상의 음원을 최고 사양으로 추출한다. 원본 무손실 다운로드(bestaudio, 원본 컨테이너 유지) 또는 FLAC 변환(무손실 컨테이너) 두 가지 모드 지원. 한국어 트리거 "음원 추출", "오디오 추출", "유튜브 mp3", "audio extract" 등에 발동. yt-dlp 공식 권장 옵션(`-x -f bestaudio --audio-quality 0`) 기반.
---

# YouTube 음원 추출 스킬 (최고 사양)

## 본질
유튜브 영상의 오디오 트랙을 가능한 한 손실 없이 가져오는 것이 목적이다. "최고 사양"의 두 가지 해석:

1. **원본 그대로(권장)**: 유튜브가 제공하는 가장 높은 비트레이트의 오디오 스트림을 원본 컨테이너(`m4a`/`webm`/`opus`)로 받는다. 변환이 없으므로 추가 손실 0.
2. **무손실 컨테이너 변환**: FLAC로 변환. 원본이 lossy(AAC/Opus)인 경우 음질 자체는 늘지 않지만 "이후 편집 시 추가 손실을 막는" 용도로 의미가 있다.

기본값은 (1) 원본 그대로. `--mode flac` 옵션으로 (2) 선택.

## 검증 출처
- yt-dlp GitHub README의 Post-Processing Options 섹션
  - `-x, --extract-audio`: Convert video files to audio-only files
  - `--audio-format FORMAT`: Format to convert the audio to when -x is used
  - `--audio-quality QUALITY`: 0 (best) ~ 10 (worst). 무손실 포맷(flac/wav)에서는 무의미하지만 변환 시 안전한 기본값
  - `-f bestaudio`: Format selection for best audio-only stream

## 사용 방법

### 1) Python 스크립트
원본 그대로(기본):
```powershell
python .claude/skills/youtube-audio-extract/extract_audio.py "<URL>" audio
```
FLAC 변환:
```powershell
python .claude/skills/youtube-audio-extract/extract_audio.py "<URL>" audio flac
```

### 2) yt-dlp CLI 직접
원본 그대로:
```powershell
yt-dlp -f bestaudio --no-playlist -o "audio/%(id)s.%(ext)s" "<URL>"
```
FLAC 변환:
```powershell
yt-dlp -x --audio-format flac --audio-quality 0 -f bestaudio --no-playlist -o "audio/%(id)s.%(ext)s" "<URL>"
```

## 출력
- 폴더: 기본 `audio/`
- 원본 모드: `{video_id}.{m4a|webm|opus}` (유튜브 스트림 종류에 따라)
- FLAC 모드: `{video_id}.flac`

## 작업 완료 알림 (Slack MCP)
스크립트 실행이 성공/실패로 종료되면 Claude는 등록된 Slack MCP의 `slack_send_message` 도구를 호출해 다음 채널에 결과를 알린다.

- 채널 ID: `C0B45N3FYLV` (워크스페이스: COMMAND_CENTER, 채널명: `#slack-mcp`)
- 메시지 템플릿: `:headphones: 음원 추출 [성공/실패] - {video_id} - 모드: {original|flac} - 저장: {파일경로} - 크기: {MB}`

이 채널은 사용자가 Slack MCP를 통한 모든 알림의 기본 수신처로 지정.

## 주의
- 원본이 lossy인 영상은 FLAC로 변환해도 새 음질 정보가 생기지 않는다. 파일 크기만 커진다.
- `--audio-quality 0`은 mp3/m4a 같은 lossy 변환에서만 의미가 있다. flac에서는 무손실이라 영향 없음.
