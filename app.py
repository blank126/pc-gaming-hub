import os
import json
import subprocess
import streamlit as st
from src.scanner import scan_desktop_shortcuts, organize_desktop_shortcuts, restore_desktop_shortcuts
from src.ai_engine import run_classification_workflow, ask_gaming_agent

st.set_page_config(page_title="Gaming Hub", page_icon="🎮", layout="wide", initial_sidebar_state="collapsed")

CACHE_FILE = "games_cache.json"

GENRE_THEMES = {
    "MOBA": ("⚔️", "linear-gradient(135deg, #1e1b4b 0%, #4338ca 100%)"),
    "턴제": ("♟️", "linear-gradient(135deg, #134e4a 0%, #0f766e 100%)"),
    "오픈월드": ("🧭", "linear-gradient(135deg, #3b0764 0%, #7e22ce 100%)"),
    "슈팅": ("🎯", "linear-gradient(135deg, #4c0519 0%, #be123c 100%)"),
    "배틀로얄": ("🏆", "linear-gradient(135deg, #172554 0%, #1d4ed8 100%)"),
    "전략": ("🏰", "linear-gradient(135deg, #422006 0%, #b45309 100%)"),
    "로그라이크": ("🔥", "linear-gradient(135deg, #450a0a 0%, #b91c1c 100%)"),
    "RPG": ("🗡️", "linear-gradient(135deg, #2e1065 0%, #6d28d9 100%)"),
}
DEFAULT_THEME = ("🎮", "linear-gradient(135deg, #1e293b 0%, #334155 100%)")


def get_genre_visual(genre: str) -> tuple[str, str]:
    for key, visual in GENRE_THEMES.items():
        if key.lower() in genre.lower():
            return visual
    return DEFAULT_THEME


def load_cached_games() -> list[dict]:
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_cached_games(games: list[dict]):
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(games, f, ensure_ascii=False, indent=2)


def deduplicate_games(games: list[dict]) -> list[dict]:
    seen_titles = set()
    seen_targets = set()
    unique = []
    for g in games:
        title_key = g.get("title", "").strip().lower()
        target_key = os.path.normpath(g.get("target_path", "")).strip().lower() if g.get("target_path") else ""
        if not title_key or title_key in seen_titles:
            continue
        if target_key and target_key in seen_targets:
            continue
        seen_titles.add(title_key)
        if target_key:
            seen_targets.add(target_key)
        unique.append(g)
    return unique


def launch_game(shortcut_path: str) -> tuple[bool, str]:
    try:
        os.startfile(shortcut_path)
        return True, "실행 완료"
    except Exception:
        try:
            subprocess.Popen(["cmd", "/c", "start", "", shortcut_path], shell=True)
            return True, "실행 완료"
        except Exception as e2:
            return False, str(e2)


