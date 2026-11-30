import os
import json
import hashlib
from datetime import datetime
import streamlit as st
from src.scanner import scan_desktop_shortcuts, launch_game, clean_desktop_icons
from src.ai_engine import run_classification_workflow, ask_gaming_agent

DATA_FILE = "games.json"

st.set_page_config(
    page_title="Gaming Hub",
    page_icon="🎮",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    /* 1. 입체감 있는 다크 오로라 배경 */
    .stApp {
        background: 
            radial-gradient(circle at 15% 15%, rgba(124, 58, 237, 0.28) 0%, transparent 45%),
            radial-gradient(circle at 85% 25%, rgba(56, 189, 248, 0.18) 0%, transparent 45%),
            radial-gradient(circle at 50% 90%, rgba(219, 39, 119, 0.18) 0%, transparent 50%),
            linear-gradient(160deg, #0d0a1a 0%, #151029 50%, #0b0914 100%) !important;
        color: #f8fafc !important;
    }

    /* 상단 헤더 및 하단 채팅바 흰색 영역 완벽 제거 */
    [data-testid="stHeader"],
    [data-testid="stBottom"],
    [data-testid="stBottom"] > div,
    [data-testid="stBottomBlockContainer"],
    .stChatFloatingInputContainer {
        background: transparent !important;
        background-color: transparent !important;
        border-top: none !important;
        box-shadow: none !important;
    }
    .stAppDeployButton, [data-testid="stMainMenu"] {
        display: none !important;
    }

    /* 상단 여백 최소화 */
    .block-container {
        padding-top: 2rem !important;
        padding-bottom: 5rem !important;
        max-width: 1200px !important;
    }

    /* 2. 좌측 사이드바 슬림화 & 다크 글래스 스타일 */
    [data-testid="stSidebar"] {
        width: 240px !important;
        background: rgba(16, 12, 30, 0.94) !important;
        backdrop-filter: blur(16px) !important;
        border-right: 1px solid rgba(139, 92, 246, 0.25) !important;
    }
    [data-testid="stSidebar"] label, 
    [data-testid="stSidebar"] h1, 
    [data-testid="stSidebar"] h2, 
    [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] p {
        color: #f1f5f9 !important;
    }

    /* 3. 알림 박스 가독성 보정 */
    [data-testid="stAlert"] {
        background-color: rgba(45, 35, 78, 0.92) !important;
        border: 1px solid rgba(139, 92, 246, 0.5) !important;
        border-radius: 12px !important;
    }
    [data-testid="stAlert"] * {
        color: #f8fafc !important;
    }

    /* 4. 입력창(Input) 및 Placeholder 가독성 보정 */
    input[type="text"], textarea {
        background-color: rgba(30, 24, 54, 0.9) !important;
        color: #ffffff !important;
        border: 1px solid rgba(139, 92, 246, 0.4) !important;
        border-radius: 12px !important;
    }
    input::placeholder, textarea::placeholder {
        color: #94a3b8 !important;
        opacity: 1 !important;
    }

    /* 5. 챗봇 말풍선 및 하단 채팅 입력창 다크 글래스 스타일 */
    [data-testid="stChatMessage"] {
        background: rgba(38, 30, 66, 0.88) !important;
        border: 1px solid rgba(139, 92, 246, 0.3) !important;
        border-radius: 14px !important;
        padding: 10px 14px !important;
        margin-bottom: 8px !important;
    }
    [data-testid="stChatMessage"] p,
    [data-testid="stChatMessage"] span,
    [data-testid="stChatMessage"] div,
    [data-testid="stChatMessage"] li {
        color: #f8fafc !important;
        font-size: 0.9rem !important;
        line-height: 1.45 !important;
        word-break: keep-all !important;
    }
    [data-testid="stChatInput"] {
        background-color: rgba(24, 19, 44, 0.92) !important;
        backdrop-filter: blur(14px) !important;
        border: 1px solid rgba(139, 92, 246, 0.45) !important;
        border-radius: 16px !important;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45) !important;
    }
    [data-testid="stChatInput"] > div {
        background-color: transparent !important;
    }
    [data-testid="stChatInput"] textarea {
        color: #ffffff !important;
        background: transparent !important;
        border: none !important;
    }
    [data-testid="stChatInput"] button {
        color: #a78bfa !important;
    }

    /* 6. 컴팩트 네온 퍼플 버튼 */
    .stButton > button, [data-testid="stFormSubmitButton"] > button {
        background: linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%) !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 10px !important;
        font-size: 0.82rem !important;
        font-weight: 600 !important;
        padding: 0.35rem 0.5rem !important;
        min-height: 32px !important;
        white-space: nowrap !important;
        transition: all 0.2s ease !important;
    }
    .stButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
        background: linear-gradient(135deg, #8b5cf6 0%, #6366f1 100%) !important;
        transform: translateY(-1px);
        box-shadow: 0 4px 14px rgba(124, 58, 237, 0.45) !important;
    }

    /* 7. 반투명 유리 카드 (어색한 흰색 테두리 제거) */
    [data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(28, 22, 48, 0.68) !important;
        backdrop-filter: blur(12px) !important;
        border: 1px solid rgba(139, 92, 246, 0.18) !important;
        border-radius: 16px !important;
        padding: 10px !important;
        transition: all 0.2s ease;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:hover {
        border-color: rgba(167, 139, 250, 0.6) !important;
        background: rgba(36, 28, 62, 0.82) !important;
        transform: translateY(-2px);
    }

    /* 컴팩트 정사각형 앱 타일 */
    .hub-thumb {
        width: 100%;
        aspect-ratio: 1 / 1;
        max-height: 115px;
        border-radius: 13px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        padding: 9px;
        margin-bottom: 8px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.4);
        position: relative;
        overflow: hidden;
    }
    .hub-badge {
        align-self: flex-end;
        background: rgba(0, 0, 0, 0.4);
        color: #fff;
        font-size: 10px;
        padding: 1px 6px;
        border-radius: 6px;
        font-weight: 700;
    }
    .hub-thumb-title {
        font-size: 0.88rem;
        font-weight: 800;
        color: #ffffff;
        text-shadow: 0 2px 6px rgba(0,0,0,0.7);
        line-height: 1.2;
        word-break: keep-all;
    }
    .game-name-line {
        font-size: 0.86rem;
        font-weight: 700;
        color: #ffffff;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        margin-bottom: 1px;
    }
    .game-meta-line {
        font-size: 0.72rem;
        color: #cbd5e1;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        margin-bottom: 6px;
    }
    .section-header {
        font-size: 1.2rem;
        font-weight: 700;
        color: #ffffff;
        margin: 4px 0 12px 0;
        display: flex;
        align-items: center;
        gap: 6px;
    }
