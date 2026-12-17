"""One user-initiated conversation. Input is mono float32 from Voice.swift."""
from array import array
from collections import deque
import asyncio
import json
import os
import time
from pathlib import Path
import re
import signal
import sys
import tempfile
import wave

BB = str(Path.home() / '.local/bin/bb')
APPS = {
    'калькулятор': 'com.apple.calculator', 'сафари': 'com.apple.Safari',
    'safari': 'com.apple.Safari', 'заметки': 'com.apple.Notes',
    'finder': 'com.apple.finder', 'файндер': 'com.apple.finder',
    'календарь': 'com.apple.iCal', 'напоминания': 'com.apple.reminders',
    'настройки': 'com.apple.systempreferences', 'настройки системы': 'com.apple.systempreferences',
    'системные настройки': 'com.apple.systempreferences',
}
YOUTUBE = 'https://www.youtube.com/'
VERTERA = YOUTUBE + '@VerteraOrg'
CABINET = 'https://boss.vertera.org/ru/'
LATEST = ('latest-vertera',)


async def latest_video():
    # Fetch only the public channel listing. Never use a URL supplied by the page.
    p = await asyncio.create_subprocess_exec(
        '/usr/bin/curl', '-qfsS', '--max-time', '3', '--max-filesize', '6000000',
        VERTERA + '/videos', stdout=asyncio.subprocess.PIPE)
    try:
        page, _ = await p.communicate()
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()
    grid = page.partition(b'"richGridRenderer":')[2]
    match = re.search(rb'"contentId":"([A-Za-z0-9_-]{11})","contentType":"LOCKUP_CONTENT_TYPE_VIDEO"', grid)
    if p.returncode or not match:
        raise RuntimeError('No verified video entry')
    return YOUTUBE + 'watch?v=' + match[1].decode('ascii')


def normalize(text):
    return ' '.join(re.findall(r'[а-яa-z0-9]+', text.casefold().replace('ё', 'е')))


# Only system bundles, never arbitrary paths or apps downloaded by the user.
SYSTEM_APPS = {normalize(app.stem): str(app)
               for app in Path('/System/Applications').glob('*.app')
               if not app.is_symlink() and app.stem not in
               {'Passwords', 'Automator', 'Shortcuts', 'Siri', 'Siri AI', 'Time Machine'}}
for alias, name in [('карты','maps'), ('музыку','music'), ('почту','mail'),
                    ('часы','clock'), ('контакты','contacts'), ('книги','books'),
                    ('сообщения','messages'), ('погоду','weather'), ('фото','photos'),
                    ('шахматы','chess'), ('словарь','dictionary'), ('подкасты','podcasts')]:
    if name in SYSTEM_APPS:
        SYSTEM_APPS[alias] = SYSTEM_APPS[name]


