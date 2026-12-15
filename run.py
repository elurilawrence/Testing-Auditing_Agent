"""One entry point for browser serving and the optional desktop UI."""
from pathlib import Path
import argparse,sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'app'))

def main():
    if sys.version_info<(3,12):raise SystemExit('AuditPilot source requires Python 3.12 or later; Python 3.12 x64 is recommended.')
    parser=argparse.ArgumentParser(description='Run AuditPilot locally')
    parser.add_argument('mode',choices=['serve','desktop'],nargs='?',default='serve')
    parser.add_argument('--port',type=int,default=8899)
    args=parser.parse_args()
    if args.mode=='desktop':
        try:from gui import main as desktop
        except ImportError:raise SystemExit('Desktop dependencies are missing. Run: python -m pip install -r requirements-desktop.txt')
        desktop()
    else:
        from webserver import serve
        serve(args.port)

if __name__=='__main__':main()
