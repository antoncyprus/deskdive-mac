"""Install the local shortcut for the current BB thread."""
import os
import plistlib
import re
import shutil
import subprocess
import sys
from pathlib import Path
from bridge import ROOT

thread = os.environ['BB_THREAD_ID']
assert re.fullmatch(r'thr_[a-z0-9]+', thread)
assert (ROOT / 'access.token').is_file()
os.umask(0o077)
label = 'local.bb-deskdive.hotkey'
domain = f'gui/{os.getuid()}'
plist = Path.home() / 'Library/LaunchAgents' / (label + '.plist')
exe = ROOT / 'hotkey'
src = Path(__file__).parent
subprocess.run(['/usr/bin/clang', '-framework', 'Carbon', '-framework', 'AppKit', src/'hotkey.m',
                '-o', ROOT/'hotkey.new'], check=True)
if plist.exists():
    subprocess.run(['launchctl', 'bootout', domain + '/' + label], check=False)
try:
    subprocess.run([ROOT/'hotkey.new', '--probe'], check=True)
except subprocess.CalledProcessError:
    if plist.exists():
        subprocess.run(['launchctl', 'bootstrap', domain, plist], check=False)
    raise
(ROOT/'hotkey.new').replace(exe)
shutil.copyfile(src/'focus.py', ROOT/'focus.py')
shutil.copyfile(src/'live.py', ROOT/'live.py')
plist.write_bytes(plistlib.dumps(dict(Label=label, RunAtLoad=True, KeepAlive=True,
    ProgramArguments=[str(exe), sys.executable, '-I', str(ROOT/'focus.py'), thread])))
subprocess.run(['launchctl', 'bootstrap', domain, plist], check=True)
