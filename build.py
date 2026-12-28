"""
Збірка:  python build.py
  1) іконка assets/app.ico
  2) програма build/app/RobRunFarmBot/  (onedir — швидкий старт, без розпаковки при кожному запуску)
  3) інсталятор release/RobRunFarmBot_Setup_<версія>.exe  (один файл, який можна скинути людям)
"""

import glob
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)
from engine import APP_NAME, APP_VERSION  # noqa: E402

WORK = os.path.join(tempfile.gettempdir(), "rrfb_build")
OUT = os.path.join(HERE, "build")
REL = os.path.join(HERE, "release")
# модулі, які ніколи не використовуються, але PyInstaller тягне за собою
EXCLUDES = ["unittest", "pydoc", "doctest", "pdb", "test", "tkinter.test", "lib2to3", "xmlrpc", "ftplib",
            "matplotlib", "scipy", "pandas", "IPython", "jupyter", "notebook", "pytest", "setuptools", "pip",
            "numpy.f2py", "numpy.distutils", "cv2.gapi", "PIL.ImageQt", "PIL._avif", "PIL.AvifImagePlugin", "PyQt5", "PySide2", "PyQt6"]
# вікно програми на Qt: tkinter йому не потрібен; інсталятору — навпаки, Qt не потрібен
APP_EXCLUDES = ["tkinter", "customtkinter", "_tkinter", "PIL", "darkdetect"]
SETUP_EXCLUDES = ["PySide6", "shiboken6", "numpy", "cv2", "mss", "pynput", "pydirectinput", "winrt"]
# зайві DLL opencv: відео/ffmpeg (≈ 28 МБ) боту не потрібні
DROP = ["opencv_videoio_ffmpeg*.dll", "opencv_videoio_msmf*.dll",
        # частини Qt, які вікну не потрібні (QML, 3D, PDF, мережа, програмний OpenGL, переклади Qt)
        "opengl32sw.dll", "Qt6Pdf*.dll", "Qt6Qml*.dll", "Qt6Quick*.dll", "Qt6Network.dll", "Qt6OpenGL*.dll",
        "Qt6VirtualKeyboard*.dll", "Qt6Svg*.dll", "translations/*.qm", "plugins/imageformats/qpdf.dll",
        "plugins/imageformats/qsvg.dll", "plugins/iconengines/*", "plugins/generic/*",
        "plugins/networkinformation/*", "plugins/tls/*", "plugins/platforminputcontexts/*"]


def version_file(path, desc, internal, original):
    v = tuple(int(x) for x in APP_VERSION.split(".")) + (0,)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0,
                    date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Vito'),
      StringStruct('LegalCopyright', '© 2026 Vito <3'),
      StringStruct('FileDescription', '{desc}'),
      StringStruct('FileVersion', '{APP_VERSION}'),
      StringStruct('InternalName', '{internal}'),
      StringStruct('OriginalFilename', '{original}'),
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('ProductVersion', '{APP_VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
""")


def make_icon():
    os.makedirs("assets", exist_ok=True)
    import farm_bot
    img = farm_bot.app_icon_image(256)
    img.save("assets/app.ico", sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64),
                                      (128, 128), (256, 256)])
    img.resize((112, 112)).save("assets/logo.png")
    print("icon ok")


def pyinstaller(args):
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
           "--workpath", os.path.join(WORK, "work"), "--specpath", WORK] + args
    print(">", " ".join(cmd[3:8]), "...")
    subprocess.run(cmd, check=True)


def build_app():
    vf = os.path.join(WORK, "app_version.txt")
    version_file(vf, APP_NAME, "RobRunFarmBot", "RobRunFarmBot.exe")
    a = [os.path.join(HERE, "farm_bot.py"), "--name", "RobRunFarmBot", "--onedir", "--windowed",
         "--distpath", os.path.join(OUT, "app"), "--icon", os.path.join(HERE, "assets", "app.ico"),
         "--version-file", vf, "--collect-all", "winrt",
         "--add-data", f"{os.path.join(HERE, 'templates')};templates",
         "--add-data", f"{os.path.join(HERE, 'assets')};assets",
         "--add-data", f"{os.path.join(HERE, 'presets')};presets"]
    for m in EXCLUDES + APP_EXCLUDES:
        a += ["--exclude-module", m]
    pyinstaller(a)
    root = os.path.join(OUT, "app", "RobRunFarmBot")
    saved = 0
    for pat in DROP:
        for p in glob.glob(os.path.join(root, "**", pat), recursive=True):
            saved += os.path.getsize(p)
            os.remove(p)
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(root) for f in fs)
    print(f"app: {size / 1e6:.0f} MB (видалено зайвого {saved / 1e6:.0f} MB)")
    return root


def build_setup(app_root):
    payload = os.path.join(WORK, "payload.zip")
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for r, _, fs in os.walk(app_root):
            for f in fs:
                p = os.path.join(r, f)
                z.write(p, os.path.relpath(p, app_root))
    print(f"payload: {os.path.getsize(payload) / 1e6:.0f} MB")
    vf = os.path.join(WORK, "setup_version.txt")
    name = f"RobRunFarmBot_Setup_{APP_VERSION}"
    version_file(vf, f"{APP_NAME} Setup", "RobRunFarmBot_Setup", name + ".exe")
    a = [os.path.join(HERE, "installer.py"), "--name", name, "--onefile", "--windowed",
         "--distpath", REL, "--icon", os.path.join(HERE, "assets", "app.ico"), "--version-file", vf,
         "--collect-data", "customtkinter", "--add-data", f"{payload};.",
         "--add-data", f"{os.path.join(HERE, 'assets', 'app.ico')};.",
         "--add-data", f"{os.path.join(HERE, 'assets', 'logo.png')};."]
    for m in EXCLUDES + SETUP_EXCLUDES:
        a += ["--exclude-module", m]
    pyinstaller(a)
    exe = os.path.join(REL, name + ".exe")
    print(f"setup: {exe}  {os.path.getsize(exe) / 1e6:.0f} MB")
    return exe


if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True)
    make_icon()
    root = build_app()
    if "--app-only" not in sys.argv:
        build_setup(root)
