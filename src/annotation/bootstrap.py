"""Authenticated notebook checkout without putting tokens in URLs or Git config."""


def ensure_checkout(url, destination, token=None, update=False):
    import base64
    import os
    import subprocess
    from pathlib import Path
    from urllib.parse import urlparse

    destination = Path(destination)
    existing = (destination / '.git').exists()
    if existing and not update:
        return destination
    if not existing and destination.exists() and any(destination.iterdir()):
        raise RuntimeError('Hedef klasör dolu ama Git deposu değil. REPO için başka bir klasör seç; mevcut dosyalar silinmedi.')
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.hostname != 'github.com' or parsed.username or parsed.password:
        raise ValueError('Kimlik bilgisi içermeyen bir https://github.com/... adresi kullan.')
    env = os.environ.copy()
    env.update({'GIT_TERMINAL_PROMPT':'0', 'GIT_CONFIG_COUNT':'1',
                'GIT_CONFIG_KEY_0':'credential.helper', 'GIT_CONFIG_VALUE_0':''})
    encoded = None
    if token:
        encoded = base64.b64encode(('x-access-token:' + token).encode()).decode()
        env.update({'GIT_CONFIG_COUNT':'2', 'GIT_CONFIG_KEY_1':'http.https://github.com/.extraheader',
                    'GIT_CONFIG_VALUE_1':'Authorization: Basic ' + encoded})
    if existing:
        status = subprocess.run(['git','-C',str(destination),'status','--porcelain','--untracked-files=no'],env=env,capture_output=True,text=True,timeout=30)
        if status.returncode or status.stdout.strip():
            raise RuntimeError('Depodaki yerel değişiklikler korunuyor. Güncellemeden önce değişikliklerini kaydet veya REPO için yeni klasör seç.')
        command = ['git','-C',str(destination),'pull','--ff-only']
    else:
        command = ['git','clone','--depth','1',url,str(destination)]
    result = subprocess.run(command,
                            env=env,capture_output=True,text=True,timeout=180)
    if result.returncode:
        message = (result.stderr or result.stdout or 'Git clone başarısız.').strip()
        for secret in (token,encoded):
            if secret:message = message.replace(secret,'[hidden]')
        if any(word in message.lower() for word in ['username','authentication','repository not found','403','401']):
            raise PermissionError('GitHub erişimi gerekli. GITHUB_TOKEN bu depoya Contents: Read-only izni vermeli; varsa kuruluş onayını da kontrol et.\n' + message)
        raise RuntimeError('Git deposu indirilemedi:\n' + message)
    return destination
