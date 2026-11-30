import os
import glob
import shutil
import base64
from io import BytesIO
import pythoncom
import win32com.client
import win32ui
import win32gui
import win32con
import win32api
from PIL import Image

EXCLUDE_KEYWORDS = [
    "chrome", "edge", "discord", "kakaotalk", "카카오톡", "한글", "excel",
    "word", "powerpoint", "vscode", "visual studio", "zoom", "obs", "bandizip",
    "알집", "제어판", "휴지통", "steam", "epic games launcher", "riot client",
    "라이엇 클라이언트", "nvidia", "onedrive", "google play games", "과제", "보고서",
    "uninstall", "제거", "설정", "설치", "도움말", "readme", "manual", "updater",
    "업데이트", "복구", "repair", "지원", "support", "website", "홈페이지", "공식",
    "microsoft", "windows", "python", "git", "intel", "amd", "realtek", "adobe",
    "계산기", "메모장", "그림판", "카메라", "시계", "날씨", "뉴스", "팁", "도움",
    "xbox", "copilot", "store", "terminal", "powershell", "cmd", "명령 프롬프트",
    "작업 관리자", "레지스트리", "이벤트 뷰어", "디스크", "보안", "방화벽"
]

def extract_icon_base64(exe_or_ico_path: str) -> str:
    """실행 파일(.exe)이나 아이콘(.ico)에서 48x48 PNG 이미지를 추출해 Base64 문자열로 반환합니다."""
    if not exe_or_ico_path or not os.path.exists(exe_or_ico_path):
        return ""
    try:
        large, small = win32gui.ExtractIconEx(exe_or_ico_path, 0)
        hicon = large[0] if large else (small[0] if small else None)
        if not hicon:
            return ""

        hdc = win32ui.CreateDCFromHandle(win32gui.GetDC(0))
        hbmp = win32ui.CreateBitmap()
        hbmp.CreateCompatibleBitmap(hdc, 48, 48)
        hdc_mem = hdc.CreateCompatibleDC()
        hdc_mem.SelectObject(hbmp)
        win32gui.DrawIconEx(hdc_mem.GetSafeHdc(), 0, 0, hicon, 48, 48, 0, None, win32con.DI_NORMAL)

        bmpinfo = hbmp.GetInfo()
        bmpstr = hbmp.GetBitmapBits(True)
        img = Image.frombuffer("RGBA", (bmpinfo["bmWidth"], bmpinfo["bmHeight"]), bmpstr, "raw", "BGRA", 0, 1)

        for h in large:
            win32gui.DestroyIcon(h)
        for h in small:
            win32gui.DestroyIcon(h)

        buffered = BytesIO()
        img.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")
    except Exception:
        return ""

def get_desktop_dirs():
    user_profile = os.environ.get("USERPROFILE", "")
    public_profile = os.environ.get("PUBLIC", "")
    onedrive = os.environ.get("OneDrive", "")
    dirs = [
        os.path.join(user_profile, "Desktop"),
        os.path.join(onedrive, "Desktop") if onedrive else "",
        os.path.join(user_profile, "OneDrive", "Desktop"),
        os.path.join(public_profile, "Desktop"),
        r"C:\Users\Public\Desktop",
    ]
    return [d for d in dict.fromkeys(dirs) if d and os.path.exists(d)]

def get_scan_directories():
    appdata = os.environ.get("APPDATA", "")
    programdata = os.environ.get("ProgramData", "")
    roots = get_desktop_dirs() + [
        os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs"),
        os.path.join(programdata, r"Microsoft\Windows\Start Menu\Programs"),
    ]
    return [r for r in dict.fromkeys(roots) if r and os.path.exists(r)]

def scan_desktop_shortcuts():
    """바탕화면, 시작 메뉴, Windows AppsFolder를 스캔하고 아이콘 이미지까지 추출합니다."""
    pythoncom.CoInitialize()
    try:
        wsh_shell = win32com.client.Dispatch("WScript.Shell")
        shell_app = win32com.client.Dispatch("Shell.Application")
        
        found_items = []
        seen_names = set()

        def register_item(raw_name, shortcut_path, target_path=None, icon_b64=""):
            for ext in [".lnk", ".url", ".exe"]:
                if raw_name.lower().endswith(ext):
                    raw_name = raw_name[:-len(ext)]
            raw_name = raw_name.strip()
            lower_name = raw_name.lower()

            if not raw_name or raw_name in seen_names:
                return
            if any(kw in lower_name for kw in EXCLUDE_KEYWORDS):
                return

            seen_names.add(raw_name)
            found_items.append({
                "raw_name": raw_name,
                "shortcut_path": shortcut_path,
                "target_path": target_path or shortcut_path,
                "icon_b64": icon_b64
            })

        for root_dir in get_scan_directories():
            for pattern in (os.path.join(root_dir, "**", "*.lnk"), os.path.join(root_dir, "**", "*.url")):
                for file_path in glob.glob(pattern, recursive=True):
                    if "과제" in file_path or "보고서" in file_path or "_Hub_Vault" in file_path:
                        continue
                    target = file_path
                    icon_b64 = ""
                    if file_path.lower().endswith(".lnk"):
                        try:
                            sc = wsh_shell.CreateShortCut(file_path)
                            if sc.TargetPath:
                                target = sc.TargetPath
                            icon_loc = sc.IconLocation.split(",")[0] if sc.IconLocation else ""
                            icon_source = icon_loc if (icon_loc and os.path.exists(icon_loc)) else target
                            icon_b64 = extract_icon_base64(icon_source)
                        except Exception:
                            pass
                    register_item(os.path.basename(file_path), file_path, target, icon_b64)

        try:
            apps_folder = shell_app.NameSpace("shell:AppsFolder")
            if apps_folder:
                for item in apps_folder.Items():
                    app_id = item.Path
                    launch_uri = f"shell:AppsFolder\\{app_id}" if app_id else ""
                    if launch_uri:
                        register_item(item.Name, launch_uri, launch_uri, "")
        except Exception:
            pass

        return found_items
    finally:
        pythoncom.CoUninitialize()

def clean_desktop_icons(games: list[dict]) -> int:
    """허브에 등록된 게임의 바탕화면 바로가기를 전용 보관 폴더(_Hub_Vault)로 이동해 바탕화면을 정리합니다."""
    vault_dir = os.path.join(os.path.expanduser("~"), "GamingHub_Vault")
    os.makedirs(vault_dir, exist_ok=True)
    desktop_dirs = [os.path.normcase(d) for d in get_desktop_dirs()]
    moved_count = 0

    for g in games:
        sc_path = g.get("shortcut_path", "")
        if sc_path and os.path.exists(sc_path):
            parent = os.path.normcase(os.path.dirname(sc_path))
            if parent in desktop_dirs:
                dest = os.path.join(vault_dir, os.path.basename(sc_path))
                try:
                    shutil.move(sc_path, dest)
                    g["shortcut_path"] = dest
                    moved_count += 1
                except Exception:
                    pass
    return moved_count

def launch_game(shortcut_path):
    try:
        os.startfile(shortcut_path)
        return True, "성공적으로 실행했습니다."
    except Exception:
        pythoncom.CoInitialize()
        try:
            shell_app = win32com.client.Dispatch("Shell.Application")
            shell_app.ShellExecute(shortcut_path)
            return True, "성공적으로 실행했습니다."
        except Exception as e:
            return False, f"실행 오류: {str(e)}"
        finally:
            pythoncom.CoUninitialize()