st.markdown("""
<style>
    @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
    html, body, [class*="css"] {
        font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, sans-serif;
    }
    [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer {
        display: none !important;
    }
    .stApp {
        background: radial-gradient(circle at 15% 15%, #1e1b4b 0%, #0f172a 45%, #090d16 100%) !important;
        color: #f8fafc !important;
    }
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 5.5rem !important;
        max-width: 1200px !important;
    }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(30, 41, 59, 0.65) !important;
        backdrop-filter: blur(12px) !important;
        border: 1px solid rgba(148, 163, 184, 0.16) !important;
        border-radius: 18px !important;
        padding: 12px !important;
        transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    }
    div[data-testid="stVerticalBlockBorderWrapper"]:hover {
        transform: translateY(-4px);
        border-color: rgba(139, 92, 246, 0.65) !important;
        box-shadow: 0 12px 24px -8px rgba(0, 0, 0, 0.55) !important;
    }
    .casual-banner {
        height: 108px;
        border-radius: 14px;
        display: flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 12px;
        position: relative;
        overflow: hidden;
        border: 1px solid rgba(255, 255, 255, 0.1);
    }
    .casual-banner::after {
        content: "";
        position: absolute;
        width: 120px;
        height: 120px;
        background: radial-gradient(circle, rgba(255,255,255,0.14) 0%, transparent 70%);
        border-radius: 50%;
    }
    .casual-symbol {
        font-size: 2.6rem;
        z-index: 1;
        filter: drop-shadow(0 6px 12px rgba(0, 0, 0, 0.35));
    }
    .ready-dot {
        position: absolute;
        top: 10px;
        right: 10px;
        font-size: 0.65rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        color: #e2e8f0;
        background: rgba(15, 23, 42, 0.45);
        padding: 2px 8px;
        border-radius: 999px;
        border: 1px solid rgba(255, 255, 255, 0.12);
    }
    .game-title-text {
        font-size: 1.02rem;
        font-weight: 700;
        color: #f8fafc;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        margin-bottom: 6px;
        letter-spacing: -0.01em;
    }
    .game-genre-pill {
        display: inline-block;
        font-size: 0.74rem;
        font-weight: 600;
        color: #c4b5fd;
        background: rgba(139, 92, 246, 0.18);
        border: 1px solid rgba(139, 92, 246, 0.32);
        padding: 2px 10px;
        border-radius: 999px;
        margin-bottom: 10px;
    }
    div.stButton button,
    div.stButton button[kind="secondary"],
    div.stButton button[kind="primary"] {
        width: 100%;
        border-radius: 11px !important;
        background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%) !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        border: 1px solid rgba(167, 139, 250, 0.35) !important;
        padding: 0.42rem 0.8rem !important;
        transition: opacity 0.2s ease !important;
    }
    div.stButton button p,
    div.stButton button span {
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }
    div.stButton button:hover {
        opacity: 0.9 !important;
    }
    div[data-baseweb="select"] > div {
        background-color: rgba(30, 41, 59, 0.85) !important;
        border-color: rgba(148, 163, 184, 0.25) !important;
        color: #f8fafc !important;
        border-radius: 10px !important;
    }
    [data-testid="stBottom"] {
        background: linear-gradient(to top, #090d16 70%, transparent 100%) !important;
    }
    [data-testid="stBottom"] > div {
        background: transparent !important;
    }
    [data-testid="stChatInput"],
    [data-testid="stChatInput"] > div,
    [data-testid="stChatInput"] div[data-baseweb="base-input"] {
        background-color: #1e293b !important;
        border-color: rgba(139, 92, 246, 0.45) !important;
        border-radius: 14px !important;
    }
    [data-testid="stChatInput"] textarea {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
    }
    [data-testid="stChatInput"] textarea::placeholder {
        color: #94a3b8 !important;
        -webkit-text-fill-color: #94a3b8 !important;
    }
</style>
""", unsafe_allow_html=True)

if "games" not in st.session_state:
    st.session_state.games = deduplicate_games(load_cached_games())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

