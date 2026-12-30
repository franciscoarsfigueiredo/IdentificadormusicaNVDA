# Copyright Francisco Figueiredo and Francisco José Piedade.
# SPDX-License-Identifier: GPL-3.0-only
"""Read-only local alternatives to Windows media sessions."""
import ctypes
from ctypes import wintypes
import json
import os
import re
import subprocess
import addonHandler
addonHandler.initTranslation()

from . import windowsMedia, wmpRemote, vlcMedia

# Public Winamp SDK's scalar IPC_ISPLAYING and IPC_GETLISTPOS messages.
# These return integers, unlike IPC_GETPLAYLISTTITLE (an in-process pointer).
WM_WA_IPC = 0x0400
IPC_ISPLAYING = 104
IPC_GETLISTPOS = 125


class PlayerWindows:
    """Only normal window queries and a time-limited, read-only Winamp IPC."""
    def __init__(self):
        self.api = ctypes.WinDLL('user32', use_last_error=True)
        self.api.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
        self.api.FindWindowW.restype = wintypes.HWND
        self.api.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        self.api.GetWindowTextW.restype = ctypes.c_int
        self.api.SendMessageTimeoutW.argtypes = (
            wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
            wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
        )
        self.api.SendMessageTimeoutW.restype = ctypes.c_ssize_t

    def find(self, class_name):
        return self.api.FindWindowW(class_name, None)

    def title(self, hwnd):
        buf = ctypes.create_unicode_buffer(2048)
        n = self.api.GetWindowTextW(hwnd, buf, len(buf))
        # Do not accept potentially truncated or empty captions.
        return buf.value if 0 < n < len(buf) - 1 else ''

    def ipc(self, hwnd, selector):
        result = ctypes.c_size_t()
        delivered = self.api.SendMessageTimeoutW(
            hwnd, WM_WA_IPC, 0, selector, 0x0002, 800, ctypes.byref(result),
        )
        return ctypes.c_ssize_t(result.value).value if delivered else None


def parse_winamp_caption(caption, position=None):
    """Use the player's displayed metadata, not an acoustic identification.

    Default Winamp captions use 'N. Artist - Title - Winamp'. Preserve a
    combined title for custom formats rather than guessing multiple fields.
    """
    match = re.fullmatch(r'(.+?)\s+[-\u2013\u2014]\s+Winamp(?:\s+v?[0-9][\w.]*)?\s*', caption.strip(), re.IGNORECASE)
    if not match:
        return None
    content = match.group(1).strip()
    if position is not None and position >= 0:
        content = re.sub(r'^'+str(position+1)+r'\.\s+', '', content, count=1)
    if not content or content.casefold() == 'winamp':
        return None
    fields = content.split(' - ')
    if len(fields) == 2 and all(x.strip() for x in fields):
        artist, title = (x.strip() for x in fields)
        return title, artist
    return content, ''


def query_winamp(report, windows):
    hwnd = windows.find('Winamp v1.x')
    if not hwnd:
        report['status'] = 'not_running'
        return None
    state = windows.ipc(hwnd, IPC_ISPLAYING)
    report['playback'] = state
    if state != 1:
        report['status'] = 'not_playing' if state is not None else 'ipc_failed'
        return None
    position = windows.ipc(hwnd, IPC_GETLISTPOS)
    caption = windows.title(hwnd)
    after = windows.ipc(hwnd, IPC_GETLISTPOS)
    if windows.ipc(hwnd, IPC_ISPLAYING) != 1 or position != after:
        report['status'] = 'changed'
        return None
    data = parse_winamp_caption(caption, position)
    if not data:
        report['status'] = 'no_title'
        return None
    report.update(status='ok', method='window_caption')
    return data


def wmp_powershell_path():
    # WMP Legacy normally uses its 32-bit control. Prefer the corresponding
    # Windows PowerShell on x64, while supporting 32-bit Windows as well.
    root = os.environ.get('SystemRoot', r'C:\Windows')
    path = os.path.join(root, 'SysWOW64', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    return path if os.path.isfile(path) else windowsMedia.powershell_path()


def query_wmp(report, windows):
    if not windows.find('WMPlayerApp'):
        report['status'] = 'not_running'
        return None
    exe = wmp_powershell_path()
    report['powershell'] = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(exe))))
    try:
        proc = subprocess.run(
            [exe, '-NoLogo', '-NoProfile', '-NonInteractive', '-STA', '-Command', wmpRemote.COMMAND],
            capture_output=True, timeout=18, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
    except subprocess.TimeoutExpired:
        report['status'] = 'timeout'
        return None
    except OSError as e:
        report.update(status='launch_error', detail=str(e))
        return None
    report['returncode'] = proc.returncode
    if proc.stderr:
        report['stderr'] = proc.stderr.decode('utf-8-sig', errors='replace')[:4000]
    try:
        data = json.loads(proc.stdout.decode('utf-8-sig'))
        if not isinstance(data, dict):
            raise ValueError('Expected JSON object')
    except (ValueError, UnicodeError):
        report['status'] = 'invalid_response'
        return None
    # Never record the successful song metadata in the diagnostics.
    report.update({k:v for k,v in data.items() if k in ('status','stage','detail','playback','cleanup_error')})
    if not proc.returncode and data.get('status') == 'ok' and data.get('playback') == 3:
        title = data.get('title')
        if isinstance(title, str) and title.strip():
            artist = data.get('artist')
            return title, artist if isinstance(artist, str) else ''
    return None


def query(report):
    """First prefer a playing Windows session, then local legacy players.

    A provisional result from a Windows session whose playback status could
    not be confirmed is used only if neither legacy player is playing.
    """
    attempts = report.setdefault('attempts', {})
    windows_report = attempts['windows'] = {}
    unknown = None
    first_error = None
    try:
        title, artist, playing = windowsMedia.query(windows_report)
        if playing:
            report.update(status='ok', source='windows')
            return title, artist, True, 'windows'
        unknown = (title, artist, False, 'windows')
    except Exception as e:
        first_error = str(e)
        windows_report['error'] = first_error

    try:
        windows = PlayerWindows()
    except Exception as e:
        attempts['legacy'] = {'status':'error','detail':str(e)}
    else:
        for name, lookup in (('winamp', query_winamp), ('wmp', query_wmp)):
            attempt = attempts[name] = {}
            try:
                result = lookup(attempt, windows)
                if result:
                    report.update(status='ok', source=name)
                    return result[0], result[1], True, name
            except Exception as e:
                attempt.update(status='error', detail=str(e))
    vlc_report = attempts['vlc'] = {}
    unknown_vlc = None
    try:
        vlc_result = vlcMedia.query(vlc_report)
        if vlc_result:
            title, artist, playing = vlc_result
            if playing:
                report.update(status='ok', source='vlc')
                return title, artist, True, 'vlc'
            unknown_vlc = (title, artist, False, 'vlc')
    except Exception as e:
        vlc_report.update(status='error', detail=str(e))
    if unknown or unknown_vlc:
        result = unknown or unknown_vlc
        report.update(status='ok', source=result[3], playback='Unknown')
        return result
    report['status'] = 'no_match'
    if any(attempt.get('status') not in ('not_running','not_playing')
           for key, attempt in attempts.items() if key != 'windows'):
        raise RuntimeError(_('Não foi possível obter metadados dos leitores multimédia. Consulta o diagnóstico.'))
    raise RuntimeError(first_error or _('Não foi possível consultar os metadados do Windows.'))