def shortcut(text, channel=False):
    # Exact requests only. No shell, user-provided URL, search query or file path.
    if re.search(r'[^а-яёa-z0-9\s,.!?-]', text, re.I):
        return
    phrase = re.sub(r'\b(пожалуйста|мне)\b', ' ', normalize(text))
    phrase = ' '.join(phrase.split())
    phrase = re.sub(r'^(?:(?:так|угу|ну|и|а|давай) )+', '', phrase)
    if phrase in ('отключи звук','выключи звук','убери звук','без звука'):
        return ('/usr/bin/osascript', '-e', 'set volume with output muted')
    if phrase in ('включи звук','верни звук'):
        return ('/usr/bin/osascript', '-e', 'set volume without output muted')
    seek = re.fullmatch(r'(?:включи|перемотай|запусти|поставь) (?:видео )?(?:на |с )'
                        r'(\d{1,3}|тридцать|тридцатой|тридцатую) минут(?:у|ы|е)?', phrase)
    if seek:
        minutes = int(seek[1]) if seek[1].isdigit() else 30
        return ('seek',minutes*60)
    phrase = re.sub(r'\b(?:ю ?туб[ае]?|you ?tube)\b', 'youtube', phrase)
    phrase = re.sub(r'\b(?:сафари|safari)\b', 'safari', phrase)
    verb = r'(?:открой|открою|открывай|запусти|покажи|включи|открыть|включить|запустить|перейди на)'
    phrase, matched = re.subn(r'^(?:в safari )?' + verb + ' ', '', phrase, count=1)
    if not matched:
        return
    phrase = re.sub(r'^(?:в |на )?(?:браузер[е]? )?safari (?:и |а потом |затем )?(?:'+verb+' )?', '', phrase)
    phrase = re.sub(r' (?:на|в) (?:браузере )?safari$', '', phrase)
    phrase = re.sub(r'^(?:приложение |браузер )', '', phrase)
    if phrase in APPS:
        return ('/usr/bin/open', '-b', APPS[phrase])
    if phrase in SYSTEM_APPS:
        return ('/usr/bin/open', SYSTEM_APPS[phrase])
    if re.fullmatch(r'(?:личный )?кабинет (?:компании )?(?:vertera?|э?вертер[аы]?)(?: org?)?', phrase):
        return ('/usr/bin/open', '-b', 'com.apple.Safari', CABINET)
    if phrase == 'youtube':
        return ('/usr/bin/open', '-b', 'com.apple.Safari', YOUTUBE)
    phrase = re.sub(r'^(?:(?:на |в )?youtube )', '', phrase)
    phrase = re.sub(r' (?:на |в )?youtube$', '', phrase)
    phrase = re.sub(r'\b(?:verter|э?вертер[аы]?|новертера)\b', 'vertera', phrase)
    if (channel and re.fullmatch(r'(?:последнее видео|последний ролик)(?: на канале)?', phrase)) or re.fullmatch(
            r'(?:последнее видео|последний ролик) (?:на |с )?(?:канале? |канала )?(?:компани[ия] )?vertera', phrase):
        return LATEST
    if channel and phrase in ('плейлисты', 'вкладку плейлисты', 'вкладку видео'):
        return ('/usr/bin/open', '-b', 'com.apple.Safari',
                VERTERA + ('/videos' if phrase.endswith('видео') else '/playlists'))
    if re.fullmatch(r'(?:канал )?(?:компани[ия] )?(?:э?вертер[аы]?|vertera)', phrase):
        return ('/usr/bin/open', '-b', 'com.apple.Safari', VERTERA)
    if re.fullmatch(r'(?:плейлисты|видео) (?:канала )?(?:э?вертер[аы]?|vertera)', phrase):
        path = '/playlists' if phrase.startswith('плейлисты') else '/videos'
        return ('/usr/bin/open', '-b', 'com.apple.Safari', VERTERA + path)


async def seek_youtube(seconds):
    # Only the active YouTube watch tab. Never forward a URL from speech.
    script = ('tell application "Safari" to get URL of current tab of front window')
    p = await asyncio.create_subprocess_exec('/usr/bin/osascript','-e',script,stdout=asyncio.subprocess.PIPE)
    out, _ = await asyncio.wait_for(p.communicate(), 2)
    url = out.decode().strip()
    video = re.fullmatch(r'https://www[.]youtube[.]com/watch[?]v=([a-zA-Z0-9_-]{11})(?:[&#].*)?', url)
    if not video:
        raise RuntimeError('No YouTube video')
    base = YOUTUBE + 'watch?v=' + video[1]
    await run('/usr/bin/osascript', '-e', 'tell application "Safari"', '-e',
              f'if URL of current tab of front window starts with "{base}" then set URL of current tab of front window to "{base}&t={int(seconds)}s&autoplay=1"',
              '-e','end tell','-e','return 1',limit=3)


async def run(*args, data=None, limit=15):
    p = await asyncio.create_subprocess_exec(*args, stdin=asyncio.subprocess.PIPE,
                                              stdout=asyncio.subprocess.PIPE)
    try:
        out, _ = await asyncio.wait_for(p.communicate(data), limit)
        if p.returncode:
            raise RuntimeError(args[0])
        return json.loads(out) if out.strip() and args[0] == BB else {}
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()


