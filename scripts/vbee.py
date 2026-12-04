"""Vbee.vn TTS client (Vietnamese voices; default Vietnamese narrator since 2026-12-04). Async: submit, poll, download.
Same API and limits as the user's OmniVoice Playground (backend/vbee_api.py): POST /v1/tts with mode "async", at most
100,000 characters per request (we send <= MAX_CHARS), poll /v1/tts/requests/<id> until COMPLETED, download audioLink.

Credentials (never printed or written anywhere): env VBEE_APP_ID / VBEE_ACCESS_TOKEN (also the Windows user env), then
the OmniVoice Playground files next to this workspace: backend/.env, backend/vbee_config.json, "id VBEE.txt".
The token falls back to the app id, as in OmniVoice.
"""
import json, os, random, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

from common import ROOT

TTS_URL = 'https://api.vbee.vn/v1/tts'
REQ_URL = 'https://api.vbee.vn/v1/tts/requests'
WEBHOOK = 'https://example.com/vbee-callback'  # required by the API; we poll instead
MAX_CHARS = 95_000                            # Vbee refuses more than 100,000 characters in one request
OMNI = ROOT.parent / 'OmniVoice_Playground'


def _user_env(name):
    v = os.environ.get(name)
    if not v and sys.platform == 'win32':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as h:
                v = winreg.QueryValueEx(h, name)[0]
        except OSError:
            v = None
    return (v or '').strip()


def _omni_config():
    cfg = {}
    for p in (OMNI / 'backend' / '.env', OMNI / '.env'):
        if p.is_file():
            for line in p.read_text(encoding='utf-8', errors='ignore').splitlines():
                k, sep, v = line.strip().partition('=')
                if sep and not k.startswith('#'):
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k in ('VBEE_APP_ID', 'VBEE_APPID') and v:
                        cfg.setdefault('app_id', v)
                    elif k in ('VBEE_ACCESS_TOKEN', 'VBEE_TOKEN') and v:
                        cfg.setdefault('access_token', v)
    p = OMNI / 'backend' / 'vbee_config.json'
    if p.is_file():
        try:
            for k, v in json.loads(p.read_text(encoding='utf-8')).items():
                if k in ('app_id', 'access_token') and v:
                    cfg.setdefault(k, str(v).strip())
        except (ValueError, AttributeError):
            pass
    for p in (OMNI / 'id VBEE.txt', OMNI / 'backend' / 'id VBEE.txt'):
        if p.is_file():
            cur = None
            for line in p.read_text(encoding='utf-8', errors='ignore').splitlines():
                line = line.strip()
                if line.lower() in ('id', 'app_id', 'appid'):
                    cur = 'app_id'
                elif line.lower() in ('token', 'access_token'):
                    cur = 'access_token'
                elif line and cur:
                    cfg.setdefault(cur, line); cur = None
    return cfg


def _creds():
    cfg = None
    app = _user_env('VBEE_APP_ID') or _user_env('VBEE_APPID')
    tok = _user_env('VBEE_ACCESS_TOKEN') or _user_env('VBEE_TOKEN')
    if not app or not tok:
        cfg = _omni_config()
        app = app or cfg.get('app_id', '')
        tok = tok or cfg.get('access_token', '')
    if not app:
        raise RuntimeError('Vbee app id not found (set user env VBEE_APP_ID, or keep OmniVoice_Playground/backend/.env)')
    return app, tok or app


def configured():
    try:
        _creds(); return True
    except RuntimeError:
        return False


def _req(method, url, body=None, timeout=60):
    app, tok = _creds()
    data = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
    r = urllib.request.Request(url, data=data, method=method, headers={
        'Authorization': f'Bearer {tok}', 'app-id': app, 'Content-Type': 'application/json', 'Accept': 'application/json',
        'User-Agent': 'documentary-workflow/0.1'})
    for attempt in range(30):  # a lost poll loses a request already paid for: keep retrying GETs
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                raw = resp.read()
                return json.loads(raw.decode('utf-8', 'replace')) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code == 429 or (e.code >= 500 and method == 'GET'):
                time.sleep(5 + random.uniform(0, 3) + min(attempt, 10)); continue
            raise RuntimeError(f'Vbee HTTP {e.code}: {e.read()[:300].decode("utf-8", "replace")}') from None
        except (TimeoutError, urllib.error.URLError, ConnectionError):
            if method == 'GET' and attempt < 29:
                time.sleep(5 + min(attempt, 10)); continue
            raise
    raise RuntimeError('Vbee: too many retries')


def _download(url, out, timeout=180, tries=5):
    import http.client
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'documentary-workflow/0.1'}), timeout=timeout) as resp:
                Path(out).write_bytes(resp.read())
            return
        except (http.client.IncompleteRead, urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if k == tries - 1:
                raise RuntimeError(f'Vbee download failed after {tries} tries: {e}')
            time.sleep(5 * (k + 1))


def tts(text, voice_code, speed=1.0, out=None, sample_rate=24000, deadline=3600, log=None):
    """One Vbee request (<= MAX_CHARS) -> WAV at `out`. Returns (out, characters billed)."""
    text = (text or '').strip()
    if not text:
        raise RuntimeError('Vbee: empty text')
    if len(text) > MAX_CHARS:
        raise RuntimeError(f'Vbee: {len(text)} chars in one request (max {MAX_CHARS}); split it first')
    body = {'text': text, 'voiceCode': voice_code, 'mode': 'async', 'outputFormat': 'wav', 'bitrate': 128,
            'speed': max(0.25, min(1.9, float(speed or 1.0))), 'sampleRate': int(sample_rate), 'webhookUrl': WEBHOOK}
    data = _req('POST', TTS_URL, body)
    rid = data.get('requestId') or (data.get('result') or {}).get('requestId')
    if not rid:
        raise RuntimeError(f'Vbee gave no requestId: {str(data)[:300]}')
    end = time.time() + deadline
    while time.time() < end:
        time.sleep(3)
        j = _req('GET', f'{REQ_URL}/{urllib.parse.quote(str(rid), safe="")}', timeout=30)
        res = j.get('result') if isinstance(j.get('result'), dict) else {}
        st = str(j.get('status') or res.get('status') or '').upper()
        if st in ('COMPLETED', 'SUCCESS', 'SUCCEEDED', 'DONE'):
            link = j.get('audioLink') or j.get('audio_link') or res.get('audioLink') or res.get('audio_link')
            if not link:
                raise RuntimeError(f'Vbee request {rid} finished without audioLink')
            _download(link, out)
            return out, len(text)
        if st in ('FAILED', 'FAILURE', 'ERROR'):
            raise RuntimeError(f'Vbee request {rid} failed: {str(j)[:300]}')
    raise RuntimeError(f'Vbee request {rid} not finished after {deadline} s')
