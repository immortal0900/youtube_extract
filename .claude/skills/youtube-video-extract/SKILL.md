---
name: youtube-video-extract
description: YouTube 영상을 최고 화질로 다운로드한다. yt-dlp 공식 권장 `-f "bestvideo*+bestaudio/best" --merge-output-format mp4` 사용. 한국어 트리거 "영상 추출", "유튜브 다운로드", "비디오 다운", "video download", "mp4 추출" 등에 발동.
---

# YouTube 영상 추출 스킬 (최고 화질)

## 본질
유튜브가 제공하는 최고 화질 비디오 스트림과 최고 음질 오디오 스트림을 따로 받아 ffmpeg로 병합해 단일 mp4 파일을 만든다.

YouTube는 DASH 방식으로 비디오와 오디오를 분리 송출하므로 `best` 단독으로는 1080p 이상을 받을 수 없다. `bestvideo*+bestaudio`가 진짜 최고 화질이다.

## 검증 출처
- yt-dlp GitHub README의 Format Selection 섹션
  - `-f, --format FORMAT`: Video format code, see "FORMAT SELECTION"
  - `bestvideo*+bestaudio/best`: 최고 화질 비디오와 최고 음질 오디오를 병합, 실패 시 단일 best로 폴백
  - `--merge-output-format FORMAT`: Containers that may be used when merging formats
- ffmpeg가 PATH에 있어야 병합 가능

## 사용 방법

### 1) Python 스크립트
```powershell
python .claude/skills/youtube-video-extract/extract_video.py "<URL>" video
```

### 2) yt-dlp CLI 직접
```powershell
yt-dlp -f "bestvideo*+bestaudio/best" --merge-output-format mp4 --no-playlist -o "video/%(id)s.%(ext)s" "<URL>"
```

### 자막 임베드 옵션
영상에 자막을 함께 박고 싶다면:
```powershell
yt-dlp -f "bestvideo*+bestaudio/best" --merge-output-format mp4 --write-auto-subs --sub-langs "ko,en" --embed-subs --no-playlist -o "video/%(id)s.%(ext)s" "<URL>"
```

## 출력
- 폴더: 기본 `video/`
- 파일: `{video_id}.mp4`

## 작업 완료 알림 (Slack MCP)
스크립트 실행이 성공/실패로 종료되면 Claude는 등록된 Slack MCP의 `slack_send_message` 도구를 호출해 다음 채널에 결과를 알린다.

- 채널 ID: `C0B45N3FYLV` (워크스페이스: COMMAND_CENTER, 채널명: `#slack-mcp`)
- 메시지 템플릿: `:movie_camera: 영상 추출 [성공/실패] - {video_id} - 자막 임베드: {yes|no} - 저장: {파일경로} - 크기: {MB}`

이 채널은 사용자가 Slack MCP를 통한 모든 알림의 기본 수신처로 지정.

## 주의
- ffmpeg 필수. `where ffmpeg`로 확인.
- 4K/8K 영상은 파일이 매우 크다(GB 단위). 디스크 여유 확인.
- 일부 영상은 DRM/제한으로 최고 화질이 차단될 수 있음.
