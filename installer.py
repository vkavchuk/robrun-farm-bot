"""
Інсталятор ROB RUN Farm Bot (RobRunFarmBot_Setup.exe).

  Setup.exe                         — майстер встановлення
  Setup.exe --silent --dir <папка>  — тихе встановлення (без вікон)
  Setup.exe --update --wait-pid N --launch — оновлення з програми: дочекатись, поки вона закриється,
                                    поставити в ту саму папку і знову запустити
  uninstall.exe --uninstall         — видалення (так його запускає «Програми та компоненти»)

Встановлює для поточного користувача, без прав адміністратора:
  %LOCALAPPDATA%\\Programs\\RobRunFarmBot  + ярлики + запис у «Програми та компоненти».
Налаштування і статистика живуть окремо в %APPDATA%\\RobRunFarmBot і переживають оновлення.
"""

import ctypes
import locale
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

APP_NAME = "ROB RUN Farm Bot"
APP_VERSION = "3.6.5"
PUBLISHER = "Vito"
EXE = "RobRunFarmBot.exe"
REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\RobRunFarmBot"
MUTEX = "RobRunFarmBot_single_instance"
RES = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
PAYLOAD = os.path.join(RES, "payload.zip")
DEFAULT_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Programs", "RobRunFarmBot")
DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "RobRunFarmBot")
NO_WINDOW = 0x08000000

T = {
    "title": ("Встановлення {app}", "{app} Setup"),
    "welcome": ("Бот для ферми в ROB RUN", "Farm bot for ROB RUN"),
    "welcome2": ("Збирає кущі по маршруту, складає мішки в сейф і рахує заробіток.",
                 "Harvests the plants along your route, stores the bags in the safe and tracks earnings."),
    "folder": ("Папка встановлення", "Install folder"),
    "browse": ("Змінити…", "Browse…"),
    "desktop": ("Ярлик на робочому столі", "Desktop shortcut"),
    "startmenu": ("Ярлик у меню «Пуск»", "Start menu shortcut"),
    "space": ("Потрібно приблизно {mb} МБ. Права адміністратора не потрібні.",
              "Needs about {mb} MB. No administrator rights required."),
    "install": ("Встановити", "Install"),
    "update": ("Оновити", "Update"),
    "cancel": ("Скасувати", "Cancel"),
    "installing": ("Встановлення…", "Installing…"),
    "copying": ("Копіюю файли…", "Copying files…"),
    "shortcuts": ("Створюю ярлики…", "Creating shortcuts…"),
    "register": ("Реєструю програму…", "Registering…"),
    "done": ("Готово!", "All done!"),
    "done2": ("{app} встановлено. Його можна знайти в меню «Пуск».",
              "{app} is installed. You can find it in the Start menu."),
    "launch": ("Запустити зараз", "Launch now"),
    "upd_fail": ("Не вдалось оновити програму. Закрий її і запусти інсталятор ще раз.",
                 "Couldn't update the app. Close it and run the installer again."),
    "finish": ("Готово", "Finish"),
    "close": ("Закрити", "Close"),
    "running": ("Програма зараз відкрита. Закрий її і натисни «Повторити».",
                "The program is running. Close it and press \"Retry\"."),
    "retry": ("Повторити", "Retry"),
    "error": ("Помилка", "Error"),
    "fail": ("Не вдалося встановити:\n{e}", "Installation failed:\n{e}"),
    "existing": ("Знайдено встановлену версію {v} — її буде оновлено, налаштування збережуться.",
                 "Version {v} is already installed — it will be updated, your settings are kept."),
    "un_title": ("Видалення {app}", "Uninstall {app}"),
    "un_q": ("Видалити {app} з комп'ютера?", "Remove {app} from this computer?"),
    "un_data": ("Також видалити маршрут, налаштування і статистику", "Also delete route, settings and statistics"),
    "un_btn": ("Видалити", "Uninstall"),
    "un_done": ("{app} видалено.", "{app} has been removed."),
    "un_kept": ("Налаштування залишились у {d}", "Your settings were kept in {d}"),
}


