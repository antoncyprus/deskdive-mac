"""Install a menu bar application. Do not start it or enable the microphone."""
from pathlib import Path
import plistlib
import shutil
import subprocess
from bridge import ROOT

app = Path.home() / 'Applications/BB Voice.app'
bundle = 'local.bb-deskdive.voice'
info = app / 'Contents/Info.plist'
if app.exists() and plistlib.loads(info.read_bytes())['CFBundleIdentifier'] != bundle:
    raise FileExistsError(app)
src = Path(__file__).parent
ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
plugin = src / 'bb-plugin-voice-focus'
subprocess.run(['npm', 'ci', '--ignore-scripts', '--no-audit', '--no-fund'], cwd=plugin, check=True)
subprocess.run(['bb', 'plugin', 'build'], cwd=plugin, check=True)
subprocess.run(['bb', 'plugin', 'install', str(plugin.resolve()), '--yes'], check=True)
exe = app / 'Contents/MacOS/BBVoice'
exe.parent.mkdir(parents=True, exist_ok=True)
subprocess.run(['/usr/bin/swiftc', src/'Voice.swift', '-o', exe], check=True)
info.write_bytes(plistlib.dumps(dict(CFBundleIdentifier=bundle, CFBundleExecutable='BBVoice',
    CFBundleName='BB Voice', CFBundlePackageType='APPL', CFBundleVersion='1', LSUIElement=True,
    NSMicrophoneUsageDescription='Для голосового разговора в текущем чате BB.')))
# The compiled helper only sees compact voices on some macOS installations.
shutil.copyfile(src/'Elena.swift', ROOT/'elena')
(ROOT/'elena').chmod(0o700)
shutil.copyfile(src/'voice.py', ROOT/'voice.py')
subprocess.run(['codesign', '--force', '-s', '-', app], check=True)
subprocess.run(['codesign', '--verify', '--strict', app], check=True)
