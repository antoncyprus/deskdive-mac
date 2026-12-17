"""Loopback HTTP MCP transport for one local DeskDive desktop."""
import asyncio
import contextlib
import hmac
import itertools
import json
import os
from pathlib import Path
import tempfile

HOST = '127.0.0.1'
PORT = 47831
APP = Path.home() / 'Applications/DeskDive.app'
ROOT = Path.home() / '.local/share/bb-deskdive'
LIMIT = 1024 * 1024


class Desktop:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.pending = {}
        self.ids = itertools.count()
        self.task = self.timer = None

    async def start(self):
        # Launch Services associates screen and input permissions with DeskDive.app.
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        src, dst = folder / 'requests', folder / 'responses'
        for path in (src, dst):
            os.mkfifo(path, 0o600)
        self.stack = contextlib.ExitStack()
        try:
            self.pipe = self.stack.enter_context(open(src, 'r+b', buffering=0))
            out = self.stack.enter_context(open(dst, 'r+b', buffering=0))
            os.set_blocking(out.fileno(), False)
            os.set_blocking(self.pipe.fileno(), False)
            proc = await asyncio.create_subprocess_exec(
                '/usr/bin/open', '-g', '-n', '--stdin', str(src), '--stdout', str(dst),
                '--stderr', '/dev/null', '--env', f'HOME={folder}', str(APP),
                '--args', 'mcp', '--headless')
            if await asyncio.wait_for(proc.wait(), 8):
                raise OSError('Launch failed')
            self.task = asyncio.create_task(self.read(out))
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.timer:
            self.timer.cancel()
        if self.task:
            self.task.cancel()
            self.task = None
        for future in self.pending.values():
            if not future.done():
                future.set_exception(ConnectionError())
        self.stack.close()
        self.tmp.cleanup()

    async def read(self, reader):
        try:
            buf = bytearray()
            while True:
                chunk = reader.read(262144)
                if not chunk:
                    await asyncio.sleep(.025)
                    continue
                buf.extend(chunk)
                if len(buf) > 64 * LIMIT:
                    raise ValueError('Oversized response')
                while b'\n' in buf:
                    line, _, buf = buf.partition(b'\n')
                    self.dispatch(line)
        finally:
            if self.task is asyncio.current_task():
                self.close()

    def dispatch(self, line):
        data = json.loads(line)
        future = self.pending.get(data.get('id'))
        if future and not future.done():
            future.set_result(data)

    async def call(self, msg):
        # Rewrite ids across callers. Never block session_stop behind a pending action.
        key = next(self.ids)
        packet = json.dumps(dict(msg, id=key), ensure_ascii=False).encode() + b'\n'
        async with self.lock:
            if not self.task:
                await self.start()
            if self.timer:
                self.timer.cancel()
            future = self.pending[key] = asyncio.get_running_loop().create_future()
            try:
                view = memoryview(packet)
                async with asyncio.timeout(4):
                    while view:
                        try:
                            view = view[os.write(self.pipe.fileno(), view):]
                        except BlockingIOError:
                            await asyncio.sleep(.01)
            except BaseException:
                future.cancel()
                self.pending.pop(key)
                self.close()
                raise
            session = self.task
        try:
            answer = await asyncio.wait_for(future, 45)
            return dict(answer, id=msg['id'])
        except TimeoutError:
            if session is self.task:
                self.close()
            raise
        finally:
            self.pending.pop(key)
            if not self.pending and self.task:
                self.timer = asyncio.get_running_loop().call_later(120, self.close)


async def request(reader, token, desktop):
    async with asyncio.timeout(6):
        lines = (await reader.readuntil(b'\r\n\r\n')).decode('ascii').split('\r\n')
        method, path, version = lines[0].split()
        headers = {}
        for line in lines[1:-2]:
            k, v = line.split(':', 1)
            k = k.lower()
            if k in headers:
                return 400, None
            headers[k] = v.strip()
        if path != '/mcp' or headers.get('host') != f'{HOST}:{PORT}' or 'origin' in headers:
            return 403, None
        if not hmac.compare_digest(headers.get('x-deskdive-token', ''), token):
            return 401, None
        if method != 'POST':
            return 405, None
        size = int(headers.get('content-length', '0'))
        if not 0 < size <= LIMIT or 'transfer-encoding' in headers:
            return 400, None
        if headers.get('content-type','').split(';')[0].strip() != 'application/json':
            return 415, None
        data = json.loads(await reader.readexactly(size))
    if not isinstance(data, dict) or data.get('jsonrpc') != '2.0':
        return 400, None
    if 'id' not in data:
        return 202, None
    if data.get('method') not in ('initialize','ping','tools/list','tools/call'):
        return 200, dict(jsonrpc='2.0', id=data['id'], error=dict(code=-32601,message='Unsupported'))
    return 200, await desktop.call(data)


async def serve(reader, writer, token, desktop):
    try:
        try:
            code, result = await request(reader, token, desktop)
        except (ValueError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            code, result = 400, None
        except OSError:
            code, result = 502, None
        body = json.dumps(result).encode() if result else b''
        writer.write((f'HTTP/1.1 {code} Response\r\nContent-Type: application/json\r\n'
                      f'Content-Length: {len(body)}\r\nCache-Control: no-store\r\n'
                      'Allow: POST\r\nConnection: close\r\n\r\n').encode() + body)
        await writer.drain()
    finally:
        writer.close()


async def main():
    key = ROOT / 'access.token'
    token = key.read_text().strip()
    if len(token) < 40 or key.stat().st_mode & 0o077:
        raise PermissionError('Check token permissions')
    desktop = Desktop()
    server = await asyncio.start_server(lambda r,w: serve(r,w,token,desktop), HOST, PORT)
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    asyncio.run(main())
