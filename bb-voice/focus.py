"""Focus the selected BB chat and warm up its local DeskDive session."""
import http.client
import json
from pathlib import Path
import subprocess
import sys
import time

root = Path(__file__).parent
bb = Path.home() / '.local/bin/bb'
thread = sys.argv[1]
subprocess.run(['/usr/bin/open', '-b', 'dev.bb.desktop'], check=True)
for delay in (0.25, 1, 2):
    time.sleep(delay)
    opened = subprocess.run([bb, 'thread', 'open', thread, '--json'],
                            capture_output=True, timeout=8)
    if not opened.returncode and json.loads(opened.stdout).get('delivered'):
        break
else:
    sys.exit(1)
connections = subprocess.check_output([bb, 'mcp-gateway', 'list', '--thread', thread],
                                      text=True, timeout=8)
if not any(row.split()[:2] == ['deskdive', 'on'] for row in connections.splitlines()):
    sys.exit(0)
# Only check readiness. Never resume a paused or stopped session automatically.
client = http.client.HTTPConnection('127.0.0.1', 47831, timeout=8)
client.request('POST', '/mcp', json.dumps(dict(jsonrpc='2.0', id=1, method='tools/call',
    params=dict(name='session_status', arguments={}))),
    {'Content-Type':'application/json','X-DeskDive-Token':(root/'access.token').read_text().strip()})
if 'result' not in json.load(client.getresponse()):
    sys.exit(2)
