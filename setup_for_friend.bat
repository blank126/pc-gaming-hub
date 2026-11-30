@echo off
chcp 65001 > nul
title Gaming Hub 자동 설치 마법사
echo ====================================================
echo   🎮 AI Smart PC Gaming Hub 자동 설치를 시작합니다
echo ====================================================
echo.

:: 1. Python 설치 여부 확인
python --version > nul 2>&1
if errorlevel 1 (
    echo [오류] Python이 설치되어 있지 않습니다.
    echo Microsoft Store 또는 python.org에서 Python을 먼저 설치해 주세요.
    pause
    exit /b
)

:: 2. 가상환경(venv) 생성 및 패키지 설치
echo [1/4] 전용 실행 환경(venv) 구성 중...
if not exist "venv" (
    python -m venv venv
)

echo [2/4] 필수 라이브러리 설치 중 (약 30초~1분 소요)...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip > nul
pip install -r requirements.txt

:: 3. Gemini API 키 설정 (.env 생성)
echo.
echo [3/4] Gemini API 키 설정
if not exist ".env" (
    set /p USER_KEY="Google AI Studio에서 발급받은 GEMINI_API_KEY를 붙여넣고 Enter를 누르세요: "
    echo GEMINI_API_KEY=%USER_KEY%> .env
    echo .env 파일이 생성되었습니다.
) else (
    echo 기존 .env 파일이 확인되었습니다.
)

:: 4. 보라색 아이콘 및 바탕화면 바로가기 자동 생성
echo.
echo [4/4] 바탕화면 Gaming Hub 앱 아이콘 생성 중...
python -c "import os, win32com.client; from PIL import Image, ImageDraw; img = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); draw = ImageDraw.Draw(img); draw.rounded_rectangle([12, 12, 244, 244], radius=56, fill='#6d28d9'); draw.ellipse([62, 68, 106, 112], outline='#ffffff', width=10); draw.ellipse([62, 144, 106, 188], outline='#ffffff', width=10); draw.ellipse([150, 144, 194, 188], outline='#ffffff', width=10); draw.line([154, 72, 190, 108], fill='#a3e635', width=12); draw.line([190, 72, 154, 108], fill='#a3e635', width=12); icon_path = os.path.abspath('hub_icon.ico'); img.save(icon_path, format='ICO', sizes=[(256, 256), (64, 64), (32, 32)]); desktop = os.path.join(os.environ['USERPROFILE'], 'OneDrive', 'Desktop'); desktop = desktop if os.path.exists(desktop) else os.path.join(os.environ['USERPROFILE'], 'Desktop'); shell = win32com.client.Dispatch('WScript.Shell'); sc = shell.CreateShortCut(os.path.join(desktop, 'Gaming Hub.lnk')); sc.TargetPath = os.path.abspath(r'venv\Scripts\pythonw.exe'); sc.Arguments = '\"' + os.path.abspath('launch_hub.pyw') + '\"'; sc.WorkingDirectory = os.path.abspath('.'); sc.IconLocation = icon_path; sc.Save()"

echo.
echo ====================================================
echo   ✅ 설치 완료! 바탕화면의 [Gaming Hub]를 실행하세요!
echo ====================================================
pause
