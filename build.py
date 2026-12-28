"""
Збірка:  python build.py
  1) іконка assets/app.ico
  2) програма build/app/RobRunFarmBot/  (onedir — швидкий старт, без розпаковки при кожному запуску)
  3) інсталятор release/RobRunFarmBot_Setup_<версія>.exe  (Inno Setup; один файл, який можна скинути людям)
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


# --------------------------------------------------------------------------- збірка без PyInstaller
# Антивіруси (Defender «Trojan:Win32/…») часто помилково ловлять завантажувач PyInstaller. Тому програма
# ставиться як звичайний Python (pythonw.exe з цифровим підписом Python Software Foundation) + вихідні файли бота.
RT_PKGS = ["PySide6", "shiboken6", "cv2", "numpy", "numpy.libs", "mss", "pydirectinput", "pynput", "winrt",
           "six.py", "typing_extensions.py"]
RT_LIB_SKIP = {"site-packages", "test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "venv",
               "__pycache__", "pydoc_data", "unittest"}
RT_DLL_SKIP = ("_tkinter", "tcl", "tk86", "_test", "_ctypes_test", "xxlimited")
RT_DROP = DROP + ["qml/*", "include/*", "typesystems/*", "glue/*", "scripts/*", "*.exe", "Qt6Designer*.dll",
                  "Qt6Help*.dll", "Qt6Test*.dll", "Qt6Sql*.dll", "Qt6Concurrent*.dll", "Qt6DBus*.dll",
                  "Qt6Xml*.dll", "Qt6PrintSupport*.dll", "Qt6UiTools*.dll", "Qt6Charts*.dll", "*.pyi",
                  "QtNetwork.pyd", "QtQml.pyd", "QtQuick*.pyd", "QtPdf*.pyd", "QtSql.pyd", "QtTest.pyd",
                  "QtDesigner.pyd", "QtHelp.pyd", "QtXml.pyd", "QtDBus.pyd", "QtConcurrent.pyd", "QtUiTools.pyd",
                  "QtOpenGL*.pyd", "QtPrintSupport.pyd", "QtSvg*.pyd", "QtNetworkAuth.pyd", "QtStateMachine.pyd"]
APP_FILES = ["farm_bot.py", "engine.py", "smart.py", "smartvision.py", "bagscan.py", "rowfarm.py", "i18n.py",
             "presets.py", "ui_theme.py", "ui_widgets.py", "updater.py"]


def build_runtime():
    base = sys.base_prefix
    root = os.path.join(WORK, "rt")
    shutil.rmtree(root, ignore_errors=True)
    rt, app = os.path.join(root, "runtime"), os.path.join(root, "app")
    os.makedirs(rt)
    dll = f"python{sys.version_info[0]}{sys.version_info[1]}"
    for f in ["python.exe", "pythonw.exe", "python3.dll", dll + ".dll", "vcruntime140.dll", "vcruntime140_1.dll",
              "LICENSE.txt"]:
        if os.path.exists(os.path.join(base, f)):
            shutil.copy2(os.path.join(base, f), rt)
    os.makedirs(os.path.join(rt, "DLLs"))
    for f in os.listdir(os.path.join(base, "DLLs")):
        if not f.lower().startswith(RT_DLL_SKIP) and os.path.isfile(os.path.join(base, "DLLs", f)):
            shutil.copy2(os.path.join(base, "DLLs", f), os.path.join(rt, "DLLs"))
    shutil.copytree(os.path.join(base, "Lib"), os.path.join(rt, "Lib"),
                    ignore=lambda d, names: [n for n in names if n in RT_LIB_SKIP or n.endswith(".pyc")])
    site = os.path.join(base, "Lib", "site-packages")
    dst = os.path.join(rt, "Lib", "site-packages")
    os.makedirs(dst)
    for pkg in RT_PKGS:
        s = os.path.join(site, pkg)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(dst, pkg), ignore=shutil.ignore_patterns("__pycache__"))
        elif os.path.isfile(s):
            shutil.copy2(s, dst)
        else:
            sys.exit(f"нема пакета {pkg}")
    saved = 0
    for pkg in ("PySide6", "shiboken6", "cv2"):
        proot = os.path.join(dst, pkg)
        for pat in RT_DROP:
            for p in glob.glob(os.path.join(proot, pat), recursive=True):
                if os.path.isfile(p):
                    saved += os.path.getsize(p)
                    os.remove(p)
                elif os.path.isdir(p):
                    saved += sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs)
                    shutil.rmtree(p)
    for f in glob.glob(os.path.join(dst, "PySide6", "msvcp140*.dll")):   # для cv2/numpy теж
        shutil.copy2(f, rt)
    # ізольований Python: бачить лише свою бібліотеку і файли бота (не чіпає інші Python на комп'ютері)
    with open(os.path.join(rt, dll + "._pth"), "w", encoding="utf-8") as f:
        f.write("Lib\nLib\\site-packages\nDLLs\n..\\app\nimport site\n")
    os.makedirs(app)
    for f in APP_FILES:
        shutil.copy2(os.path.join(HERE, f), app)
    for d in ("templates", "assets", "presets"):
        shutil.copytree(os.path.join(HERE, d), os.path.join(app, d))
    py = os.path.join(rt, "python.exe")
    subprocess.run([py, "-m", "compileall", "-q", "-j", "0", os.path.join(rt, "Lib"), app], check=False,
                   stdout=subprocess.DEVNULL)
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(root) for f in fs)
    print(f"runtime app: {size / 1e6:.0f} MB (видалено зайвого {saved / 1e6:.0f} MB)")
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


ISCC = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe", r"C:\Program Files\Inno Setup 6\ISCC.exe"]
APP_ID = "{{5B0C2E7A-6F3D-4C1B-9E8A-2D7F4A9B1C63}"   # не міняти: за ним Windows впізнає програму при оновленні

ISS = r"""
#define AppVer "{ver}"
[Setup]
AppId={app_id}
AppName={name}
AppVersion={{#AppVer}}
AppVerName={name} {{#AppVer}}
AppPublisher=Vito
AppPublisherURL=https://github.com/{repo}
AppSupportURL=https://github.com/{repo}/issues
AppUpdatesURL=https://github.com/{repo}/releases
AppCopyright=(c) 2026 Vito <3
VersionInfoVersion={{#AppVer}}
VersionInfoCompany=Vito
VersionInfoDescription={name} Setup
VersionInfoProductName={name}
DefaultDirName={{localappdata}}\Programs\RobRunFarmBot
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir={out}
OutputBaseFilename=RobRunFarmBot_Setup_{{#AppVer}}
SetupIconFile={icon}
UninstallDisplayIcon={icon_inst}
UninstallDisplayName={name}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no
ShowLanguageDialog=auto

[Languages]
Name: "uk"; MessagesFile: "compiler:Languages\Ukrainian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{{cm:CreateDesktopIcon}}"; GroupDescription: "{{cm:AdditionalIcons}}"

[InstallDelete]
; файли старої версії, щоб не лишалось сміття
Type: filesandordirs; Name: "{{app}}\_internal"
Type: filesandordirs; Name: "{{app}}\app"
Type: filesandordirs; Name: "{{app}}\runtime"
Type: files; Name: "{{app}}\uninstall.exe"
Type: files; Name: "{{app}}\RobRunFarmBot.exe"

[Files]
Source: "{src}\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{{autoprograms}}\{name}"; {launch}
Name: "{{autodesktop}}\{name}"; {launch}; Tasks: desktopicon

[Run]
{run}; Description: "{{cm:LaunchProgram,{name}}}"; Flags: nowait postinstall skipifsilent
{run}; Flags: nowait; Check: IsUpdate

[Code]
function IsUpdate: Boolean;
begin
  Result := Pos('UPDATE', Uppercase(GetCmdTail)) > 0;
end;

function InitializeSetup: Boolean;
var i: Integer;
begin
  // оновлення з програми: дочекатись, поки вона закриється
  i := 0;
  while CheckForMutexes('RobRunFarmBot_single_instance') and (i < 80) do begin
    Sleep(500);
    i := i + 1;
  end;
  Result := True;
  if CheckForMutexes('RobRunFarmBot_single_instance') and not WizardSilent then
    Result := MsgBox('Закрий ROB RUN Farm Bot і натисни OK. / Close ROB RUN Farm Bot and press OK.',
                     mbInformation, MB_OKCANCEL) = IDOK;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  // старий інсталятор (до 3.3.1) реєстрував програму під іншим ключем — прибрати дубль у «Програмах»
  if CurStep = ssPostInstall then
    RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\RobRunFarmBot');
end;
"""


def build_inno(app_root):
    iscc = next((p for p in ISCC if os.path.exists(p)), None)
    if not iscc:
        sys.exit("Inno Setup 6 не знайдено (winget install JRSoftware.InnoSetup)")
    from engine import UPDATE_REPO
    # короткі шляхи: Inno Setup не любить шляхи довші за 260 символів
    stage, out = os.path.join(WORK, "stage"), os.path.join(WORK, "out")
    for d in (stage, out):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(app_root, stage)
    os.makedirs(out)
    shutil.copy(os.path.join(HERE, "assets", "app.ico"), os.path.join(WORK, "app.ico"))
    iss = os.path.join(WORK, "setup.iss")
    with open(iss, "w", encoding="utf-8-sig") as f:
        if os.path.isdir(os.path.join(stage, "runtime")):
            exe, params = "{app}\\runtime\\pythonw.exe", 'Parameters: """{app}\\app\\farm_bot.py"""; '
            icon_inst = "{app}\\app\\assets\\app.ico"
            launch = (f'Filename: "{exe}"; {params}WorkingDir: "{{app}}\\app"; IconFilename: "{icon_inst}"; '
                      'AppUserModelID: "RobRun.FarmBot"')
            run = f'Filename: "{exe}"; {params}WorkingDir: "{{app}}\\app"'
        else:
            icon_inst = "{app}\\RobRunFarmBot.exe"
            launch = run = 'Filename: "{app}\\RobRunFarmBot.exe"'
        f.write(ISS.format(ver=APP_VERSION, app_id=APP_ID, name=APP_NAME, repo=UPDATE_REPO, out=out,
                           icon=os.path.join(WORK, "app.ico"), src=stage, icon_inst=icon_inst,
                           launch=launch, run=run))
    print("> ISCC", iss)
    subprocess.run([iscc, "/Q", iss], check=True)
    exe = os.path.join(REL, f"RobRunFarmBot_Setup_{APP_VERSION}.exe")
    os.makedirs(REL, exist_ok=True)
    shutil.move(os.path.join(out, os.path.basename(exe)), exe)
    print(f"setup: {exe}  {os.path.getsize(exe) / 1e6:.0f} MB")
    return exe


if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True)
    make_icon()
    if "--pyinstaller" in sys.argv or "--old-setup" in sys.argv:
        root = build_app()
    else:
        root = build_runtime()
    if "--app-only" in sys.argv:
        pass
    elif "--old-setup" in sys.argv:   # старий інсталятор на PyInstaller (антивіруси часто плутають його з вірусом)
        build_setup(root)
    else:
        build_inno(root)
