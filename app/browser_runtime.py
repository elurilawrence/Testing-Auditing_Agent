"""Locate managed Chromium or installed Google Chrome without attaching normal profiles."""
from __future__ import annotations
import os,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def resolve_browser(default_path=None):
    explicit=os.environ.get('AUDITPILOT_CHROMIUM')
    if explicit:
        if not Path(explicit).is_file():raise ValueError('BROWSER_PATH_INVALID: AUDITPILOT_CHROMIUM points to a missing file. Correct/remove that setting and retry.')
        return str(Path(explicit)),'Configured testing browser'
    managed=sorted((ROOT/'browsers').glob('**/chrome.exe'))
    if managed:return str(managed[0]),'Managed testing Chromium'
    if default_path and Path(default_path).is_file():return str(default_path),'Playwright Chromium'
    candidates=[]
    for base in (os.environ.get('PROGRAMFILES'),os.environ.get('PROGRAMFILES(X86)'),os.environ.get('LOCALAPPDATA')):
        if base:candidates.append(Path(base)/'Google/Chrome/Application/chrome.exe')
    candidates.append(Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'))
    for command in ('google-chrome','google-chrome-stable','chromium','chromium-browser'):
        value=shutil.which(command)
        if value:candidates.append(Path(value))
    for path in candidates:
        if path.is_file():return str(path),'Installed Chrome (isolated testing profile)'
    raise ValueError('BROWSER_NOT_INSTALLED: No testing Chromium or installed Google Chrome was found. Run: python -m playwright install chromium; then start the assessment again. No page/API runtime checks have run.')