head_col1, head_col2, head_col3 = st.columns([2.6, 1.1, 1.1])
with head_col1:
    st.markdown("""
    <div style="display:flex; align-items:center; gap:12px;">
        <span style="font-size:2rem;">🎮</span>
        <div>
            <div style="font-size:1.55rem; font-weight:800; color:#ffffff; line-height:1.2;">Gaming Hub</div>
            <div style="font-size:0.85rem; color:#94a3b8;">설치된 PC 게임을 자동으로 수집·정리하는 AI 스마트 런처</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

with head_col2:
    if st.button("🔄 새 게임 자동 스캔", use_container_width=True):
        st.session_state.do_scan = True

with head_col3:
    if st.button("🧹 바탕화면 정리", use_container_width=True):
        if st.session_state.games:
            moved, updated = organize_desktop_shortcuts(st.session_state.games)
            st.session_state.games = updated
            save_cached_games(updated)
            if moved > 0:
                st.toast(f"✨ 바탕화면 게임 바로가기 {moved}개를 '🎮 게임 모음' 폴더로 정리했습니다!")
            else:
                st.toast("ℹ️ 바탕화면에 정리할 새 게임 바로가기가 없습니다.")
        else:
            st.toast("⚠️ 먼저 '새 게임 자동 스캔'을 실행해 주세요.")

if st.session_state.get("do_scan", False):
    with st.status("게임 라이브러리 업데이트 중...", expanded=True) as status:
        try:
            st.write("1/3. 바탕화면 및 설치 경로 스캔 중...")
            scanned = scan_desktop_shortcuts()
            st.write(f"2/3. 항목 {len(scanned)}개 발견 — AI 게임 분류 중...")
            classified = deduplicate_games(run_classification_workflow(scanned))
            st.write(f"3/3. 실제 게임 {len(classified)}개 정리 완료!")
            st.session_state.games = classified
            save_cached_games(classified)
            st.session_state.do_scan = False
            status.update(label="스캔 완료!", state="complete", expanded=False)
            st.rerun()
        except Exception as e:
            st.session_state.do_scan = False
            status.update(label="스캔 중 오류 발생", state="error", expanded=True)
            st.error(f"상세 오류: {e}")

st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

games_list = st.session_state.games
if games_list:
    all_genres = sorted(list({g.get("genre", "기타") for g in games_list}))
    f_col1, f_col2, f_col3 = st.columns([2, 1.5, 2.5])
    with f_col1:
        selected_genre = st.selectbox("장르 필터", ["전체 보기"] + all_genres, label_visibility="collapsed")
    with f_col2:
        sort_order = st.selectbox("정렬 기준", ["가나다순", "장르순"], label_visibility="collapsed")
    with f_col3:
        st.markdown(
            f"<div style='text-align:right; color:#94a3b8; font-size:0.88rem; padding-top:8px;'>보유 게임 <b style='color:#c4b5fd;'>{len(games_list)}개</b></div>",
            unsafe_allow_html=True,
        )

    filtered_games = [
        g for g in games_list
        if selected_genre == "전체 보기" or g.get("genre", "기타") == selected_genre
    ]
    if sort_order == "가나다순":
        filtered_games.sort(key=lambda x: x.get("title", ""))
    else:
        filtered_games.sort(key=lambda x: (x.get("genre", ""), x.get("title", "")))

    cols_per_row = 4
    for row_start in range(0, len(filtered_games), cols_per_row):
        cols = st.columns(cols_per_row)
        for idx, game in enumerate(filtered_games[row_start:row_start + cols_per_row]):
            with cols[idx]:
                with st.container(border=True):
                    title_str = game.get("title", "Unknown")
                    genre_str = game.get("genre", "게임")
                    summary_str = game.get("summary", "")
                    symbol, grad = get_genre_visual(genre_str)

                    st.markdown(f"""
                    <div class="casual-banner" style="background:{grad};" title="{summary_str}">
                        <span class="ready-dot">INSTALLED</span>
                        <div class="casual-symbol">{symbol}</div>
                    </div>
                    <div class="game-title-text" title="{title_str}">{title_str}</div>
                    <div class="game-genre-pill">{genre_str}</div>
                    """, unsafe_allow_html=True)

                    if st.button("▶ 실행", key=f"launch_{row_start}_{idx}_{title_str}", use_container_width=True):
                        ok, msg = launch_game(game["shortcut_path"])
                        if ok:
                            st.toast(f"🚀 {title_str} 실행 중...")
                        else:
                            st.error(f"실행 오류: {msg}")
else:
    st.info("상단의 **🔄 새 게임 자동 스캔** 버튼을 눌러 PC에 설치된 게임을 불러오세요.")

st.markdown("<div style='height:18px;'></div>", unsafe_allow_html=True)
st.markdown("<div style='font-size:1.05rem; font-weight:700; color:#e2e8f0; margin-bottom:8px;'>✨ AI 게이밍 비서</div>", unsafe_allow_html=True)

for chat in st.session_state.chat_history[-4:]:
    with st.chat_message(chat["role"]):
        st.markdown(chat["content"])

user_prompt = st.chat_input("예: 오늘 할 만한 RPG 게임 추천하고 바로 실행해줘")
if user_prompt:
    st.session_state.chat_history.append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)

    with st.chat_message("assistant"):
        with st.spinner("게임 라이브러리 분석 중..."):
            reply, launched = ask_gaming_agent(user_prompt, st.session_state.games, launch_game)
            st.markdown(reply)
            if launched:
                st.toast(f"🎮 {launched} 게임을 실행했습니다!")
    st.session_state.chat_history.append({"role": "assistant", "content": reply})
