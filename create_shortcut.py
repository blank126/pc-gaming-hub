import os
import win32com.client
from PIL import Image, ImageDraw

img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)
draw.rounded_rectangle([12, 12, 244, 244], radius=56, fill="#6d28d9")
draw.ellipse([62, 68, 106, 112], outline="#ffffff", width=10)
draw.ellipse([62, 144, 106, 188], outline="#ffffff", width=10)
draw.ellipse([150, 144, 194, 188], outline="#ffffff", width=10)
draw.line([154, 72, 190, 108], fill="#a3e635", width=12)
draw.line([190, 72, 154, 108], fill="#a3e635", width=12)
icon_path = os.path.abspath("hub_icon.ico")
img.save(icon_path, format="ICO", sizes=[(256, 256), (64, 64), (32, 32)])

desktop = os.path.join(os.environ["USERPROFILE"], "OneDrive", "Desktop")
if not os.path.exists(desktop):
    desktop = os.path.join(os.environ["USERPROFILE"], "Desktop")

shell = win32com.client.Dispatch("WScript.Shell")
sc = shell.CreateShortCut(os.path.join(desktop, "Gaming Hub.lnk"))
sc.TargetPath = os.path.abspath(r"venv\Scripts\pythonw.exe")
sc.Arguments = f'"{os.path.abspath("launch_hub.pyw")}"'
sc.WorkingDirectory = os.path.abspath(".")
sc.IconLocation = icon_path
sc.Save()
print("Desktop shortcut created successfully!")