</style>
""", unsafe_allow_html=True)

CARD_GRADIENTS = [
    "linear-gradient(135deg, #5b21b6 0%, #db2777 100%)",
    "linear-gradient(135deg, #1d4ed8 0%, #06b6d4 100%)",
    "linear-gradient(135deg, #991b1b 0%, #f59e0b 100%)",
    "linear-gradient(135deg, #065f46 0%, #10b981 100%)",
    "linear-gradient(135deg, #3730a3 0%, #8b5cf6 100%)",
    "linear-gradient(135deg, #9d174d 0%, #f43f5e 100%)",
]

def get_card_gradient(title: str) -> str:
    idx = int(hashlib.md5(title.encode("utf-8")).hexdigest(), 16) % len(CARD_GRADIENTS)
    return CARD_GRADIENTS[idx]

def deduplicate_games(games: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for g in games:
        key = g["title"].split("(")[0].strip().lower()
        if key not in seen:
            seen.add(key)
            unique.append(g)
    return unique

def load_games():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return deduplicate_games(json.load(f))
    return []

def save_games(games):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(deduplicate_games(games), f, ensure_ascii=False, indent=2)

def format_last_played(iso_str: str) -> str:
    if not iso_str:
        return "미실행"
    try:
        dt = datetime.fromisoformat(iso_str)
        diff = datetime.now() - dt
        mins = int(diff.total_seconds() // 60)
        if mins < 1:
            return "방금 전"
        if mins < 60:
            return f"{mins}분 전"
        hours = mins // 60
        if hours < 24:
            return f"{hours}시간 전"
        return f"{diff.days}일 전"
    except Exception:
        return "최근 플레이"

if "games" not in st.session_state:
    st.session_state.games = load_games()
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "안녕하세요! 게이밍 허브 AI 비서입니다. 보유 게임 추천이나 실행이 필요하면 말씀해 주세요."}
    ]

# --- 상단 헤더 & 퀵 컨트롤 버튼 ---
head_col1, head_col2 = st.columns([2.2, 1.8])
with head_col1:
    st.markdown("<h1 style='margin:0; font-size:1.85rem; font-weight:800;'>🎮 Gaming Hub</h1>", unsafe_allow_html=True)
    st.markdown("<p style='color:#cbd5e1; margin:2px 0 12px 0; font-size:0.86rem;'>새로 설치한 게임을 자동 수집·분류하는 PC 스마트 게이밍 허브</p>", unsafe_allow_html=True)

with head_col2:
    btn_c1, btn_c2 = st.columns(2)
    with btn_c1:
        if st.button("🔄 새 게임 자동 스캔", use_container_width=True):
            with st.spinner("게임 스캔 및 AI 분류 중..."):
                scanned = scan_desktop_shortcuts()
                classified = deduplicate_games(run_classification_workflow(scanned))
                old_map = {g["raw_name"]: g for g in st.session_state.games}
                icon_map = {s["raw_name"]: s.get("icon_b64", "") for s in scanned}
                for g in classified:
                    g["icon_b64"] = icon_map.get(g["raw_name"], "")
                    g["last_played"] = old_map.get(g["raw_name"], {}).get("last_played", "")
                st.session_state.games = classified
                save_games(classified)
            st.toast(f"✅ {len(classified)}개 게임 동기화 완료!", icon="🎮")
            st.rerun()
    with btn_c2:
        if st.button("🧹 바탕화면 아이콘 정리", use_container_width=True):
            moved = clean_desktop_icons(st.session_state.games)
            save_games(st.session_state.games)
            if moved > 0:
                st.toast(f"🧹 바탕화면 아이콘 {moved}개 정리 완료!", icon="✨")
            else:
                st.toast("바탕화면이 이미 깨끗합니다.", icon="👌")

# --- 좌측 사이드바 (게임 직접 추가용) ---
with st.sidebar:
    st.markdown("### ➕ 게임 직접 추가")
    with st.form("manual_add_form", clear_on_submit=True):
        m_title = st.text_input("게임 이름", placeholder="예: Hollow Knight")
        m_genre = st.text_input("장르", placeholder="예: 메트로배니아")
        m_path = st.text_input("실행 경로", placeholder=".exe 또는 .lnk 경로")
        if st.form_submit_button("허브에 추가", use_container_width=True):
            if m_title and m_path:
                st.session_state.games.append({
                    "raw_name": m_title,
                    "title": m_title,
                    "genre": m_genre or "PC 게임",
                    "play_style": "#직접등록 #PC게임",
                    "summary": f"{m_title} - 사용자 직접 등록 게임",
                    "shortcut_path": m_path.strip('"'),
                    "target_path": m_path.strip('"'),
                    "icon_b64": "",
                    "last_played": ""
                })
                st.session_state.games = deduplicate_games(st.session_state.games)
                save_games(st.session_state.games)
                st.rerun()

# --- 섹션 1: 내 게임 ---
st.markdown(f'<div class="section-header">내 게임 ({len(st.session_state.games)}) <span style="color:#a78bfa;">›</span></div>', unsafe_allow_html=True)

if not st.session_state.games:
    st.info("우측 상단의 [🔄 새 게임 자동 스캔] 버튼을 눌러 설치된 게임을 불러오세요!")
else:
    cols = st.columns(4, gap="small")
    for idx, game in enumerate(st.session_state.games):
        with cols[idx % 4]:
            with st.container(border=True):
                short_title = game["title"].split("(")[0].strip()
                grad = get_card_gradient(short_title)
                
                if game.get("icon_b64"):
                    thumb_html = f'''
                    <div class="hub-thumb" style="background: {grad}; align-items:center; justify-content:center;">
                        <div class="hub-badge" style="position:absolute; top:6px; right:6px;">🎮</div>
                        <img src="data:image/png;base64,{game["icon_b64"]}" width="48" style="border-radius:12px;">
                    </div>
                    '''
                else:
                    thumb_html = f'''
                    <div class="hub-thumb" style="background: {grad};">
                        <div class="hub-badge">🎮</div>
                        <div class="hub-thumb-title">{short_title}</div>
                    </div>
                    '''
                st.markdown(thumb_html, unsafe_allow_html=True)
                st.markdown(f'<div class="game-name-line" title="{game["title"]}">{short_title}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="game-meta-line">{game["genre"]} · {format_last_played(game.get("last_played", ""))}</div>', unsafe_allow_html=True)
                
                if st.button("▶ 실행", key=f"run_{idx}_{game['raw_name']}", use_container_width=True):
                    ok, msg = launch_game(game["shortcut_path"])
                    if ok:
                        game["last_played"] = datetime.now().isoformat()
                        save_games(st.session_state.games)
                        st.toast(f"🚀 {short_title} 실행 중!", icon="🎮")
                        st.rerun()
                    else:
                        st.error(msg)

st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

# --- 섹션 2: 당신을 위한 추천 ---
st.markdown('<div class="section-header">당신을 위한 추천 (AI 비서) <span style="color:#a78bfa;">›</span></div>', unsafe_allow_html=True)
chat_box = st.container(height=230, border=True)
with chat_box:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

if prompt := st.chat_input("예: 오늘 할 만한 RPG 추천하고 바로 실행해줘"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with chat_box:
        with st.chat_message("user"):
            st.write(prompt)
        with st.chat_message("assistant"):
            with st.spinner("AI 비서가 라이브러리 분석 중..."):
                reply, launched = ask_gaming_agent(prompt, st.session_state.games, launch_game)
                st.write(reply)
                if launched:
                    for g in st.session_state.games:
                        if g["title"] == launched:
                            g["last_played"] = datetime.now().isoformat()
                    save_games(st.session_state.games)
                    st.toast(f"🚀 '{launched}' 실행!", icon="🤖")
    st.session_state.messages.append({"role": "assistant", "content": reply})