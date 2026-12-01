"""Shared configuration for the bot and local setup."""
import os
from pathlib import Path

DEFAULT_REASONS = ["Allgemeine Frage", "Technisches Problem", "Fehler melden", "Spieler melden", "Sonstiges"]
DATA = Path(os.getenv("BOT_DATA_DIR", str(Path(os.getenv("LOCALAPPDATA", "/tmp")) / "SupportTicketBot")))

def read_env(path):
    if not Path(path).exists():
        return {}
    values = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values

def parse_reasons(value):
    reasons = list(dict.fromkeys(x.strip() for x in value.split("|") if x.strip()))
    if not reasons or len(reasons) > 25 or any(len(x) > 100 for x in reasons):
        raise ValueError("Bitte 1 bis 25 Gründe mit jeweils maximal 100 Zeichen angeben.")
    return reasons

def write_status(state):
    import json
    DATA.mkdir(parents=True, exist_ok=True)
    target = DATA / "status.json"
    temp = DATA / f"status-{os.getpid()}.tmp"
    temp.write_text(json.dumps({"pid": os.getpid(), "state": state}), encoding="utf-8")
    temp.replace(target)

class InstanceLock:
    """OS lock released automatically when the bot exits, including crashes."""
    def __enter__(self):
        DATA.mkdir(parents=True, exist_ok=True)
        self.file = (DATA / "bot.lock").open("a+b")
        self.file.seek(0)
        if os.name == "nt":
            import msvcrt
            if not self.file.read(1):
                self.file.write(b"0"); self.file.flush()
            self.file.seek(0)
            try:
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                self.file.close()
                raise RuntimeError("Der Bot läuft bereits auf diesem Computer.")
        else:
            import fcntl
            try:
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                self.file.close()
                raise RuntimeError("Der Bot läuft bereits.")
        return self

    def __exit__(self, *args):
        self.file.close()