async def transcribe(frames, rate):
    settings = await run(BB, 'settings', 'ai-services', 'show', '--json')
    if settings['selections']['voice'].get('serviceId') != 'gigaam':
        raise RuntimeError('Local GigaAM required')
    with tempfile.TemporaryDirectory() as d:
        path = str(Path(d) / 'speech.wav')
        with wave.open(path, 'wb') as f:
            f.setparams((1, 2, rate, 0, 'NONE', ''))
            f.writeframes(array('h', (max(-32768, min(32767, int(x*32767)))
                                      for x in array('f', b''.join(frames)))).tobytes())
        result = await run(BB, 'voice', 'transcribe', path, '--type', 'audio/wav', '--json')
        return result['text'].strip()


class Detector:
    # Preview after 160 ms. Local shortcuts can run after 480 ms, chat after 600 ms.
    def __init__(self):
        self.pre = deque(maxlen=8)
        self.frames = []
        self.quiet = self.loud = 0

    def feed(self, frame):
        samples = array('f', frame)
        active = sum(x*x for x in samples) > len(samples)*0.008**2
        self.loud = self.loud+1 if active else 0
        self.quiet = 0 if active else self.quiet+1
        if not self.frames:
            self.pre.append(frame)
            if self.loud >= 3:
                self.frames = list(self.pre)
                self.pre.clear()
        else:
            self.frames.append(frame)
            if self.quiet >= 15 or len(self.frames) >= 750:
                utterance, self.frames = self.frames, []
                self.loud = 0
                return utterance


def spoken(text):
    text = re.sub(r'`{3}.*?`{3}|https?://\S+|\S+@\S+|\S{40,}', '', text, flags=re.S)
    return re.sub(r'[*#`_\[\]()]', '', text).strip()[:550]


async def say_reply(command, data):
    try:
        await run(*command, data=data, limit=90)
    except (OSError, RuntimeError):
        if len(command) == 1:
            await run('/usr/bin/say', '-v', 'Milena', data=data, limit=90)


def active_chat(path=Path(__file__).with_name('focus.local')):
    # The plugin replaces this file on selection changes, touching it on heartbeat.
    # Keep the inode to detect even a switch away and back during one utterance.
    try:
        with path.open('rb') as f:
            stat = os.fstat(f.fileno())
            value = f.read(106)
        if (0 <= time.time() - stat.st_mtime <= 15
                and re.fullmatch(rb'thr_[a-zA-Z0-9_-]{1,100}', value)):
            return value.decode('ascii'), stat.st_ino
    except OSError:
        pass
    return None


