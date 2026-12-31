# Argo Notes 사용 설명서

Argo Notes는 AI, 인문학, 의학, 항해를 공부하며 자료와 노트를 모으는 개인 학습 위키입니다. 모든 내용은 내 컴퓨터에 일반 Markdown 파일로 저장됩니다.

> **주의:** 공부를 돕는 도구입니다. 진료 판단, 법률 자문, 실제 항해에 사용하지 마세요.

앱 화면은 영어이므로, 이 설명서에서는 버튼과 메뉴 이름을 **굵은 영어**로 적습니다.

## 목차

1. [설치와 실행](#1-설치와-실행)
2. [처음 10분](#2-처음-10분)
3. [Library: 자료 읽기와 찾기](#3-library-자료-읽기와-찾기)
4. [Add: 자료 추가](#4-add-자료-추가)
5. [Notebook: 내 노트](#5-notebook-내-노트)
6. [Planner: 하루 기록](#6-planner-하루-기록)
7. [KRR: 글의 핵심 뽑기](#7-krr-글의-핵심-뽑기)
8. [Lessons: 강의 받아쓰기](#8-lessons-강의-받아쓰기)
9. [Review: 카드 복습](#9-review-카드-복습)
10. [Health, Claude, Settings, About, 타이머](#10-health-claude-settings-about-타이머)
11. [단축키](#11-단축키)
12. [파일 위치와 백업](#12-파일-위치와-백업)
13. [개인정보와 한계](#13-개인정보와-한계)
14. [문제가 생겼을 때](#14-문제가-생겼을-때)

## 1. 설치와 실행

Ubuntu, macOS 15 이상, 64비트 Windows 10과 11(Intel 또는 AMD)에서 쓸 수 있습니다. 먼저 [uv](https://docs.astral.sh/uv/)를 설치합니다. 그다음 프로젝트 폴더에서 터미널(Windows는 PowerShell)을 열고 입력합니다.

| 시스템 | 명령 | 설치된 앱의 위치 |
|---|---|---|
| Ubuntu | `./install.sh` | 앱 메뉴 |
| macOS | `./install.sh` | 홈 폴더의 `Applications`(응용 프로그램) |
| Windows | `powershell -ExecutionPolicy Bypass -File install.ps1` | 시작 메뉴 |

설치하지 않고 바로 실행하려면 `uv run app/argo_notes.py`를 입력합니다. 설치한 뒤 프로젝트 폴더를 옮겼다면 다시 설치하세요.

| 필요한 것 | 용도 | 없을 때 |
|---|---|---|
| `uv` | 앱 실행 | 앱을 설치하거나 실행할 수 없음 |
| Poppler | PDF 읽기 | Ubuntu: `sudo apt install poppler-utils`<br>macOS: `brew install poppler`<br>Windows: `winget install oschwartz10612.Poppler` |
| Claude Code (로그인된 상태) | Claude 기능 | Claude 버튼만 쓸 수 없고 나머지는 그대로 작동 |

앱을 없애려면 `./install.sh --remove`를 입력합니다. Windows에서는 위 명령 끝에 `-Remove`를 붙입니다. 노트와 자료는 지워지지 않습니다.

## 2. 처음 10분

1. **Add** 탭에서 PDF나 웹 주소를 하나 추가합니다.
2. **Library** 탭에서 페이지를 읽고, 문장 끝의 번호를 눌러 원문을 확인합니다.
3. **Notebook** 탭에서 **New note**를 눌러 내 말로 정리합니다.
4. 외우고 싶은 페이지에서 **Memorize this page**를 켭니다.
5. **Review** 탭에서 카드를 만들고 복습합니다.

## 3. Library: 자료 읽기와 찾기

![Library 탭](guide/library.png)

왼쪽에는 분야별 목록, 오른쪽에는 페이지가 나옵니다. 분야는 AI, Humanities(인문학), Medicine(의학), Navigation(항해)입니다.

| 하고 싶은 일 | 방법 |
|---|---|
| 검색 | 위쪽 칸에 단어를 입력합니다. |
| 질문 | 질문을 입력하고 **Ask Claude**를 누릅니다. 답은 **Claude** 탭에 나옵니다. |
| 출처 확인 | 문장 끝의 번호 `[1]`을 누릅니다. |
| 핵심만 보기 | **Summarize in bullets**를 누릅니다. 파일은 바뀌지 않습니다. |
| 파일 추가 | **Add files**를 누르거나, 파일 관리자나 브라우저에서 파일이나 링크를 끌어다 놓습니다. |
| 정렬 바꾸기 | **A–Z** 버튼을 누를 때마다 순서가 뒤집힙니다. |
| 분야 순서 바꾸기 | 분야 이름을 마우스로 끕니다. |
| 페이지의 분야 바꾸기 | 페이지를 다른 분야로 끕니다. |
| 폴더 그림 바꾸기 | 분야나 폴더를 오른쪽 클릭하고 **Symbol**에서 고릅니다. |

**⚠️ verify 표시:** 용량, 기준값, 안전 관련 수치처럼 직접 확인해야 하는 내용입니다. 원문을 읽고 맞는지 확인한 뒤 표시를 누르면 **✅ verified**와 날짜로 바뀝니다. 읽지 않고 누르지 마세요.

위키에 없는 내용을 물으면 "The wiki doesn't know this"라고 답합니다. 이때는 관련 자료를 추가하면 됩니다.

## 4. Add: 자료 추가

![Add 탭](guide/add.png)

1. **Source**에 파일 경로나 `https://` 주소를 넣습니다. 파일은 **Browse…** 버튼으로 고를 수 있습니다.
2. **Title**에 제목을 적습니다. 꼭 필요합니다.
3. **Published**에 발행일을 적습니다. 비워 두어도 됩니다.
4. Claude가 위키 페이지까지 쓰게 하려면 체크 상자를 켭니다. 이때 자료가 Anthropic으로 전송됩니다.
5. **Add source**를 누릅니다.

- **Summarize web page or PDF into a note**는 웹 페이지나 PDF로 출처가 달린 요약 페이지 하나를 만듭니다. 자료가 Anthropic으로 전송됩니다.
- 스캔한 PDF도 읽습니다. 글자 인식은 내 컴퓨터에서 이루어지며, 오래 걸리면 **Stop reading**으로 멈출 수 있습니다. 인식된 숫자는 원문과 꼭 비교하세요.
- Library의 **Add files**는 PDF, MD, TXT, HTML, XML 파일을 복사합니다. 이름이 비슷하거나 서로 연결된 파일도 함께 보여 주므로, 필요 없는 것은 체크를 끄세요. 원래 파일은 그대로 있습니다.

## 5. Notebook: 내 노트

![Notebook 탭](guide/notebook.png)

### 쓰기

| 모드 | 설명 |
|---|---|
| **Read** | 완성된 모습으로 읽습니다. |
| **Live** | 완성된 모습 그대로 편집합니다. Markdown 기호는 커서가 있는 곳에만 보입니다. |
| **Code** | Markdown 원문을 편집합니다. |

노트는 자동으로 저장됩니다. 바로 저장하려면 **Save**, 편집을 끝내려면 **Done**을 누릅니다. 같은 파일이 다른 곳에서도 바뀌었으면 어느 쪽을 남길지 묻습니다.

- **Style**: 굵게, 기울임, 취소선, 형광펜, 빨강, 금색, 청록, 파랑
- **Symbol**: 커서 위치에 픽셀 그림 넣기
- **Journal**: 불릿 저널 기호 ([6장](#불릿-저널) 참고)

### 정리

- **New note**, **New folder**로 새로 만듭니다.
- 노트나 폴더를 끌어서 옮깁니다.
- 오른쪽 클릭이나 **Manage**로 이름 변경(**Rename…**), 이동(**Move to**), 삭제(**Move to trash…**)를 합니다.
- 이름을 바꾸거나 옮기면 그 노트로 가는 링크도 함께 바뀝니다.
- 삭제한 노트는 시스템 휴지통으로 갑니다.

### Library로 보내기

노트를 고르고(여러 개는 Ctrl 또는 Shift와 함께 클릭) **Send to Library**에서 분야를 고릅니다. 파일은 `notes/`에 그대로 있고 Library 목록에도 나타납니다. 되돌리려면 같은 메뉴에서 **Take out of the Library**를 고릅니다.

### 셀로판으로 외우기

빨간 셀로판지처럼 특정 스타일의 글자를 가립니다.

1. 외울 말에 형광펜이나 빨강 같은 스타일을 줍니다.
2. **Cellophane**에서 가릴 스타일을 고릅니다. 처음에는 형광펜과 빨강이 선택되어 있습니다.
3. **F8**로 덮거나 걷습니다.
4. 가려진 곳을 누르면 그 부분만 보입니다.

## 6. Planner: 하루 기록

![Planner 탭](guide/planner.png)

하루에 모눈종이 한 장이 있습니다. 왼쪽 달력에서 날짜를 고르고, **Today**로 오늘로 돌아옵니다. **Write now**는 지금 시각을 적고 바로 쓸 수 있게 해 줍니다. 저장은 자동입니다.

### 칸 다루기

엑셀과 비슷합니다. 칸을 고르고 바로 입력하면 됩니다. 여러 칸은 마우스로 끌거나 **Shift+화살표**로 고릅니다. 오른쪽 클릭하면 모든 기능이 나옵니다.

| 버튼 | 기능 |
|---|---|
| **Task box** | 체크할 수 있는 할 일 상자. 누르거나 Space로 완료합니다. |
| **Symbol** | 칸에 그림 넣기 |
| **Stamp** | 현재 시각, 한 달 달력, 주간 계획표, Claude 그림 |
| **Style** | 글자 스타일 |
| **Merge** | 칸 합치기. 합친 칸에서는 **Unmerge**로 바뀝니다. |
| **Lines** | 테두리와 선. 종류와 색을 고릅니다. |
| **Highlight** | 칸이나 상자 테두리에 형광펜 칠하기 |
| **Erase** | 고른 칸의 글자, 선, 색, 그림, 화살표를 모두 지우기 |
| **Undo**, **Redo** | 되돌리기, 다시 하기 |

Delete 키는 내용만 지우고 선과 합친 칸은 남깁니다. 모두 지우려면 **Erase**를 쓰세요.

### 마인드맵

1. 칸을 고르고 **Box**를 눌러 상자를 만들고 글을 씁니다.
2. **Branch**를 누르면 오른쪽에 화살표로 이어진 새 상자가 생깁니다.
3. 떨어진 상자를 이으려면 **Arrow**를 누르고 도착할 칸을 클릭합니다. Esc로 취소합니다.

### 칸 가리기

칸을 고르고 **Shift+F8**을 누르면 칸 전체를 가립니다. **Cellophane** 메뉴의 **Uncover the whole page**로 모두 걷습니다.

### 불릿 저널

**Journal** 버튼이나 단축키로 줄이나 칸에 기호를 붙입니다. Notebook에서도 똑같이 작동합니다.

| 단축키 | 이름 | 뜻 |
|---|---|---|
| Ctrl+1 | **Task** | 할 일 |
| Ctrl+2 | **Done** | 끝난 일 |
| Ctrl+3 | **Moved on** | 다음으로 넘긴 일 |
| Ctrl+4 | **Scheduled** | 날짜를 정한 일 |
| Ctrl+5 | **Dropped** | 하지 않기로 한 일 |
| Ctrl+6 | **Event** | 일정 |
| Ctrl+7 | **Note** | 메모 |
| Ctrl+0 | **No bullet** | 기호 없애기 |

**Journal** 메뉴에서는 끝나지 않은 일을 다른 날로 옮기거나(**Move…**, **Schedule…**), 지난날의 남은 일을 가져오거나(**Bring…**), 월간 기록(**Monthly log**)과 6개월 계획(**Future log**)을 넣을 수 있습니다.

## 7. KRR: 글의 핵심 뽑기

![KRR 탭](guide/krr.png)

KRR(Knowledge Representation & Reasoning, 지식 표현과 추론)은 글에서 핵심 단어와 문장을 뽑아 그림으로 보여 줍니다.

1. **Choose a text**에서 고릅니다. 페이지, 분야 전체, 내 노트, 폴더, 강의, 복사한 글을 쓸 수 있습니다.
2. 오른쪽 위에서 그림 종류와 단어 수(12, 20, 30)를 고릅니다.
3. 상자를 누르면 그 단어가 나오는 문장이 왼쪽에 보입니다. 상자는 끌어서 옮길 수 있습니다.
4. **Keep as a note**를 누르면 `notes/KRR/`에 노트로 저장됩니다. 노트 끝의 **Techniques**에 사용한 기법이 정리됩니다.

| 그림 | 보여 주는 것 |
|---|---|
| **Knowledge graph** | 무엇이 무엇을 하는지, 글에 나온 사실 관계 |
| **Rhetorical structure** | 원인, 대조, 예시처럼 글의 부분들이 서로 맡은 역할. 왼쪽일수록 요점에 가깝습니다. |
| **Semantic network** | 같은 문장에 함께 나오는 단어. 선이 굵을수록 자주 함께 나옵니다. |
| **Vector embeddings** | 비슷한 문맥에서 쓰여 의미가 가까운 단어 |
| **Graph embeddings** | 글의 사실로 추측한 새로운 관계. `?`가 붙은 점선은 글에 없는 추측입니다. |
| **Ontology** | 무엇이 무엇의 한 종류인지 나타내는 분류 |

결과는 내 컴퓨터에서 규칙과 통계로 계산한 것이라 거칠 수 있습니다. 원문과 비교하세요. **Read closer with Claude**를 누르면 Claude가 더 자세히 읽습니다. 이때 글이 Anthropic으로 전송됩니다.

## 8. Lessons: 강의 받아쓰기

Korean Lesson STT가 만든 강의 받아쓰기가 Library의 **Lessons**에 나타납니다. 기본 위치는 `~/Documents/Korean Lessons`이며, 다른 폴더를 쓰려면 환경 변수 `ARGO_LESSONS`에 경로를 지정합니다.

- **Write a note**를 누르면 받아쓰기 옆에서 노트를 쓸 수 있습니다. 이미 노트가 있으면 버튼이 **Open its note**로 바뀝니다.
- 시각을 누르면 영상의 그 순간이 열립니다.
- 강의나 폴더를 오른쪽 클릭하면 KRR에서 열거나(**Open in KRR**) 복습에 넣을 수 있습니다(**Review this lesson**).

받아쓰기 파일은 수정되지 않으며, Claude로 보내지도 않습니다. 자동으로 받아쓴 글이라 틀린 부분이 있을 수 있습니다.

## 9. Review: 카드 복습

![Review 탭](guide/review.png)

### 카드 만들기

1. **Pages to learn**에서 외울 페이지를 고릅니다. Library의 **Memorize this page**와 같습니다.
2. **Draft cards with Claude**를 누릅니다. 페이지 내용이 Anthropic으로 전송됩니다.

강의 카드는 Claude 없이 내 컴퓨터에서 만들어집니다.

### 복습하기

1. 왼쪽 위에서 카드 묶음을 고릅니다. **All cards**는 전체입니다.
2. 머릿속으로 먼저 답한 뒤 **Space**를 누릅니다.
3. 얼마나 잘 기억했는지 고릅니다.

| 키 | 버튼 | 고르는 때 |
|---|---|---|
| 1 | **Again** | 몰랐다 |
| 2 | **Hard** | 알았지만 매우 힘들었다 |
| 3 | **Good** | 알았다 |
| 4 | **Easy** | 바로 알았다 |

버튼에는 카드가 언제 다시 나오는지 적혀 있습니다. 기억할 확률이 약 90%로 떨어질 때쯤 다시 나오며, 아래 곡선이 그 변화를 보여 줍니다. 이 확률은 FSRS 모델의 추정값이지 기억력을 잰 값이 아닙니다.

카드에 **NOT VERIFIED**가 보이면 아직 원문과 비교하지 않은 내용입니다. **Open the source**로 확인하세요.

## 10. Health, Claude, Settings, About, 타이머

### Health

위키에 문제가 있는지 검사합니다. 일주일에 한 번쯤 보면 좋습니다. `[error]`는 고쳐야 할 문제, `[warning]`은 살펴볼 점입니다.

| 표시 | 뜻 |
|---|---|
| `broken-citation` | 출처 링크가 끊어짐 |
| `uncited` | 출처가 없는 주장 |
| `unverified` | 아직 직접 확인하지 않은 수치 |
| `stale` | 확인한 지 오래된 페이지 |
| `orphan` | 다른 페이지에서 연결되지 않은 페이지 |
| `raw-changed` | 원본 파일이 바뀜 |
| `decision-overdue` | 검토일이 지난 결정 |
| `patient-data` | 환자 정보로 보이는 내용 |

**Run checks again**은 다시 검사하고, **Check contradictions with Claude**는 페이지끼리 모순되는 내용을 찾습니다.

### Claude

Claude의 답과 작업 결과가 나옵니다. 몇 분 걸릴 수 있으며 **Stop**으로 멈춥니다. 앱에서 부른 Claude는 `wiki/`와 `cards/`에만 쓸 수 있고 내 노트는 고치지 못합니다.

### Settings

| 항목 | 선택 |
|---|---|
| **Theme** | Rosé Pine, Catppuccin, Gruvbox, System colors |
| **Light or dark** | **Match system**(시스템 설정 따르기), **Light**, **Dark** |
| **Font** | 글꼴. **Letters**가 **Smooth**일 때 적용됩니다. |
| **Font size** | 10–28 |
| **Style** | 보통, 기울임, 굵게, 굵은 기울임 |
| **Letters** | **Pixel (Galmuri)** 또는 **Smooth** |

바꾸면 바로 적용됩니다. **Back to the first look**으로 처음 모습으로 돌아갑니다.

### About

오른쪽 위 **About** 버튼에서 버전, 만든 사람, 주소와 QR 코드를 볼 수 있습니다.

### 타이머

![타이머](guide/timer.png)

창 맨 아래에 있으며 모든 탭에서 보입니다. 탭을 바꿔도 계속 흐릅니다. 노트를 전체 화면(F11)으로 볼 때는 숨지만 시간은 계속 갑니다.

| 모드 | 기능 |
|---|---|
| **Deep work** | 1시간 30분 집중한 뒤 15분 휴식이 저절로 이어집니다. 집중이 끝날 때와 휴식이 끝날 때 소리로 알립니다. 휴식이 끝나면 멈추며, **Start**를 누르면 다시 시작합니다. |
| **Count** | 0부터 흐른 시간을 잽니다. |
| **Metronome** | 시간을 재면서 똑딱 소리를 냅니다. 1분에 40, 60, 80, 100, 120번 중에서 고르며, 60이면 1초에 한 번입니다. |

**Start**로 시작하고 **Pause**로 멈추고 **Reset**으로 처음으로 돌립니다. 모드를 바꾸려면 먼저 **Reset**을 누르세요. 고른 모드와 빠르기는 기억하지만, 앱을 닫으면 잰 시간은 남지 않습니다. 컴퓨터가 절전 상태인 동안에는 시간이 가지 않습니다.

## 11. 단축키

Mac에서는 Ctrl 대신 ⌘를 누릅니다. F2, F8, F11은 fn을 함께 눌러야 할 수 있습니다.

| 어디서 | 키 | 기능 |
|---|---|---|
| Notebook | Ctrl+S | 저장 |
| Notebook | F11 | 노트만 전체 화면으로 보기 |
| Notebook 목록 | F2 | 이름 바꾸기 |
| Notebook 목록 | Delete | 휴지통으로 보내기 |
| Notebook, Planner | Ctrl+B / Ctrl+I / Ctrl+M | 굵게 / 기울임 / 형광펜 |
| Notebook, Planner | Ctrl+1–7, Ctrl+0 | 불릿 저널 기호, 없애기 |
| Notebook, Planner | F8 | 셀로판 덮기, 걷기 |
| Planner | Shift+F8 | 고른 칸 가리기 |
| Planner | 화살표, Shift+화살표 | 칸 이동, 여러 칸 고르기 |
| Planner | Enter, F2 | 다음 줄로, 칸 내용 고치기 |
| Planner | Space | 할 일 완료 |
| Planner | Ctrl+C / X / V | 복사 / 잘라내기 / 붙여넣기 |
| Planner | Ctrl+Z, Ctrl+Y | 되돌리기, 다시 하기 |
| Planner | Delete, Ctrl+Delete | 내용만 지우기, 모두 지우기 |
| Review | Space, 1–4 | 답 보기, 평가하기 |

## 12. 파일 위치와 백업

| 폴더 | 내용 |
|---|---|
| `notes/` | 내가 쓴 노트 |
| `notes/Planner/` | 플래너 |
| `notes/KRR/` | KRR에서 저장한 노트 |
| `wiki/` | Claude가 쓴 위키 페이지 |
| `raw/` | 원본 자료. 고치거나 지우지 마세요. |
| `text/` | 원본에서 뽑은 글 |
| `cards/`, `review/` | 복습 카드와 일정 |
| `decisions/` | 내 결정 기록 |

앱은 백업을 따로 만들지 않습니다. 프로젝트 폴더 전체를 정기적으로 다른 곳에 복사해 두세요. `raw/`, `text/`, `notes/`, `decisions/`, `years/`, `review/`는 Git에 포함되지 않으므로 Git만으로는 백업되지 않습니다.

## 13. 개인정보와 한계

- 검색, 복습, 검사, KRR 계산, 글자 인식은 모두 내 컴퓨터에서 이루어집니다.
- Claude 기능은 읽는 내용을 Anthropic으로 보냅니다.
- **환자를 알아볼 수 있는 정보는 절대 넣지 마세요.** 자동 검사는 등록 번호와 생년월일만 찾고 이름은 찾지 못합니다.
- 출처가 있다고 해서 내용이 맞다는 뜻은 아닙니다. 중요한 내용은 원문과 비교하세요.
- 프로젝트 폴더에는 저작권이 있는 자료와 내 노트가 들어 있습니다. Git 저장소에는 빠져 있지만, 폴더 자체는 공개하지 마세요.

## 14. 문제가 생겼을 때

| 증상 | 해결 |
|---|---|
| "Claude Code not found" | Claude Code를 설치하고 로그인합니다. |
| Claude가 도중에 멈춤 | **Claude** 탭에서 이유를 확인합니다. |
| "Not sent" | 환자 정보로 보이는 내용이 있어 보내지 않은 것입니다. 해당 내용을 지우세요. |
| PDF를 읽지 못함 | Poppler가 설치되어 있는지([1장](#1-설치와-실행)), PDF에 암호가 걸려 있지 않은지 확인합니다. |
| 타이머에 "no sound"가 보임 | 스피커를 확인합니다. Ubuntu에서는 `sudo apt install alsa-utils`도 입력합니다. |
| 강의가 보이지 않음 | 받아쓰기 폴더의 위치와 `ARGO_LESSONS`를 확인합니다. |
| KRR 그림이 비어 있음 | 더 긴 글이나 다른 그림을 고릅니다. |
| 글꼴을 바꿔도 그대로임 | **Settings**의 **Letters**를 **Smooth**로 바꿉니다. |
| 지운 노트를 되찾고 싶음 | 시스템 휴지통에서 복원합니다. |
