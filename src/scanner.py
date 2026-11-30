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
    """파일명 끝의 '- 복사본', '- Copy', '바로 가기' 등 불필요한 접미사를 제거합니다."""
    cleaned = re.sub(r"\s*-\s*(복사본|Copy)(\s*\(\d+\))?$", "", raw_name, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*-\s*바로\s*가기$", "", cleaned)
    return cleaned.strip()


def parse_url_file(url_path: str) -> tuple[str, str, int]:
    """Steam/Epic .url 파일에서 실행 URL과 IconFile 경로, IconIndex를 파싱합니다."""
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
    """로컬 exe 또는 ico 파일에서 고해상도 아이콘을 빠르게 추출합니다."""
    if not icon_source_path:
        return ""
    # 로컬 드라이브(C:, D:, E:, F: 등)가 아닌 네트워크/URL 경로는 즉시 스킵
    if not re.match(r"^[a-zA-Z]:\\", icon_source_path):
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


def scan_desktop_shortcuts() -> list[dict]:
    """사용자 및 공용 바탕화면의 .lnk / .url 바로가기를 스캔하고 아이콘까지 추출합니다."""
    pythoncom.CoInitialize()
    try:
        desktop_dirs = list({
            os.path.join(os.path.expanduser("~"), "Desktop"),
            os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop"),
            os.path.join(os.environ.get("PUBLIC", r"C:\Users\Public"), "Desktop"),
        })

        shell = win32com.client.Dispatch("WScript.Shell")
        scanned_items = []
        seen_clean_names = set()

        for d_dir in desktop_dirs:
            if not os.path.isdir(d_dir):
                continue
            for fname in os.listdir(d_dir):
                lower_f = fname.lower()
                if not (lower_f.endswith(".lnk") or lower_f.endswith(".url")):
                    continue

                full_path = os.path.join(d_dir, fname)
                base_name = os.path.splitext(fname)[0]
                clean_name = clean_shortcut_name(base_name)

                if clean_name.lower() in seen_clean_names or "gaming hub" in clean_name.lower():
                    continue
                seen_clean_names.add(clean_name.lower())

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

        return scanned_items
    finally:
        pythoncom.CoUninitialize()
