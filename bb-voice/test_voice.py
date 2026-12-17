import asyncio
from array import array
import unittest
from unittest.mock import patch
import voice


class VoiceTests(unittest.IsolatedAsyncioTestCase):
    def test_quiet(self):
        d = voice.Detector()
        for _ in range(100):
            self.assertIsNone(d.feed(bytes(2560)))
        self.assertFalse(d.frames)

    async def test_dialogue(self):
        mic = asyncio.StreamReader()
        audio = array('f', [.15]*640*8+[0]*640*22).tobytes()
        calls = []
        spoken = asyncio.Event()
        async def fake(*args, data=None, **kw):
            calls.append((args, data))
            if args[0] == '/usr/bin/say':
                spoken.set()
            if 'output' in args:
                return {'output': 'Готово' if any('tell' in a for a,_ in calls) else 'Старый ответ'}
            return {}
        with patch.object(voice,'run',fake), patch.object(voice,'transcribe',
                side_effect=['Покажи время','Закончи разговор']):
            task = asyncio.create_task(voice.conversation('test',16000,mic,speak_replies=True))
            mic.feed_data(audio)
            await asyncio.wait_for(spoken.wait(), 3)
            mic.feed_data(audio)
            await asyncio.wait_for(task, 2)
        self.assertEqual(len([a for a,_ in calls if 'tell' in a]),1)
        self.assertEqual(calls[-1][1].decode(),'Готово')

    def test_exact_shortcuts(self):
        self.assertIsNone(voice.shortcut('Открой плейлисты'))
        self.assertEqual(voice.shortcut('Открой плейлисты', True)[-1],
                         voice.VERTERA + '/playlists')
        for phrase, target in [
            ('Открой, пожалуйста, YouTube на Safari.', voice.YOUTUBE),
            ('Включи Ютуб.', voice.YOUTUBE),
            ('Открой канал компании Эвертера на Ютубе.', voice.VERTERA),
            ('Покажи плейлисты Вертеры', voice.VERTERA + '/playlists'),
            ('Открой калькулятор', 'com.apple.calculator'),
            ('Запусти заметки', 'com.apple.Notes'),
        ]:
            self.assertEqual(voice.shortcut(phrase)[-1], target)
        for phrase in ['Не открывай калькулятор', 'Открой калькулятор и посчитай',
                       'Открой заметки и отправь их', 'Открой сайт https://example.com',
                       'YouTube', 'Открой калькулятор; ls', 'Плейлисты', 'Открой файл']:
            self.assertIsNone(voice.shortcut(phrase))

    async def test_shortcut_without_chat(self):
        mic = asyncio.StreamReader()
        audio = array('f', [.15]*640*8+[0]*640*22).tobytes()
        mic.feed_data(audio + audio)
        with patch.object(voice,'run') as command, patch.object(voice,'transcribe',
                side_effect=['Открой калькулятор','Конец разговора']):
            await asyncio.wait_for(voice.conversation('test',16000,mic), 2)
        command.assert_awaited_once_with('/usr/bin/open','-b','com.apple.calculator',limit=4)

    async def test_preview_not_dispatched(self):
        mic = asyncio.StreamReader()
        calls = []
        async def fake(*args, **kwargs):
            calls.append(args)
            return {}
        with patch.object(voice, 'run',fake), patch.object(voice,'transcribe',
                side_effect=['Открой калькулятор','Открой калькулятор и посчитай','Конец разговора']):
            task = asyncio.create_task(voice.conversation('test',16000,mic))
            mic.feed_data(array('f', [.15]*640*8+[0]*640*10).tobytes())
            await asyncio.sleep(.05)
            self.assertFalse(calls)
            audio = array('f', [.15]*640*8+[0]*640*22).tobytes()
            mic.feed_data(audio+audio)
            await asyncio.wait_for(task,2)
        self.assertFalse(any(c[0]=='/usr/bin/open' for c in calls))
        self.assertTrue(any('tell' in c for c in calls))

    def test_latest(self):
        for phrase in ['Открой последнее видео на канале Vertera YouTube.',
                       'Включи последнее видео Новертера','Открой последний ролик Вертеры']:
            self.assertEqual(voice.shortcut(phrase),voice.LATEST)
        self.assertIsNone(voice.shortcut('Открой последнее видео'))
        self.assertEqual(voice.shortcut('Открой последнее видео',True),voice.LATEST)

    async def test_quiet_default(self):
        mic = asyncio.StreamReader()
        audio = array('f', [.15]*640*8+[0]*640*22).tobytes()
        mic.feed_data(audio+audio)
        with patch.object(voice,'run') as command, patch.object(voice,'transcribe',
                side_effect=['Покажи время','Конец разговора']):
            await asyncio.wait_for(voice.conversation('test',16000,mic),2)
        command.assert_awaited_once()
        self.assertIn('tell',command.call_args.args)

    def test_spoken_variants(self):
        for phrase in ['Так, включи, пожалуйста, браузер Safari, открой YouTube Verter.',
                       'И открою YouTube-канал Вертер.', 'Включи Safari, открой канал Vertera на YouTube.',
                       'Открой, пожалуйста, Safari YouTube компания Вертер.',
                       'В Safari открой Ютуб канал Вертера']:
            self.assertEqual(voice.shortcut(phrase)[-1], voice.VERTERA, phrase)
        self.assertEqual(voice.shortcut('Включи последнее видео на канале, пожалуйста.',True),voice.LATEST)
        self.assertEqual(voice.shortcut('Включи с тридцатой минуты.'),('seek',1800))
        self.assertEqual(voice.shortcut('Перемотай на 30 минут'),('seek',1800))
        self.assertIn('with output muted',voice.shortcut('Так, отключи звук')[-1])
        for phrase in ['Не включи Safari', 'Не открывай YouTube', 'Открой Safari, а YouTube не открывай',
                       'Перемотай на 30 минут и удали файл', 'Вертер', 'Скажи как открыть Safari']:
            self.assertIsNone(voice.shortcut(phrase))

    async def test_fast_preview(self):
        mic = asyncio.StreamReader()
        audio = array('f', [.15]*640*8+[0]*640*5).tobytes()
        with patch.object(voice,'run') as command, patch.object(voice,'transcribe',
                side_effect=['Открой Safari','Конец разговора']):
            task=asyncio.create_task(voice.conversation('test',16000,mic))
            mic.feed_data(audio)
            await asyncio.sleep(.03)
            command.assert_not_called()
            mic.feed_data(bytes(640*4*7))
            await asyncio.sleep(.03)
            command.assert_awaited_once()
            mic.feed_data(audio+bytes(640*4*20))
            await asyncio.wait_for(task,2)

    def test_system_apps(self):
        with patch.dict(voice.SYSTEM_APPS, {'chess': '/System/Applications/Chess.app'}):
            self.assertEqual(voice.shortcut('Запусти приложение Chess'),
                             ('/usr/bin/open', '/System/Applications/Chess.app'))
            for phrase in ('Не запускай Chess', 'Открой Chess и удали файл',
                           'Открой Passwords', 'Открой /tmp/Chess.app'):
                self.assertIsNone(voice.shortcut(phrase))

    async def test_parallel_chat_preparation(self):
        mic = asyncio.StreamReader()
        started = asyncio.Event()
        sent = asyncio.Event()

        async def fake(*args, **kwargs):
            if 'output' in args:
                started.set()
            if 'tell' in args:
                sent.set()
            return {}

        async def recognize(*args):
            await started.wait()
            return 'Сколько сейчас времени?'

        with patch.object(voice, 'run', fake), patch.object(voice, 'transcribe', recognize):
            task = asyncio.create_task(voice.conversation('test', 16000, mic, speak_replies=True))
            try:
                mic.feed_data(array('f', [.15]*640*8+[0]*640*5).tobytes())
                await asyncio.wait_for(started.wait(), 1)
                self.assertFalse(sent.is_set())
                mic.feed_data(bytes(640*4*10))
                await asyncio.wait_for(sent.wait(), 1)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    def test_cabinet(self):
        for phrase in ('Открой в Safari личный кабинет Verter.',
                       'Открой личный кабинет Вертеры',
                       'Открой личный кабинет Вертера в Сафари', 'Открой кабинет Vertera.org'):
            self.assertEqual(voice.shortcut(phrase),
                             ('/usr/bin/open', '-b', 'com.apple.Safari', voice.CABINET))
        self.assertIsNone(voice.shortcut('Открой кабинет Vertera.org.example.com'))

    def test_focus_lease(self):
        import tempfile
        import os
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'focus.local'
            self.assertIsNone(voice.active_chat(path))
            for invalid in ('', 'bad', 'thr_a\nthr_b'):
                path.write_text(invalid)
                self.assertIsNone(voice.active_chat(path))
            path.write_text('thr_a')
            self.assertEqual(voice.active_chat(path)[0], 'thr_a')
            os.utime(path, (1, 1))
            self.assertIsNone(voice.active_chat(path))

    async def test_switch_chat(self):
        mic = asyncio.StreamReader()
        current = ('thr_a', 1)
        audio = array('f', [.15]*640*8).tobytes()
        silence = bytes(640*4*18)
        calls = []
        async def fake(*args, **kw):
            if 'tell' in args:
                calls.append(args[3])
            return {}
        with patch.object(voice, 'run', fake), patch.object(voice, 'transcribe',
                side_effect=['Один', 'Пропустить', 'Два', 'Нет чата', 'Конец разговора']):
            task = asyncio.create_task(voice.conversation(None, 16000, mic, focus=lambda: current))
            mic.feed_data(audio + silence + audio)
            await asyncio.sleep(.05)
            current = ('thr_b', 2)
            mic.feed_data(silence + audio + silence)
            await asyncio.sleep(.05)
            current = None
            mic.feed_data((audio + silence)*2)
            await asyncio.wait_for(task, 2)
        self.assertEqual(calls, ['thr_a', 'thr_b'])
