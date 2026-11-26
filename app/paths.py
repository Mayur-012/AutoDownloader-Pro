from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DOWNLOADS_DIR = ROOT_DIR / "downloads"
LOGS_DIR = ROOT_DIR / "logs"
DATABASE_PATH = DATA_DIR / "autodownloader.db"

for directory in (DATA_DIR, DOWNLOADS_DIR, LOGS_DIR):
    directory.mkdir(parents=True, exist_ok=True)
