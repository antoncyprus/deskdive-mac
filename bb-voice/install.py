"""Install as a per-user LaunchAgent. Reinstall preserves the shared key."""
import os
import plistlib
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from bridge import ROOT, APP

label = 'local.bb-deskdive'
domain = f'gui/{os.getuid()}'
plist = Path.home() / 'Library/LaunchAgents' / (label + '.plist')
os.umask(0o077)
assert sys.version_info >= (3, 11) and APP.is_dir()
ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
key = ROOT / 'access.token'
if not key.exists():
    with key.open('x') as out:
        out.write(secrets.token_hex(32))
if plist.exists():
    subprocess.run(['launchctl', 'bootout', domain + '/' + label], check=False)
shutil.copyfile(Path(__file__).with_name('bridge.py'), ROOT / 'bridge.py')
plist.parent.mkdir(parents=True, exist_ok=True)
plist.write_bytes(plistlib.dumps(dict(Label=label, RunAtLoad=True, KeepAlive=True,
    ProgramArguments=[sys.executable, '-I', str(ROOT / 'bridge.py')])))
subprocess.run(['launchctl', 'bootstrap', domain, str(plist)], check=True)
