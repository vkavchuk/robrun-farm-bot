"""Оновлення через GitHub Releases.

Програма питає GitHub про останній реліз репозиторію, порівнює версію зі своєю, завантажує
інсталятор (RobRunFarmBot_Setup_X.Y.Z.exe з релізу) і запускає його в режимі --update: він
дочекається, поки програма закриється, поставить нову версію в ту саму папку і запустить її.
Налаштування і статистика лежать окремо (%APPDATA%\\RobRunFarmBot), оновлення їх не чіпає.

Щоб випустити нову версію: підняти APP_VERSION, `python build.py`, створити на GitHub реліз з тегом
vX.Y.Z і прикріпити release/RobRunFarmBot_Setup_X.Y.Z.exe. У описі релізу можна вказати SHA-256
інсталятора — програма звірить завантажений файл.
"""

import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.request

API = "https://api.github.com/repos/{repo}/releases/latest"
HEADERS = {"User-Agent": "RobRunFarmBot-updater", "Accept": "application/vnd.github+json"}
ASSET = re.compile(r"^RobRunFarmBot_Setup_[\w.\-]+\.exe$", re.I)
ALLOWED = ("https://github.com/", "https://objects.githubusercontent.com/",
           "https://release-assets.githubusercontent.com/")


def parse_ver(s):
    nums = [int(x) for x in re.findall(r"\d+", s or "")[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def newer(remote, local):
    return parse_ver(remote) > parse_ver(local)


def valid_repo(repo):
    return bool(re.fullmatch(r"[\w.\-]+/[\w.\-]+", repo or ""))


def latest(repo, timeout=8):
    """Останній реліз: {"version", "name", "notes", "url", "size", "sha256", "page"}; url=None — без інсталятора."""
    if not valid_repo(repo):
        raise ValueError("repo")
    req = urllib.request.Request(API.format(repo=repo), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    asset = next((a for a in d.get("assets", []) if ASSET.match(a.get("name", ""))), None)
    body = d.get("body") or ""
    m = re.search(r"\b([0-9a-fA-F]{64})\b", body)
    url = asset.get("browser_download_url") if asset else None
    if url and not url.startswith(ALLOWED):
        url = None
    return {"version": (d.get("tag_name") or "").lstrip("vV"), "name": d.get("name") or d.get("tag_name") or "",
            "notes": body.strip(), "url": url, "size": asset.get("size") if asset else None,
            "sha256": m.group(1).lower() if m else None, "page": d.get("html_url")}


def download(info, progress=None, cancel=None, timeout=30):
    """Завантажити інсталятор у тимчасову папку; перевірити розмір і SHA-256 (якщо вказаний). Повертає шлях."""
    folder = os.path.join(tempfile.gettempdir(), "RobRunFarmBot_update")
    os.makedirs(folder, exist_ok=True)
    name = os.path.basename(info["url"].split("?")[0])
    if not ASSET.match(name):
        name = f"RobRunFarmBot_Setup_{info['version']}.exe"
    dest = os.path.join(folder, name)
    part = dest + ".part"
    h = hashlib.sha256()
    req = urllib.request.Request(info["url"], headers={"User-Agent": HEADERS["User-Agent"]})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or info.get("size") or 0)
        done = 0
        while True:
            if cancel and cancel():
                raise InterruptedError()
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    if info.get("size") and done != info["size"]:
        os.remove(part)
        raise IOError("size")
    if info.get("sha256") and h.hexdigest() != info["sha256"]:
        os.remove(part)
        raise IOError("sha256")
    if os.path.exists(dest):
        os.remove(dest)
    os.replace(part, dest)
    return dest


def apply(path, launch=True):
    """Запустити інсталятор в режимі оновлення; після цього програму треба закрити."""
    # інсталятор Inno Setup: тихо, дочекається закриття програми і запустить її знову (/UPDATE)
    args = [path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"] + (["/UPDATE"] if launch else [])
    subprocess.Popen(args, close_fds=True, creationflags=0x00000008 | 0x00000200)  # DETACHED, NEW_GROUP
