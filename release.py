"""Випустити реліз на GitHub: тег vX.Y.Z + інсталятор з release/ + SHA-256 в описі.
   python release.py            — з нотатками за замовчуванням
   python release.py notes.md   — нотатки з файлу"""
import hashlib, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from engine import APP_VERSION, UPDATE_REPO  # noqa: E402

GH = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"


def main():
    setup = os.path.join(HERE, "release", f"RobRunFarmBot_Setup_{APP_VERSION}.exe")
    if not os.path.exists(setup):
        sys.exit(f"нема {setup} — спершу python build.py")
    sha = hashlib.sha256(open(setup, "rb").read()).hexdigest()
    notes = open(sys.argv[1], encoding="utf-8").read().strip() if len(sys.argv) > 1 else f"ROB RUN Farm Bot {APP_VERSION}"
    notes += f"\n\nSHA-256 (RobRunFarmBot_Setup_{APP_VERSION}.exe): {sha}"
    tag = f"v{APP_VERSION}"
    guide = os.path.join(HERE, "build", "INSTALL_UA.txt")   # GitHub не любить кирилицю в назвах файлів
    os.makedirs(os.path.dirname(guide), exist_ok=True)
    shutil.copy(os.path.join(HERE, "release", "ЯК_ВСТАНОВИТИ.txt"), guide)
    subprocess.run([GH, "release", "create", tag, setup, guide + "#Як встановити (UA).txt",
                    "--repo", UPDATE_REPO, "--title", f"{tag}", "--notes", notes, "--latest"], check=True)
    print("ok:", f"https://github.com/{UPDATE_REPO}/releases/tag/{tag}", sha)


if __name__ == "__main__":
    main()
