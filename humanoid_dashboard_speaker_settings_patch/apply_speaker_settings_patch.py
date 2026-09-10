#!/usr/bin/env python3
from pathlib import Path
import re
import shutil
import sys

project = Path(
    sys.argv[1]
    if len(sys.argv) > 1
    else "/home/member1/robot_project/humanoid_robot"
).expanduser().resolve()

payload = Path(__file__).resolve().parent

backend = project / "dashboard/backend/app/speaker_api.py"
app = project / "dashboard/frontend/src/App.tsx"
settings = project / "dashboard/frontend/src/tabs/SettingsTab.tsx"

for path in [
    project / "dashboard/backend/app",
    project / "dashboard/frontend/src",
    app,
]:
    if not path.exists():
        raise SystemExit(f"ERROR: missing {path}")

backup = project / ".private/speaker_settings_patch_backup"
backup.mkdir(parents=True, exist_ok=True)

for path in [backend, app, settings]:
    if path.exists():
        shutil.copy2(path, backup / path.name)

backend.write_text(
    (payload / "files/speaker_api.py").read_text(),
    encoding="utf-8",
)

settings.parent.mkdir(parents=True, exist_ok=True)
settings.write_text(
    (payload / "files/SettingsTab.tsx").read_text(),
    encoding="utf-8",
)

text = app.read_text(encoding="utf-8")

if "SettingsTab" not in text:
    imports = list(
        re.finditer(r"^import .*?;\s*$", text, re.M)
    )
    line = 'import { SettingsTab } from "./tabs/SettingsTab";'
    if imports:
        pos = imports[-1].end()
        text = text[:pos] + "\n" + line + text[pos:]
    else:
        text = line + "\n" + text

m = re.search(r"type\s+Tab\s*=\s*([^;]+);", text)
if m and "'Settings'" not in m.group(1):
    replacement = "type Tab=" + m.group(1).rstrip() + "|'Settings';"
    text = text[:m.start()] + replacement + text[m.end():]

m = re.search(
    r"const\s+tabs\s*:\s*Tab\[\]\s*=\s*\[([^\]]*)\];",
    text,
    re.S,
)
if m and "'Settings'" not in m.group(1):
    body = m.group(1).rstrip()
    if body and not body.endswith(","):
        body += ","
    replacement = "const tabs:Tab[]=[" + body + "'Settings'];"
    text = text[:m.start()] + replacement + text[m.end():]

if "tab==='Settings'" not in text:
    marker = "{tab==='Logs'&&"
    pos = text.find(marker)

    if pos >= 0:
        text = (
            text[:pos]
            + "{tab==='Settings'&&<SettingsTab/>} "
            + text[pos:]
        )
    else:
        m = re.search(
            r"\{\s*tab\s*===\s*['\"]Logs['\"]",
            text,
        )
        if not m:
            raise SystemExit(
                "ERROR: could not find the Logs render in App.tsx. "
                "Backend and SettingsTab were installed, but App.tsx "
                "was not changed."
            )

        text = (
            text[:m.start()]
            + "{tab==='Settings'&&<SettingsTab/>} "
            + text[m.start():]
        )

app.write_text(text, encoding="utf-8")

print("PASS: speaker_api.py -> real Layer 02-07 services")
print("PASS: SettingsTab.tsx created")
print("PASS: Settings added to App.tsx")
print("Backup:", backup)
