import os
import re
import base64
from io import BytesIO
import pythoncom
import win32com.client
import win32gui
import win32ui
import win32con
import win32api
from PIL import Image


def clean_shortcut_name(raw_name: str) -> str:
    cleaned = re.sub(r"\s*-\s*(복사본|Copy)(\s*\(\d+\))?$", "", raw_name, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*-\s*바로\s*가기$", "", cleaned)
    return cleaned.strip()


def parse_url_file(url_path: str) -> tuple[str, str, int]:
    target_url = ""
    icon_file = ""
    icon_index = 0
    for enc in ("utf-8", "cp949", "latin-1"):
        try:
            with open(url_path, "r", encoding=enc) as f:
                for line in f:
                    line = line.strip()
                    if line.lower().startswith("url="):
                        target_url = line.split("=", 1)[1].strip()
                    elif line.lower().startswith("iconfile="):
                        icon_file = line.split("=", 1)[1].strip().strip('"')
                    elif line.lower().startswith("iconindex="):
                        try:
                            icon_index = int(line.split("=", 1)[1].strip())
                        except ValueError:
                            icon_index = 0
            break
        except Exception:
            continue
    return target_url, icon_file, icon_index


def extract_icon_base64(icon_source_path: str, icon_index: int = 0) -> str:
    if not icon_source_path or not re.match(r"^[a-zA-Z]:\\", icon_source_path):
        return ""
    try:
        if not os.path.isfile(icon_source_path):
            return ""

        if icon_source_path.lower().endswith(".ico"):
            with Image.open(icon_source_path) as img:
                rgba = img.convert("RGBA").resize((96, 96), Image.Resampling.LANCZOS)
                buf = BytesIO()
                rgba.save(buf, format="PNG")
                return base64.b64encode(buf.getvalue()).decode("utf-8")

        large, small = win32gui.ExtractIconEx(icon_source_path, icon_index, 1)
        hicon = large[0] if large else (small[0] if small else None)
        if not hicon:
            return ""

        ico_x = win32api.GetSystemMetrics(win32con.SM_CXICON)
        ico_y = win32api.GetSystemMetrics(win32con.SM_CYICON)

        hdc = win32ui.CreateDCFromHandle(win32gui.GetDC(0))
        hbmp = win32ui.CreateBitmap()
        hbmp.CreateCompatibleBitmap(hdc, ico_x, ico_y)
        hdc_mem = hdc.CreateCompatibleDC()
        hdc_mem.SelectObject(hbmp)
        win32gui.DrawIconEx(hdc_mem.GetHandleOutput(), 0, 0, hicon, ico_x, ico_y, 0, None, win32con.DI_NORMAL)

        bmpinfo = hbmp.GetInfo()
        bmpstr = hbmp.GetBitmapBits(True)
        img = Image.frombuffer("RGBA", (bmpinfo["bmWidth"], bmpinfo["bmHeight"]), bmpstr, "raw", "BGRA", 0, 1)
        img = img.resize((96, 96), Image.Resampling.LANCZOS)

        for h in large:
            win32gui.DestroyIcon(h)
        for h in small:
            win32gui.DestroyIcon(h)

        buf = BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return ""


def scan_game_install_folders(seen_names: set) -> list[dict]:
    """Steam, Riot Games, Epic Games, 일반 Games 폴더의 실제 게임 실행 파일을 탐색합니다."""
    found = []
    candidate_bases = []
    for drive in ("C:", "D:", "E:", "F:"):
        if not os.path.isdir(drive + "\\"):
            continue
        candidate_bases.extend([
            os.path.join(drive + "\\", "Program Files (x86)", "Steam", "steamapps", "common"),
            os.path.join(drive + "\\", "Program Files", "Steam", "steamapps", "common"),
            os.path.join(drive + "\\", "SteamLibrary", "steamapps", "common"),
            os.path.join(drive + "\\", "Riot Games"),
            os.path.join(drive + "\\", "Program Files", "Epic Games"),
            os.path.join(drive + "\\", "Games"),
            os.path.join(drive + "\\", "Nexon"),
            os.path.join(drive + "\\", "Netmarble"),
        ])

    SKIP_DIRS = {"steamworks shared", "riot client", "directx", "redist", "_commonredist", "launcher"}
    SKIP_EXE_WORDS = ("unins", "crash", "report", "setup", "install", "update", "redist", "helper", "handler", "cef", "overlay", "anticheat", "easyanticheat", "battleye")

    for base in candidate_bases:
        if not os.path.isdir(base):
            continue
        try:
            for game_folder in os.listdir(base):
                if game_folder.lower() in SKIP_DIRS:
                    continue
                folder_path = os.path.join(base, game_folder)
                if not os.path.isdir(folder_path):
                    continue

                clean_name = clean_shortcut_name(game_folder)
                if clean_name.lower() in seen_names:
                    continue

                best_exe = ""
                best_size = 0
                # 게임 폴더 루트 및 1단계 하위 폴더에서 가장 큰 메인 실행 파일(.exe) 선택
                for root, dirs, files in os.walk(folder_path):
                    depth = root[len(folder_path):].count(os.sep)
                    if depth > 2:
                        dirs[:] = []
                        continue
                    for f in files:
                        lf = f.lower()
                        if not lf.endswith(".exe") or any(w in lf for w in SKIP_EXE_WORDS):
                            continue
                        full_exe = os.path.join(root, f)
                        try:
                            sz = os.path.getsize(full_exe)
                            if sz > best_size:
                                best_size = sz
                                best_exe = full_exe
                        except Exception:
                            pass

                if best_exe:
                    seen_names.add(clean_name.lower())
                    found.append({
                        "raw_name": clean_name,
                        "shortcut_path": best_exe,
                        "target_path": best_exe,
                        "icon_b64": extract_icon_base64(best_exe, 0),
                    })
        except Exception:
            continue
    return found


def scan_desktop_shortcuts() -> list[dict]:
    """바탕화면, 시작 메뉴, 주요 게임 설치 폴더를 통합 스캔합니다."""
    pythoncom.CoInitialize()
    try:
        user_home = os.path.expanduser("~")
        public_dir = os.environ.get("PUBLIC", r"C:\Users\Public")
        appdata = os.environ.get("APPDATA", "")
        programdata = os.environ.get("PROGRAMDATA", r"C:\ProgramData")

        scan_roots = list({
            os.path.join(user_home, "Desktop"),
            os.path.join(user_home, "OneDrive", "Desktop"),
            os.path.join(public_dir, "Desktop"),
            os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs"),
            os.path.join(programdata, r"Microsoft\Windows\Start Menu\Programs"),
        })

        IGNORE_KEYWORDS = ("uninstall", "제거", "삭제", "readme", "도움말", "help", "manual", "website", "홈페이지", "gaming hub", "google play games")

        shell = win32com.client.Dispatch("WScript.Shell")
        scanned_items = []
        seen_clean_names = set()

        for root_dir in scan_roots:
            if not os.path.isdir(root_dir):
                continue
            for current_root, _, files in os.walk(root_dir):
                for fname in files:
                    lower_f = fname.lower()
                    if not (lower_f.endswith(".lnk") or lower_f.endswith(".url")):
                        continue

                    base_name = os.path.splitext(fname)[0]
                    clean_name = clean_shortcut_name(base_name)
                    lower_clean = clean_name.lower()

                    if lower_clean in seen_clean_names or any(k in lower_clean for k in IGNORE_KEYWORDS):
                        continue
                    seen_clean_names.add(lower_clean)

                    full_path = os.path.join(current_root, fname)
                    target_path = ""
                    icon_b64 = ""

                    if lower_f.endswith(".lnk"):
                        try:
                            sc = shell.CreateShortCut(full_path)
                            target_path = sc.Targetpath or ""
                            icon_loc = sc.IconLocation or ""
                            icon_path, icon_idx = target_path, 0
                            if icon_loc and "," in icon_loc:
                                parts = icon_loc.rsplit(",", 1)
                                if parts[0].strip():
                                    icon_path = parts[0].strip()
                                try:
                                    icon_idx = int(parts[1].strip())
                                except ValueError:
                                    icon_idx = 0
                            icon_b64 = extract_icon_base64(icon_path, icon_idx)
                        except Exception:
                            pass
                    elif lower_f.endswith(".url"):
                        target_url, icon_file, icon_idx = parse_url_file(full_path)
                        target_path = target_url
                        icon_b64 = extract_icon_base64(icon_file, icon_idx)

                    scanned_items.append({
                        "raw_name": clean_name,
                        "shortcut_path": full_path,
                        "target_path": target_path,
                        "icon_b64": icon_b64,
                    })

        # 실제 게임 설치 폴더(Steam, Riot, Epic, Games 등) 추가 탐색
        scanned_items.extend(scan_game_install_folders(seen_clean_names))
        return scanned_items
    finally:
        pythoncom.CoUninitialize()


def organize_desktop_shortcuts(games: list[dict], folder_name: str = "🎮 게임 모음") -> tuple[int, list[dict]]:
    """바탕화면에 있는 게임 바로가기(.lnk, .url)를 지정 폴더로 이동하고 게임 경로를 갱신합니다."""
    import shutil
    user_home = os.path.expanduser("~")
    desktop_candidates = [
        os.path.join(user_home, "OneDrive", "Desktop"),
        os.path.join(user_home, "Desktop"),
    ]
    main_desktop = next((d for d in desktop_candidates if os.path.isdir(d)), desktop_candidates[1])
    target_dir = os.path.join(main_desktop, folder_name)

    moved_count = 0
    updated_games = []

    for g in games:
        g_copy = dict(g)
        sc_path = g_copy.get("shortcut_path", "")
        if sc_path and os.path.isfile(sc_path) and sc_path.lower().endswith((".lnk", ".url")):
            parent_dir = os.path.normpath(os.path.dirname(sc_path))
            if any(parent_dir.lower() == os.path.normpath(d).lower() for d in desktop_candidates):
                os.makedirs(target_dir, exist_ok=True)
                dest_path = os.path.join(target_dir, os.path.basename(sc_path))
                try:
                    shutil.move(sc_path, dest_path)
                    g_copy["shortcut_path"] = dest_path
                    moved_count += 1
                except Exception:
                    pass
        updated_games.append(g_copy)

    return moved_count, updated_games


def restore_desktop_shortcuts(games: list[dict], folder_name: str = "🎮 게임 모음") -> tuple[int, list[dict]]:
    """'🎮 게임 모음' 폴더로 옮겨진 바로가기를 다시 원래 바탕화면으로 복원합니다."""
    import shutil
    user_home = os.path.expanduser("~")
    desktop_candidates = [
        os.path.join(user_home, "OneDrive", "Desktop"),
        os.path.join(user_home, "Desktop"),
    ]
    main_desktop = next((d for d in desktop_candidates if os.path.isdir(d)), desktop_candidates[1])
    target_dir = os.path.join(main_desktop, folder_name)

    restored_count = 0
    updated_games = []

    for g in games:
        g_copy = dict(g)
        sc_path = g_copy.get("shortcut_path", "")
        if sc_path and os.path.isfile(sc_path) and os.path.normpath(os.path.dirname(sc_path)).lower() == os.path.normpath(target_dir).lower():
            dest_path = os.path.join(main_desktop, os.path.basename(sc_path))
            try:
                shutil.move(sc_path, dest_path)
                g_copy["shortcut_path"] = dest_path
                restored_count += 1
            except Exception:
                pass
        updated_games.append(g_copy)

    if os.path.isdir(target_dir) and not os.listdir(target_dir):
        try:
            os.rmdir(target_dir)
        except Exception:
            pass

    return restored_count, updated_games
