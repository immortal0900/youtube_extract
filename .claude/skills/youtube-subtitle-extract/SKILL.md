---
name: youtube-subtitle-extract
description: YouTube 영상의 자막(공식 자막 + 자동 생성 자막)을 yt-dlp로 추출해 SRT로 저장하고, 이어서 "어/음" 추임새·말더듬 같은 군더더기를 제거한 읽기 좋은 마크다운(.clean.md)까지 한 번에 만든다. 내용은 최대한 보존하고 요약하지 않는다. 한국어 트리거 "자막 추출", "유튜브 자막", "스크립트 추출", "자막 정리", "transcript", "subtitle" 중 하나가 등장하고 URL이 함께 주어지면 발동. 영어/한국어 우선, 다른 언어는 옵션으로 지정 가능. yt-dlp 공식 권장 옵션(`--write-auto-subs --sub-langs --convert-subs srt --skip-download`) 기반.
---

# YouTube 자막 추출 + 정리 스킬

## 본질
YouTube 영상의 발화 내용을 텍스트로 가져오고(추출), 그 텍스트에서 의미 없는
군더더기만 걷어내 사람이 읽기 좋은 글로 만드는(정리) 것이 목적이다. 영상/오디오는
받지 않는다. 공식 자막이 있으면 정확도가 높고, 없으면 자동 생성 자막(ASR)으로 대체한다.

이 스킬은 **두 단계가 한 흐름**이다: ① SRT 추출 → ② SRT 정리(.clean.md).
사용자가 자막을 요청하면 추출 후 곧바로 정리까지 제안·수행한다.
(원본 .srt만 필요한 경우 정리 단계를 건너뛸 수 있다.)