def sys_lang():
    try:
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        if lid & 0x3FF in (0x22, 0x19):  # українська / російська
            return "uk"
    except Exception:
        pass
    try:
        if (locale.getlocale()[0] or "").lower().startswith(("uk", "ukrainian")):
            return "uk"
    except Exception:
        pass
    return "en"


LANG = sys_lang()


def tr(k, **kw):
    s = T[k][0 if LANG == "uk" else 1]
    return s.format(app=APP_NAME, **kw)


# ----------------------------------------------------------------------------- робота
def app_running():
    h = ctypes.windll.kernel32.OpenMutexW(0x00100000, False, MUTEX)  # SYNCHRONIZE
    if h:
        ctypes.windll.kernel32.CloseHandle(h)
        return True
    return False


def payload_size_mb():
    try:
        with zipfile.ZipFile(PAYLOAD) as z:
            return max(1, round(sum(i.file_size for i in z.infolist()) / 1e6))
    except Exception:
        return 0


def installed():
    """(папка, версія) встановленої програми або (None, None)."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            return winreg.QueryValueEx(k, "InstallLocation")[0], winreg.QueryValueEx(k, "DisplayVersion")[0]
    except OSError:
        return None, None


def ps(script, env):
    e = dict(os.environ)
    e.update(env)
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                   env=e, creationflags=NO_WINDOW, capture_output=True, timeout=60)


def shortcut_paths():
    start = os.path.join(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs", APP_NAME + ".lnk")
    try:
        buf = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf)  # CSIDL_DESKTOPDIRECTORY
        desk = os.path.join(buf.value, APP_NAME + ".lnk")
    except Exception:
        desk = os.path.join(os.path.expanduser("~"), "Desktop", APP_NAME + ".lnk")
    return desk, start


def make_shortcuts(target_dir, desktop, startmenu):
    desk, start = shortcut_paths()
    exe = os.path.join(target_dir, EXE)
    for want, path in ((desktop, desk), (startmenu, start)):
        if not want:
            continue
        ps("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:RR_LNK);"
           "$s.TargetPath=$env:RR_EXE;$s.WorkingDirectory=$env:RR_DIR;$s.IconLocation=$env:RR_EXE+',0';"
           "$s.Description='ROB RUN Farm Bot';$s.Save()",
           {"RR_LNK": path, "RR_EXE": exe, "RR_DIR": target_dir})


def register(target_dir, size_kb, key=REG_KEY):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
        un = os.path.join(target_dir, "uninstall.exe")
        for name, val in (("DisplayName", APP_NAME), ("DisplayVersion", APP_VERSION), ("Publisher", PUBLISHER),
                          ("DisplayIcon", os.path.join(target_dir, EXE) + ",0"), ("InstallLocation", target_dir),
                          ("UninstallString", f'"{un}" --uninstall'),
                          ("QuietUninstallString", f'"{un}" --uninstall --silent'),
                          ("InstallDate", time.strftime("%Y%m%d"))):
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
        for name, val in (("EstimatedSize", int(size_kb)), ("NoModify", 1), ("NoRepair", 1)):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, val)


def unregister(key=REG_KEY):
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    except OSError:
        pass


def do_install(target_dir, desktop=True, startmenu=True, reg=True, progress=lambda f, t: None):
    progress(0.02, tr("copying"))
    old = os.path.join(target_dir, "_internal")
    if os.path.isdir(old):  # прибрати файли старої версії, щоб не лишалось сміття
        shutil.rmtree(old, ignore_errors=True)
    os.makedirs(target_dir, exist_ok=True)
    with zipfile.ZipFile(PAYLOAD) as z:
        items = z.infolist()
        total = sum(i.file_size for i in items) or 1
        done = 0
        for i in items:
            z.extract(i, target_dir)
            done += i.file_size
            progress(0.02 + 0.83 * done / total, tr("copying"))
    shutil.copy2(sys.executable, os.path.join(target_dir, "uninstall.exe"))
    progress(0.88, tr("shortcuts"))
    make_shortcuts(target_dir, desktop, startmenu)
    if reg:
        progress(0.95, tr("register"))
        size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(target_dir) for f in fs)
        register(target_dir, size // 1024)
    progress(1.0, tr("done"))


def do_uninstall(target_dir, remove_data=False, reg=True):
    for p in shortcut_paths():
        try:
            os.remove(p)
        except OSError:
            pass
    shutil.rmtree(target_dir, ignore_errors=True)
    if remove_data:
        shutil.rmtree(DATA_DIR, ignore_errors=True)
    if reg:
        unregister()


def relaunch_from_temp():
    """uninstall.exe не може видалити сам себе — запускаємо копію з TEMP."""
    me = os.path.abspath(sys.executable)
    tmp = os.path.join(tempfile.gettempdir(), f"RobRunFarmBot_uninstall_{os.getpid()}.exe")
    shutil.copy2(me, tmp)
    args = [tmp, "--uninstall-run", os.path.dirname(me)] + [a for a in sys.argv[1:] if a.startswith("--") and
                                                             a not in ("--uninstall",)]
    subprocess.Popen(args, creationflags=0)


def cleanup_self_later():
    """Видалити тимчасову копію uninstall.exe після виходу."""
    me = os.path.abspath(sys.executable)
    if os.path.basename(me).startswith("RobRunFarmBot_uninstall_"):
        subprocess.Popen(f'cmd /c ping 127.0.0.1 -n 3 > nul & del /f /q "{me}"', creationflags=NO_WINDOW,
                         shell=False)


# ----------------------------------------------------------------------------- вікно
def run_gui(mode, target_dir=None):
    import tkinter as tk

    import customtkinter as ctk
    global LANG
    # світла тема, як у програмі
    C = {"bg": "#f3f4f6", "card": "#ffffff", "card2": "#f1f3f5", "hover": "#e8ebef", "line": "#e6e8ec",
         "line2": "#d3d8de", "text": "#15181d", "muted": "#545c68", "dim": "#8a929d", "green": "#0e9a6a",
         "green_h": "#0b8559", "green_mid": "#ffffff", "seg": "#eceef1", "red": "#d23a3a", "red_bg": "#fcebeb",
         "red_h": "#f8dada"}
    ctk.set_appearance_mode("light")
    root = ctk.CTk(fg_color=C["bg"])
    root.resizable(False, False)
    W, H = 640, 470
    root.geometry(f"{W}x{H}+{(root.winfo_screenwidth() - W) // 2}+{(root.winfo_screenheight() - H) // 3}")
    ico = next((q for q in (os.path.join(RES, "app.ico"), os.path.join(RES, "assets", "app.ico"))
                if os.path.exists(q)), "")

    def set_icon(w):
        try:
            w.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(w.winfo_id()) or w.winfo_id()
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(0)), 4)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(ctypes.c_int(0x00FFFFFF)), 4)
        except Exception:
            pass
        if os.path.exists(ico):
            try:
                w.iconbitmap(ico)
            except Exception:
                pass
    root.after(260, lambda: set_icon(root))
    import tkinter.font as tkf
    fams = set(tkf.families())

    def fam(*names):
        return next((n for n in names if n in fams), "Segoe UI")
    f_disp = fam("Segoe UI Variable Display Semib", "Segoe UI Semibold")
    f_text = fam("Segoe UI Variable Text", "Segoe UI")
    f_semi = fam("Segoe UI Variable Text Semibold", "Segoe UI Semibold")

    def F(s, k="text"):
        return ctk.CTkFont(family={"text": f_text, "semi": f_semi, "disp": f_disp}[k], size=s)

    def btn(m, text, cmd, kind="normal", w=120):
        st = {"primary": (C["green"], C["green_h"], "#ffffff", 0), "normal": (C["card2"], C["hover"], C["text"], 1),
              "danger": (C["red_bg"], C["red_h"], C["red"], 1), "ghost": ("transparent", C["card2"], C["muted"], 0)}
        fg, hov, tc, bw = st[kind]
        return ctk.CTkButton(m, text=text, command=cmd, width=w, height=40, corner_radius=10, fg_color=fg,
                             hover_color=hov, text_color=tc, border_width=bw, border_color=C["line2"],
                             font=F(13, "semi"))

    logo_img = None
    try:
        from PIL import Image
        logo_path = next((q for q in (os.path.join(RES, "logo.png"), os.path.join(RES, "assets", "logo.png"))
                          if os.path.exists(q)), None)
        if logo_path:
            im = Image.open(logo_path)
            logo_img = ctk.CTkImage(im, im, size=(56, 56))
    except Exception:
        pass

    state = {"step": "options"}
    v_dir = tk.StringVar(value=target_dir or DEFAULT_DIR)
    v_desk = tk.BooleanVar(value=True)
    v_start = tk.BooleanVar(value=True)
    v_launch = tk.BooleanVar(value=True)
    v_data = tk.BooleanVar(value=False)
    ex_dir, ex_ver = installed()
    if ex_dir and mode == "install":
        v_dir.set(ex_dir)

    body = ctk.CTkFrame(root, fg_color="transparent")
    body.pack(fill="both", expand=True)

    def header(parent, title, sub):
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=32, pady=(28, 0))
        if logo_img:
            ctk.CTkLabel(top, text="", image=logo_img).pack(side="left")
        t = ctk.CTkFrame(top, fg_color="transparent")
        t.pack(side="left", padx=16)
        ctk.CTkLabel(t, text=title, font=F(22, "disp"), text_color=C["text"], anchor="w").pack(fill="x")
        ctk.CTkLabel(t, text=sub, font=F(12), text_color=C["muted"], anchor="w").pack(fill="x")
        langs = ctk.CTkSegmentedButton(top, values=["UA", "EN"], command=switch_lang, height=30, font=F(12, "semi"),
                                       corner_radius=9, fg_color=C["card2"], selected_color=C["green_mid"],
                                       selected_hover_color=C["green_mid"], unselected_color=C["card2"],
                                       unselected_hover_color=C["hover"], text_color=C["text"])
        langs.set("UA" if LANG == "uk" else "EN")
        langs.pack(side="right", anchor="n")

    def switch_lang(v):
        global LANG
        LANG = "uk" if v == "UA" else "en"
        render()

    def footer(parent):
        f = ctk.CTkFrame(parent, fg_color=C["card"], corner_radius=0, height=76)
        f.pack(side="bottom", fill="x")
        f.pack_propagate(False)
        ctk.CTkFrame(f, fg_color=C["line"], height=1, corner_radius=0).pack(fill="x", side="top")
        inner = ctk.CTkFrame(f, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24)
        ctk.CTkLabel(inner, text=f"v{APP_VERSION}  ·  by Vito <3", font=F(11), text_color=C["dim"]).pack(side="left")
        return inner

    def check(parent, text, var):
        return ctk.CTkCheckBox(parent, text=text, variable=var, font=F(13), text_color=C["text"], corner_radius=6,
                               border_width=2, border_color=C["line2"], fg_color=C["green"],
                               hover_color=C["green_h"], checkmark_color="#ffffff", checkbox_width=20,
                               checkbox_height=20)

    widgets = {}

    def render():
        for w in body.winfo_children():
            w.destroy()
        step = state["step"]
        root.title(tr("un_title") if mode == "uninstall" else tr("title"))
        if mode == "uninstall":
            render_uninstall(step)
            return
        if step == "options":
            header(body, APP_NAME, tr("welcome") + f"  ·  v{APP_VERSION}")
            card = ctk.CTkFrame(body, fg_color=C["card"], corner_radius=14, border_width=1, border_color=C["line"])
            card.pack(fill="x", padx=32, pady=(22, 0))
            ctk.CTkLabel(card, text=tr("welcome2"), font=F(13), text_color=C["muted"], anchor="w", justify="left",
                         wraplength=540).pack(fill="x", padx=20, pady=(16, 12))
            ctk.CTkLabel(card, text=tr("folder"), font=F(13, "semi"), text_color=C["text"], anchor="w").pack(
                fill="x", padx=20)
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=(6, 12))
            ctk.CTkEntry(row, textvariable=v_dir, height=38, corner_radius=9, fg_color=C["card2"],
                         border_color=C["line2"], font=F(12), text_color=C["text"]).pack(side="left", fill="x",
                                                                                          expand=True)

            def browse():
                from tkinter import filedialog
                d = filedialog.askdirectory(initialdir=os.path.dirname(v_dir.get()) or None)
                if d:
                    d = os.path.normpath(d)
                    if os.path.basename(d).lower() != "robrunfarmbot":
                        d = os.path.join(d, "RobRunFarmBot")
                    v_dir.set(d)
            btn(row, tr("browse"), browse, w=110).pack(side="left", padx=(8, 0))
            check(card, tr("desktop"), v_desk).pack(anchor="w", padx=20, pady=4)
            check(card, tr("startmenu"), v_start).pack(anchor="w", padx=20, pady=(4, 16))
            note = tr("existing", v=ex_ver) if ex_dir else tr("space", mb=payload_size_mb())
            ctk.CTkLabel(body, text=note, font=F(11), text_color=C["dim"], anchor="w").pack(fill="x", padx=34,
                                                                                         pady=(10, 0))
            ft = footer(body)
            btn(ft, tr("update") if ex_dir else tr("install"), start_install, "primary", 140).pack(side="right")
            btn(ft, tr("cancel"), root.destroy, "ghost").pack(side="right", padx=8)
        elif step == "progress":
            header(body, tr("installing"), APP_NAME)
            box = ctk.CTkFrame(body, fg_color="transparent")
            box.pack(fill="x", padx=32, pady=(70, 0))
            widgets["lbl"] = ctk.CTkLabel(box, text=tr("copying"), font=F(13), text_color=C["muted"], anchor="w")
            widgets["lbl"].pack(fill="x")
            widgets["bar"] = ctk.CTkProgressBar(box, height=8, corner_radius=4, progress_color=C["green"],
                                                fg_color=C["card2"])
            widgets["bar"].set(0)
            widgets["bar"].pack(fill="x", pady=10)
            footer(body)
        elif step == "done":
            header(body, tr("done"), APP_NAME + f"  ·  v{APP_VERSION}")
            ctk.CTkLabel(body, text=tr("done2"), font=F(13), text_color=C["muted"], anchor="w", justify="left",
                         wraplength=560).pack(fill="x", padx=34, pady=(36, 16))
            check(body, tr("launch"), v_launch).pack(anchor="w", padx=34)
            ft = footer(body)
            btn(ft, tr("finish"), finish, "primary", 140).pack(side="right")
        elif step == "error":
            header(body, tr("error"), APP_NAME)
            ctk.CTkLabel(body, text=state.get("msg", ""), font=F(13), text_color=C["muted"], anchor="w",
                         justify="left", wraplength=560).pack(fill="x", padx=34, pady=(36, 16))
            ft = footer(body)
            btn(ft, tr("retry"), lambda: (state.update(step="options"), render()), "primary", 140).pack(side="right")
            btn(ft, tr("close"), root.destroy, "ghost").pack(side="right", padx=8)

    def render_uninstall(step):
        if step == "options":
            header(body, tr("un_title"), f"v{ex_ver or APP_VERSION}")
            ctk.CTkLabel(body, text=tr("un_q"), font=F(14), text_color=C["text"], anchor="w").pack(
                fill="x", padx=34, pady=(40, 14))
            check(body, tr("un_data"), v_data).pack(anchor="w", padx=34)
            ft = footer(body)
            btn(ft, tr("un_btn"), start_uninstall, "danger", 140).pack(side="right")
            btn(ft, tr("cancel"), root.destroy, "ghost").pack(side="right", padx=8)
        elif step == "done":
            header(body, tr("done"), APP_NAME)
            ctk.CTkLabel(body, text=tr("un_done"), font=F(14), text_color=C["text"], anchor="w").pack(
                fill="x", padx=34, pady=(40, 8))
            if not v_data.get():
                ctk.CTkLabel(body, text=tr("un_kept", d=DATA_DIR), font=F(12), text_color=C["dim"],
                             anchor="w").pack(fill="x", padx=34)
            ft = footer(body)
            btn(ft, tr("close"), root.destroy, "primary", 140).pack(side="right")
        elif step == "error":
            header(body, tr("error"), APP_NAME)
            ctk.CTkLabel(body, text=state.get("msg", ""), font=F(13), text_color=C["muted"], anchor="w",
                         justify="left", wraplength=560).pack(fill="x", padx=34, pady=(36, 16))
            ft = footer(body)
            btn(ft, tr("retry"), lambda: (state.update(step="options"), render()), "primary", 140).pack(side="right")
            btn(ft, tr("close"), root.destroy, "ghost").pack(side="right", padx=8)

    def start_install():
        if app_running():
            state.update(step="error", msg=tr("running"))
            render()
            return
        target = os.path.normpath(v_dir.get().strip() or DEFAULT_DIR)
        v_dir.set(target)
        state["step"] = "progress"
        render()

        def prog(f, text):
            root.after(0, lambda: (widgets["bar"].set(f), widgets["lbl"].configure(text=text)))

        def work():
            try:
                do_install(target, v_desk.get(), v_start.get(), progress=prog)
                root.after(300, lambda: (state.update(step="done"), render()))
            except Exception as e:
                msg = tr("fail", e=e)
                root.after(0, lambda: (state.update(step="error", msg=msg), render()))
        threading.Thread(target=work, daemon=True).start()

    def finish():
        if v_launch.get():
            subprocess.Popen([os.path.join(v_dir.get(), EXE)], cwd=v_dir.get())
        root.destroy()

    def start_uninstall():
        if app_running():
            state.update(step="error", msg=tr("running"))
            render()
            return
        try:
            do_uninstall(target_dir, v_data.get())
            state["step"] = "done"
        except Exception as e:
            state.update(step="error", msg=str(e))
        render()

    render()
    root.mainloop()


def wait_pid(pid, sec=40):
    """Дочекатись, поки процес програми закриється (інакше файли зайняті)."""
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x00100000, False, int(pid))  # SYNCHRONIZE
        if h:
            ctypes.windll.kernel32.WaitForSingleObject(h, int(sec * 1000))
            ctypes.windll.kernel32.CloseHandle(h)
    except Exception:
        pass


def do_update(args, arg):
    """Оновлення, запущене з самої програми: тихо, в ту саму папку, потім запустити нову версію."""
    if arg("--wait-pid"):
        wait_pid(arg("--wait-pid"))
    target = arg("--dir") or installed()[0] or DEFAULT_DIR
    target = os.path.normpath(target)
    err = None
    for attempt in range(5):   # файли можуть ще кілька секунд бути зайняті
        try:
            desk, start = shortcut_paths()
            fresh = not os.path.exists(os.path.join(target, EXE))
            # ярлики — як були (хто прибрав ярлик з робочого столу, тому він не повернеться)
            do_install(target, desktop="--no-desktop" not in args and (fresh or os.path.exists(desk)),
                       startmenu="--no-startmenu" not in args, reg="--no-register" not in args)
            err = None
            break
        except OSError as e:
            err = e
            time.sleep(2)
    if err is not None:
        ctypes.windll.user32.MessageBoxW(0, f"{tr('upd_fail')}\n\n{err}", APP_NAME, 0x10)
        return
    if "--launch" in args:
        subprocess.Popen([os.path.join(target, EXE)], cwd=target)


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    args = sys.argv[1:]
    silent = "--silent" in args

    def arg(name, default=None):
        return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default

    if "--uninstall" in args:  # запущено з папки програми
        if getattr(sys, "frozen", False):
            relaunch_from_temp()
            return
        args.append("--uninstall-run")
        args.append(os.path.dirname(os.path.abspath(__file__)))
    if "--uninstall-run" in args:
        target = arg("--uninstall-run")
        try:
            if silent:
                do_uninstall(target, remove_data="--remove-data" in args, reg="--no-register" not in args)
            else:
                run_gui("uninstall", target)
        finally:
            cleanup_self_later()
        return
    if "--update" in args:
        do_update(args, arg)
        return
    if silent:
        target = os.path.normpath(arg("--dir", DEFAULT_DIR))
        do_install(target, desktop="--no-desktop" not in args, startmenu="--no-startmenu" not in args,
                   reg="--no-register" not in args)
        return
    run_gui("install")


if __name__ == "__main__":
    main()
