"""Local startup checks with bounded waits and redacted diagnostics."""
import signal,time
from pathlib import Path


def log_tail(path,secrets=()):
    try:text=Path(path).read_text(encoding='utf-8',errors='replace')
    except OSError:return '(server log unavailable)'
    for value in secrets:
        if value:text=text.replace(value,'[hidden]')
    return text[-8000:]


def wait_for_server(process,base,log_path,secrets=(),timeout=300,http=None):
    if http is None:
        import requests
        http=requests.Session();http.trust_env=False
    start=time.monotonic();next_update=0;dumped=False;last='not listening yet'
    while time.monotonic()-start < timeout:
        elapsed=time.monotonic()-start
        if process.poll() is not None:
            raise RuntimeError('Label Studio exited during startup.\n'+log_tail(log_path,secrets))
        try:
            response=http.get(base+'/health/',timeout=2,allow_redirects=False)
            last=f'HTTP {response.status_code}'
            if response.status_code==200 and response.json().get('status')=='UP':
                print('Label Studio hazır.',flush=True);return
        except (OSError,ValueError) as error:last=type(error).__name__
        if elapsed>=next_update:
            print(f'Label Studio açılıyor: {int(elapsed)} sn | {last}',flush=True);next_update=elapsed+20
        if elapsed>=75 and not dumped and hasattr(signal,'SIGUSR1'):
            process.send_signal(signal.SIGUSR1);dumped=True
        time.sleep(2)
    raise TimeoutError(f'Label Studio hazır olmadı ({int(timeout)} sn; {last}).\n'+log_tail(log_path,secrets))