async def conversation(thread, rate, stream, *, speak_replies=False, focus=None):
    if focus is None:
        focus = lambda: (thread, 0)
    queue = asyncio.Queue(maxsize=3)
    pending = set()
    done = asyncio.Event()
    speech = None
    detector = Detector()
    last, waiting = '', False
    channel_until = 0
    clock = asyncio.get_running_loop()
    deadline = clock.time()+120
    clock.add_signal_handler(signal.SIGTERM, done.set)

    async def hear():
        nonlocal deadline, waiting
        preview = baseline = None
        while clock.time() < deadline:
            chunk = await stream.readexactly(4*(rate//25))
            if not detector.frames and not detector.loud:
                target = focus()
            audio = detector.feed(chunk)
            if preview and detector.quiet == 0:
                if baseline:
                    baseline.cancel()
                    await asyncio.gather(baseline, return_exceptions=True)
                    pending.discard(baseline)
                    baseline = None
                preview.cancel()
                await asyncio.gather(preview, return_exceptions=True)
                pending.discard(preview)
                preview = None
            if detector.frames and detector.quiet == 4 and preview is None:
                preview = asyncio.create_task(transcribe(detector.frames.copy(), rate))
                pending.add(preview)
                # Read only the previous reply while recognition is running.
                # No partial speech is sent to the chat.
                if speak_replies and target and target == focus() and queue.empty() and not waiting:
                    baseline = asyncio.create_task(output(target))
                    pending.add(baseline)
            if (detector.frames and detector.quiet >= 12 and preview and preview.done()
                    and not preview.cancelled() and not preview.exception()
                    and shortcut(preview.result(), clock.time() < channel_until)):
                audio, detector.frames = detector.frames, []
            if detector.frames and speech and not speech.done():
                speech.cancel()
            if audio:
                waiting = False
                await queue.put((audio, preview, baseline, target))
                preview = baseline = None
        done.set()

    async def send():
        nonlocal waiting, last, deadline, channel_until
        while True:
            audio, preview, baseline, target = await queue.get()
            if preview is None:
                text = await transcribe(audio, rate)
            else:
                text = await preview
                pending.discard(preview)
            if baseline:
                pending.discard(baseline)
                if not text or shortcut(text, clock.time() < channel_until):
                    baseline.cancel()
                    await asyncio.gather(baseline, return_exceptions=True)
                    baseline = None
                else:
                    last = await baseline
            if not text:
                continue
            if text.lower().strip(' .!?') in ('закончи разговор','выключи микрофон','конец разговора'):
                done.set()
                return
            deadline = clock.time()+120
            action = shortcut(text, clock.time() < channel_until)
            if action:
                try:
                    if action[0] == 'seek':
                        await seek_youtube(action[1])
                        continue
                    latest = action == LATEST
                    if latest:
                        action = ('/usr/bin/open', '-b', 'com.apple.Safari', await latest_video())
                    await run(*action, limit=4)
                    if latest or action[-1].startswith(VERTERA):
                        channel_until = clock.time()+180
                    elif action[0] == '/usr/bin/open':
                        channel_until = 0
                    continue
                except (OSError, RuntimeError, TimeoutError):
                    pass
            if not target or target != focus():
                continue
            if speak_replies and baseline is None:
                last = await output(target)
            if target != focus():
                continue
            message = ('Голосовая реплика (автораспознавание). Отвечай кратко. '
                       'Уточни перед необратимыми действиями или отправкой данных.\n' + text)
            await run(BB, 'thread', 'tell', target[0], '--mode', 'auto', '--json',
                      '--message-file', '-', data=message.encode())
            waiting = target if speak_replies else None

    async def output(target):
        result = await run(BB, 'thread', 'output', target[0], '--json')
        return result.get('output') or ''

    async def speak():
        nonlocal last, speech, waiting
        while True:
            await asyncio.sleep(.3)
            if waiting and waiting != focus():
                waiting = None
                if speech and not speech.done():
                    speech.cancel()
            if not waiting or detector.frames or not queue.empty():
                continue
            target = waiting
            reply = await output(target)
            if target != waiting or target != focus() or detector.frames or not reply or reply == last:
                continue
            last = reply
            if spoken(reply):
                if speech and not speech.done():
                    speech.cancel()
                elena = Path(__file__).with_name('elena')
                command = (str(elena),) if elena.is_file() else ('/usr/bin/say', '-v', 'Milena')
                speech = asyncio.create_task(say_reply(command, spoken(reply).encode()))

    jobs = [asyncio.create_task(fn()) for fn in (hear, send, done.wait)]
    if speak_replies:
        jobs.append(asyncio.create_task(speak()))
    try:
        finished, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
        for task in finished:
            task.result()
    finally:
        jobs.extend(pending)
        if speech:
            jobs.append(speech)
        for task in jobs:
            task.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)


async def main():
    stream = asyncio.StreamReader()
    await asyncio.get_running_loop().connect_read_pipe(lambda: asyncio.StreamReaderProtocol(stream), sys.stdin)
    await conversation(None, int(sys.argv[-1]), stream, focus=active_chat,
                       speak_replies=Path(__file__).with_name('speak.local').is_file())


if __name__ == '__main__':
    asyncio.run(main())
