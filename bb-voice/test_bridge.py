import asyncio
import unittest
from bridge import request, PORT

class Fake:
    async def call(self, data):
        return data

class Test(unittest.IsolatedAsyncioTestCase):
    async def check(self, expected, token='test', extra='', body=b'{"jsonrpc":"2.0","method":"ping","id":9}'):
        reader = asyncio.StreamReader()
        reader.feed_data((f'POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\n'
            f'Content-Length: {len(body)}\r\nContent-Type: application/json\r\n'
            f'X-DeskDive-Token: {token}\r\n{extra}\r\n').encode()+body)
        status, _ = await request(reader, 'test', Fake())
        self.assertEqual(status, expected)

    async def test_access(self):
        await self.check(401,'wrong')
        await self.check(403,extra='Origin: https://example.org\r\n')
        await self.check(400,extra='Host: example.org\r\n')
        await self.check(400,extra='Transfer-Encoding: chunked\r\n')
        await self.check(200)
        await self.check(202,body=b'{"jsonrpc":"2.0","method":"notifications/initialized"}')

    async def test_reply_ids(self):
        from bridge import Desktop
        desktop = Desktop()
        future = asyncio.get_running_loop().create_future()
        desktop.pending[7] = future
        desktop.dispatch(b'{"id":8,"result":"unrelated"}')
        self.assertFalse(future.done())
        desktop.dispatch(b'{"id":7,"result":"ok"}')
        self.assertEqual((await future)['result'], 'ok')
