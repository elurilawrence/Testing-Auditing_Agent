"""Build CSS-compatible SCSS partials in declared order without Node dependencies."""
from pathlib import Path
import re

root = Path(__file__).resolve().parent
source = root / "scss"
entry = (source / "main.scss").read_text(encoding="utf-8")
names = re.findall(r'@use "([a-zA-Z0-9_-]+)";', entry)
if not names or re.sub(r'@use "[a-zA-Z0-9_-]+";', "", entry).strip():
    raise SystemExit("main.scss must contain only ordered @use declarations for this CSS-compatible build. For Sass-specific features, use a Sass compiler.")
(root / "style.css").write_text("/* Generated from web/scss/main.scss; do not edit directly. */\n" + "\n".join((source / ("_" + name + ".scss")).read_text(encoding="utf-8") for name in names), encoding="utf-8")
(root / "live.css").write_text((source / "_live.scss").read_text(encoding="utf-8"), encoding="utf-8")
print("Built style.css and live.css")
