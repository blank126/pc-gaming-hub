# 🎮 Gaming Hub: AI 기반 PC 게임 자동 수집·정리 스마트 런처

흩어져 있는 PC 게임(Steam, Epic Games, Riot Games, 단독 설치 게임 등)을 자동으로 탐지·분류하고, 바탕화면 아이콘 정리부터 자연어 기반 게임 추천 및 즉시 실행까지 지원하는 **Hybrid AI(Workflow + AI Agent) 데스크톱 런처**입니다.

---

## 1. 주요 기능
* **통합 게임 스캔 (`src/scanner.py`):** 바탕화면(`.lnk`, `.url`), 시작 메뉴, 주요 게임 설치 폴더(`Steam`, `Riot`, `Epic`, `Games`)를 통합 탐색해 설치된 게임을 자동 수집합니다.
* **AI 게임 판별 및 메타데이터 정제 Workflow (`src/ai_engine.py`):** Gemini API Structured Output(Pydantic)을 활용해 일반 유틸리티·순수 런처를 제외하고, 한·영 표기가 혼재된 게임명을 한국어 정식 타이틀로 통일하며 장르 및 특징 요약을 생성합니다.
* **캐주얼 장르 심볼 배너 UI (`app.py`):** 플랫폼별로 제각각인 아이콘 대신 장르별 맞춤 심볼 배너와 장르 필터·정렬 기능을 제공하여 직관적인 라이브러리 가독성을 구현했습니다.
* **바탕화면 원클릭 자동 정리:** 바탕화면에 흩어진 게임 바로가기를 `🎮 게임 모음` 폴더로 일괄 정리하고, 이동 후에도 허브 내에서 즉시 실행되도록 경로를 자동 동기화합니다.
* **AI 게이밍 비서 Agent:** 사용자의 자연어 질문(추천 요청, 특정 게임 실행 명령)을 해석해 보유 게임 조회 도구(`get_my_installed_games`)와 게임 실행 도구(`execute_game_by_title`)를 자율적으로 호출합니다.

---

## 2. 사용 기술 (Tech Stack)
* **Language:** Python 3.11+
* **Frontend / UI:** Streamlit (Custom Dark Glassmorphism CSS)
* **AI / LLM:** Google Gemini API (`google-genai`, `gemini-3.5-flash-lite`), Pydantic (Structured Outputs & Function Calling)
* **Windows System Integration:** `pywin32` (Win32 COM, `WScript.Shell`), `Pillow`

---

## 3. 시스템 처리 흐름도

```mermaid
flowchart TD
    A[사용자 실행 / 새 게임 자동 스캔] --> B[로컬 시스템 통합 스캔<br/>바탕화면 · 시작 메뉴 · 설치 폴더]
    B --> C[Win32 COM & .url 파싱<br/>실행 대상 경로 추출]
    C --> D{AI Workflow<br/>Gemini Structured Output}
    D -->|유틸리티/순수 런처| E[필터링 제외]
    D -->|실제 게임 판별| F[한국어 정식 명칭 통일 · 장르 분류 · 중복 병합]
    F --> G[(games_cache.json 저장)]
    G --> H[Gaming Hub UI 렌더링<br/>캐주얼 장르 배너 · 필터/정렬 · 바탕화면 정리]

    U[사용자 자연어 입력<br/>AI 게이밍 비서] --> I{AI Agent<br/>Gemini Function Calling}
    I -->|보유 게임 조회 필요| J[Tool: get_my_installed_games]
    I -->|게임 실행 요청| K[Tool: execute_game_by_title]
    J --> I
    K --> L[Windows 프로세스 즉시 실행]
    I --> M[최종 응답 및 실행 알림 출력]