## 검증 출처 (계단식 3단계)
- **1차 도구**: youtube-transcript-api (https://github.com/jdepoix/youtube-transcript-api)
  - YouTube의 timedtext API를 직접 호출하는 검증된 Python 라이브러리
  - 자동 자막 + 번역 자막(translatable) 지원, SRTFormatter 내장
- **2차 폴백**: yt-dlp GitHub README의 Subtitle Options
  - `--write-subs` / `--write-auto-subs` / `--sub-langs LANGS` / `--convert-subs FORMAT` / `--skip-download`
- **3차 폴백 (자막이 아예 없는 영상)**: [[youtube-stt-extract]] 스킬을 subprocess로 자동 호출
  - 음원 추출(youtube-audio-extract) → faster-whisper STT → SRT 생성
  - 기본 모델: `medium` (정확도/속도 균형, CPU에서 약 10~15분)
  - 끄려면 `extract_subs.py`의 5번째 인수에 `no` 전달 (`STT폴백=no`)

YouTube가 yt-dlp의 자막 endpoint에 봇 탐지를 강하게 걸어 HTTP 429를 반환하는 경우가
잦다. 그래서 transcript-api를 1차로, yt-dlp를 2차로 둔다. 두 길이 다 막히는
영상(자막이 비활성화·미생성된 영상)은 3차 STT 폴백으로 자동 처리한다.

---

## 1단계: 자막 추출 (SRT)

### 1) Python 스크립트 직접 실행
```powershell
python .claude/skills/youtube-subtitle-extract/extract_subs.py "<URL>" [출력_폴더=script] [언어목록=ko,en] [STT폴백=yes] [STT모델=medium]
```
예시(기본 폴백 켬, medium 모델):
```powershell
python .claude/skills/youtube-subtitle-extract/extract_subs.py "https://youtu.be/is0zk47UjRc"
```
예시(STT 폴백 끔, 자막 없으면 그대로 종료):
```powershell
python .claude/skills/youtube-subtitle-extract/extract_subs.py "<URL>" script ko,en no
```
예시(자막 없을 때 large-v3로 최고 정확도 STT):
```powershell
python .claude/skills/youtube-subtitle-extract/extract_subs.py "<URL>" script ko,en yes large-v3
```

### 2) yt-dlp CLI 직접
```powershell
yt-dlp --write-auto-subs --write-subs --sub-langs "ko,en" --convert-subs srt --skip-download -o "script/%(id)s.%(ext)s" "<URL>"
```

### 1단계 출력
- 폴더: 기본 `script/` (호출 시 변경 가능)
- 파일: `{video_id}.{lang}.srt` (예: `is0zk47UjRc.ko.srt`)

---

## 2단계: 자막 정리 (.clean.md)

추출이 끝나면 곧바로 정리를 수행한다. **요약이 아니라 정제다** — 분량이 줄어드는 건
군더더기를 뺐기 때문이어야 하며, 내용을 압축했기 때문이면 안 된다.

### 2-1) 전처리 (Python, 기계적·안전)
`srt_to_text.py`가 SRT에서 번호 줄과 타임스탬프 줄을 떼고, 발화 텍스트만 하나의
흐름으로 이어 붙인다. 연속 중복 줄은 제거한다. 이 단계는 의미를 절대 바꾸지 않는다.
```powershell
python .claude/skills/youtube-subtitle-extract/srt_to_text.py "script/{video_id}.{lang}.srt"
# -> script/{video_id}.{lang}.raw.txt 생성
```

### 2-2) 정제 (LLM, Claude 본인)
전처리된 `.raw.txt`를 Read한 뒤, 아래 규칙에 따라 군더더기를 제거하고 마크다운으로
정리해 `script/{video_id}.{lang}.clean.md`로 저장한다.

#### 삭제 (이런 것만 지운다)
- 추임새·간투사: "어", "음", "아", "그", "뭐", 무의미하게 쓰인 "이제/막/약간"
- 말 더듬·반복: 같은 단어/구절을 더듬어 반복한 것 ("그래서 그래서" → "그래서")
- 자동 자막의 중복·잘림으로 생긴 깨진 조각, 의미 없는 연결 군더더기 ("자 이제", "어 그래서 뭐")

#### 보존 (절대 건드리지 않는다)
- **모든 실질 내용**: 주장, 설명, 예시, 이유, 비유
- 숫자, 고유명사, 제품·도구 이름, 인용
- 논리 흐름과 순서 — 화자가 말한 순서를 바꾸지 않는다

#### 금지 (이걸 하면 실패)
- ❌ 요약·압축 (두 문장을 한 문장으로 줄이지 않음)
- ❌ 의역으로 정보 누락 — 살리기 애매하면 **살리는 쪽**을 택한다
- ❌ 원문에 없는 정보·해석·결론을 새로 지어내기

#### 허용 (읽기 좋게)
- 구어체 어미·조사를 자연스러운 문어체로 최소 손질 (일관되게)
- 의미 단위로 문단 나누기
- 주제가 확실히 전환되는 곳에만 `##` 소제목 (원문에 근거 있을 때만)

### 2단계 출력 형식 (마크다운)
```markdown
# {영상 제목 또는 자막 주제}

> 출처: {원본 srt 경로} · 정제: youtube-subtitle-extract 2단계

{의미 단위 문단들. 필요 시 ## 소제목으로 구획.}
```
- 파일: `script/{video_id}.{lang}.clean.md` (UTF-8)
- 원본 `.srt`와 `.raw.txt`는 그대로 남긴다 (원본 보존, 재정제 가능)

### 정제 검증 (저장 전 자문)
- 원본의 실질 정보 중 빠진 것이 있는가? → 있으면 복원
- 분량이 줄어든 이유가 "군더더기 제거"인가 "내용 압축"인가? → 후자면 되돌림
- 화자가 말하지 않은 문장을 넣지 않았는가?

### 매우 긴 자막
`.raw.txt`를 부분(offset/limit)으로 나눠 읽고, 정제 결과를 이어 붙여 하나의
`.clean.md`로 저장한다. 순서·연속성을 유지할 것.

---

## 재사용 메모 (다른 스킬에서)
[[youtube-stt-extract]]가 생성한 SRT 등 **임의의 .srt도 2단계(전처리+정제)를 그대로
적용**할 수 있다. SRT 정리 로직의 SSoT는 이 스킬의 2단계다 — 정리 규칙을 바꿀 때는
여기만 고친다.

## 작업 완료 알림 (Slack MCP)
추출·정리가 끝나면 Claude는 등록된 Slack MCP의 메시지 도구로 다음 채널에 결과를 알린다.
- 채널 ID: `C0B45N3FYLV` (워크스페이스: COMMAND_CENTER, 채널명: `#slack-mcp`)
- 메시지 템플릿: `:writing_hand: 자막 추출+정리 [성공/실패] - {video_id} - 저장: {clean.md 경로}`
- Slack MCP가 미인증이면 발송을 건너뛰고 사용자에게 인증 여부를 묻는다.

## 사전 의존성
```powershell
pip install youtube-transcript-api yt-dlp[default,curl-cffi]
```
(정리 2단계의 전처리 스크립트는 표준 라이브러리만 사용 — 추가 설치 불필요. 정제는 Claude가 직접 수행.)

## 트러블슈팅
- **HTTP 429 / IpBlocked**: YouTube가 IP를 차단. 영어 원본 자동 자막은 받아지지만 번역(translate) endpoint는 별도로 막힐 수 있다. 5~30분 대기 후 재시도, 또는 다른 네트워크에서 시도. 클라우드 IP는 항상 차단됨.
- **자막이 없음**: 일부 영상은 자막 자체가 비활성화. `yt-dlp --list-subs <URL>`로 확인. **자막이 아예 없는 경우 스크립트가 자동으로 [[youtube-stt-extract]](음성 인식, 기본 medium 모델)로 폴백해 SRT를 생성한다.** 의도치 않게 긴 STT 작업이 시작되는 걸 막으려면 인수 `STT폴백=no`를 전달.
- **인코딩 깨짐**: SRT/raw.txt/clean.md 모두 UTF-8. 콘솔 출력의 한글이 깨져 보여도 파일은 정상.
- **번역 자막만 필요한 경우**: 영상이 영어로 진행되고 한국어 자막이 필요하면 transcript-api가 자동으로 en→ko 번역을 시도. 단 번역 API가 IP 차단 시 원본만 받음.
- **전처리 결과가 비어 있음**: 입력이 정상 SRT가 아닐 수 있다. 파일 앞부분을 확인.
