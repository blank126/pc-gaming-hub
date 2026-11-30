import os
import json
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv(override=True)
api_key = os.getenv("GEMINI_API_KEY", "").strip()
client = genai.Client(api_key=api_key)


def get_candidate_models() -> list[str]:
    """현재 API 키에서 사용 가능한 최신 Flash 모델 우선순위 목록을 반환합니다."""
    candidates = []
    try:
        models = [m.name.replace("models/", "") for m in client.models.list()]
        for preferred in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.0-flash", "gemini-3-flash-preview"]:
            if preferred in models:
                candidates.append(preferred)
        for m in models:
            if "flash" in m.lower() and "2.5" not in m and "2.0" not in m and m not in candidates:
                candidates.append(m)
    except Exception:
        pass
    return candidates if candidates else ["gemini-3.5-flash-lite"]


CANDIDATE_MODELS = get_candidate_models()


class GameMetadata(BaseModel):
    raw_name: str = Field(description="원본 바로가기 파일명")
    is_game: bool = Field(description="실제 게임이 맞으면 True, 유틸리티/문서/일반 앱이면 False")
    official_title: str = Field(description="한국어 정식 게임 명칭 (한글 명칭이 있는 게임은 반드시 한국어로 통일, 예: '아주르 프로밀리아', '명조: 워더링 웨이브', '림버스 컴퍼니') ('- 복사본' 등 불필요한 수식어 제거)")
    genre: str = Field(description="대표 장르 (예: 액션 RPG, 오픈월드 RPG, FPS, MOBA, 로그라이크, 전략, 시뮬레이션, 샌드박스)")
    play_style: str = Field(description="플레이 성향 태그 (예: #고난도 #싱글플레이 #스토리중심)")
    summary: str = Field(description="게임의 핵심 특징을 담은 1줄 요약 (한국어)")


class GameClassificationWorkflowResult(BaseModel):
    games: list[GameMetadata]


def _call_with_retry(contents, config, max_retries=3):
    """503 서버 과부하 시 자동 재시도 및 보조 모델 전환(Fallback)을 수행합니다."""
    last_error = None
    for attempt in range(max_retries):
        model_to_use = CANDIDATE_MODELS[attempt % len(CANDIDATE_MODELS)]
        try:
            return client.models.generate_content(
                model=model_to_use,
                contents=contents,
                config=config,
            )
        except Exception as e:
            last_error = e
            if "503" in str(e) or "UNAVAILABLE" in str(e) or "429" in str(e):
                time.sleep(1.5 * (attempt + 1))
                continue
            raise e
    raise last_error


def run_classification_workflow(scanned_items: list[dict]) -> list[dict]:
    """[Workflow] 스캔된 파일 목록 -> 게임 판별 및 메타데이터 생성 -> 정제된 리스트 반환"""
    if not scanned_items:
        return []

    raw_names = [item["raw_name"] for item in scanned_items]
    path_map = {item["raw_name"]: item for item in scanned_items}

    prompt = f"""
    다음은 사용자의 Windows 바탕화면에서 스캔된 바로가기 아이콘 이름 목록입니다.
    각 항목을 분석하여:
    1. 실제 PC 게임인지 판별하세요(is_game). 게임이 아닌 유틸리티, 폴더, 웹 브라우저, 순수 게임 런처/플랫폼(Steam, Epic Games Launcher, Google Play Games, Battle.net, Riot Client, EA App, Ubisoft Connect 등)은 반드시 False로 분류하세요. (단, Minecraft Launcher처럼 단일 게임을 바로 실행하는 런처는 True로 분류하세요.)
    2. 게임이 맞다면 정식 게임명(official_title)에서 '- 복사본', '바로 가기' 등을 제거하고 깔끔한 정식 명칭으로 정리하세요.
    3. 대표 장르, 해시태그 3개, 매력적인 1줄 요약을 작성하세요.

    [스캔된 목록]
    {json.dumps(raw_names, ensure_ascii=False)}
    """

    response = _call_with_retry(
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=GameClassificationWorkflowResult,
            temperature=0.2,
        ),
    )

    parsed = json.loads(response.text)
    enriched_games = []

    for g in parsed.get("games", []):
        if g["is_game"] and g["raw_name"] in path_map:
            info = path_map[g["raw_name"]]
            enriched_games.append({
                "raw_name": g["raw_name"],
                "title": g["official_title"],
                "genre": g["genre"],
                "play_style": g["play_style"],
                "summary": g["summary"],
                "shortcut_path": info["shortcut_path"],
                "target_path": info["target_path"],
                "icon_b64": info.get("icon_b64", ""),
            })

    return enriched_games


def ask_gaming_agent(user_query: str, installed_games: list[dict], launch_callback):
    """[AI Agent] 사용자 질문을 해석해 보유 게임 조회 또는 게임 직접 실행 Tool을 자율적으로 호출"""
    launched_game_name = None

    def get_my_installed_games() -> str:
        """현재 사용자 PC에 설치되어 허브에 등록된 게임 목록과 장르, 설명을 JSON으로 조회합니다."""
        simple_list = [
            {"title": g["title"], "genre": g["genre"], "style": g["play_style"], "summary": g["summary"]}
            for g in installed_games
        ]
        return json.dumps(simple_list, ensure_ascii=False)

    def execute_game_by_title(game_title: str) -> str:
        """사용자가 요청하거나 추천받은 특정 게임을 PC에서 즉시 실행합니다."""
        nonlocal launched_game_name
        for g in installed_games:
            if game_title.lower() in g["title"].lower() or g["title"].lower() in game_title.lower():
                success, msg = launch_callback(g["shortcut_path"])
                if success:
                    launched_game_name = g["title"]
                    return f"'{g['title']}' 게임을 성공적으로 실행했습니다."
                return f"실행 실패: {msg}"
        return f"'{game_title}' 게임을 설치된 목록에서 찾지 못했습니다."

    system_instruction = """
    당신은 사용자의 PC 게이밍 허브에 내장된 똑똑한 'AI 게이밍 비서 에이전트'입니다.
    - 사용자가 게임 추천을 원하면 반드시 `get_my_installed_games` 도구를 먼저 호출해 사용자 PC에 실제로 깔려 있는 게임 중에서 추천하세요.
    - 사용자가 특정 게임을 켜달라거나 실행해 달라고 하면 `execute_game_by_title` 도구를 호출해 실제로 실행하세요.
    - 답변은 친근하고 간결하게 한국어로 작성하세요.
    """

    response = _call_with_retry(
        contents=user_query,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[get_my_installed_games, execute_game_by_title],
            temperature=0.4,
        ),
    )

    return response.text, launched_game_name


