"""Launch the interactive DeskDive session without a Terminal window."""
import os
import signal
from pathlib import Path
import subprocess
import tempfile


def launch():
    # DeskDive exits on stdin EOF. Hold a private FIFO open until double Esc.
    with tempfile.TemporaryDirectory(prefix='deskdive-live-') as folder:
        pipe = Path(folder) / 'input'
        os.mkfifo(pipe, 0o600)
        with pipe.open('r+b', buffering=0) as channel:
            fd = channel.fileno()
            os.set_blocking(fd, False)

            def resume(*_):
                try:
                    os.write(fd, b'/resume\n')
                except BlockingIOError:
                    pass

            previous = signal.signal(signal.SIGUSR1, resume)
            try:
                subprocess.run(['/usr/bin/open', '-n', '-W', '--stdin', str(pipe),
                                '--env', 'DESKDIVE_CLOSE_VOICE=1',
                                '--stdout', '/dev/null', '--stderr', '/dev/null',
                                str(Path.home() / 'Applications/DeskDive.app'),
                                '--args', 'run'], check=True)
            finally:
                signal.signal(signal.SIGUSR1, previous)


if __name__ == '__main__':
    launch()
