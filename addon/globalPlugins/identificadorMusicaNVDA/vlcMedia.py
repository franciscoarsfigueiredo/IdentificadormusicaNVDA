# Copyright Francisco Figueiredo and Francisco José Piedade.
# SPDX-License-Identifier: GPL-3.0-only
"""Read the displayed track and playback controls of an existing VLC window.

VLC 3.x's Qt interface uses the current input description in the window title
and changes the play button tooltip when playing. See the upstream VLC 3.0.x
Qt main_interface.cpp, input_manager.cpp and controller_widget.cpp.
No media files are opened and no player controls are invoked. This probe uses
only Windows process/window properties and read-only UI Automation.
"""
import json
import subprocess
import unicodedata

from . import windowsMedia

# A separate process limits the time spent waiting for an accessibility
# provider. The first JSON line supplies a caption-only fallback if UIA stalls.
COMMAND = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
try {
    $ownSession = (Get-Process -Id $PID).SessionId
    $players = @(Get-Process -Name vlc -ErrorAction SilentlyContinue |
        Where-Object { $_.SessionId -eq $ownSession } | Select-Object -First 8)
    if ($players.Count -eq 0) {
        @{status='not_running'} | ConvertTo-Json -Compress
        exit 0
    }
    $windows = @()
    $captions = @()
    foreach ($player in $players) {
        try {
            $player.Refresh()
            $caption = [string]$player.MainWindowTitle
            $handle = $player.MainWindowHandle
            if ($handle -ne [IntPtr]::Zero -and -not [string]::IsNullOrWhiteSpace($caption)) {
                $windows += @{process=$player; caption=$caption; handle=$handle}
                $captions += @{id=$player.Id; caption=$caption}
            }
        } catch {}
    }
    if ($captions.Count -eq 0) {
        @{status='no_window'} | ConvertTo-Json -Compress
        exit 0
    }
    @{status='captions'; players=@($captions)} | ConvertTo-Json -Compress -Depth 4
    $uiaError = $null
    try {
        Add-Type -AssemblyName UIAutomationClient
        Add-Type -AssemblyName UIAutomationTypes
        $buttonCondition = [System.Windows.Automation.PropertyCondition]::new(
            [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
            [System.Windows.Automation.ControlType]::Button)
    } catch { $uiaError = $_.Exception.Message }
    $results = @()
    foreach ($window in $windows) {
        $row = @{id=$window.process.Id; caption=$window.caption; labels=@(); changed=$false}
        if ($null -ne $uiaError) {
            $row.accessibility_error = $uiaError
        } else {
            try {
                $root = [System.Windows.Automation.AutomationElement]::FromHandle($window.handle)
                $buttons = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $buttonCondition)
                for ($i=0; $i -lt [Math]::Min($buttons.Count, 100); $i++) {
                    $button = $buttons[$i]
                    try {
                        $name = [string]$button.Current.Name
                        if ($name.Length -gt 0 -and $name.Length -le 240) { $row.labels += $name }
                    } catch {}
                    try {
                        $helpText = [string]$button.Current.HelpText
                        if ($helpText.Length -gt 0 -and $helpText.Length -le 240) { $row.labels += $helpText }
                    } catch {}
                }
            } catch { $row.accessibility_error = $_.Exception.Message }
        }
        try {
            $window.process.Refresh()
            if ($window.process.MainWindowTitle -ne $window.caption -or
                $window.process.MainWindowHandle -ne $window.handle) { $row.changed = $true }
        } catch { $row.changed = $true }
        $results += $row
    }
    @{status='complete'; players=@($results)} | ConvertTo-Json -Compress -Depth 5
} catch {
    @{status='error'; detail=$_.Exception.Message} | ConvertTo-Json -Compress
    exit 1
}
"""

# VLC's default player caption uses a description ("now playing", or
# artist - title) followed by the localized application name containing VLC.
def parse_caption(caption):
    if not isinstance(caption, str):
        return None
    content, sep, suffix = caption.strip().rpartition(' - ')
    if not sep or not content.strip() or len(suffix) > 80 or 'vlc' not in suffix.casefold():
        return None
    content = content.strip()
    if content.casefold() in ('vlc', 'vlc media player'):
        return None
    fields = content.split(' - ')
    if len(fields) == 2 and all(x.strip() for x in fields):
        artist, title = (x.strip() for x in fields)
        return title, artist
    return content, ''


# Common VLC 3.x action labels. Use only explicit button labels, never infer
# state from a nonempty window title. Other languages remain unconfirmed.
PAUSE_ACTIONS = {
    'pause the playback', 'pause', 'pausar a reprodução', 'pausar',
    'pausar reproducción', 'pausa', 'mettre la lecture en pause',
    'wiedergabe pausieren', 'sospendi la riproduzione', 'het afspelen pauzeren',
    'pauzeren', 'wstrzymaj odtwarzanie', 'wstrzymaj', 'пауза',
    '再生の一時停止', '一時停止', '暂停回放', '暂停',
}
PLAY_ACTIONS = {
    'play', 'reproduzir', 'reproducir', 'lire', 'wiedergabe', 'riproduci',
    'afspelen', 'odtwarzaj', 'воспроизвести', '再生', '播放',
}


def playback_state(labels):
    names = set()
    for label in labels:
        if isinstance(label, str):
            # VLC's Play tooltip includes a second line about the playlist.
            first_line = label.splitlines()[0] if label.splitlines() else ''
            names.add(' '.join(unicodedata.normalize('NFKC', first_line).casefold().split()))
    has_pause = bool(names & PAUSE_ACTIONS)
    has_play = bool(names & PLAY_ACTIONS)
    if has_pause and not has_play:
        return 'Playing'
    if has_play and not has_pause:
        return 'NotPlaying'
    return 'Unknown'


def parse_output(output):
    """Parse complete JSON lines, keeping the latest full result and snapshot."""
    snapshot = complete = error = status = None
    for line in (output or b'').decode('utf-8-sig', errors='replace').splitlines():
        try:
            data = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        status = data.get('status')
        if status == 'captions':
            snapshot = data
        elif status == 'complete':
            complete = data
        elif status == 'error':
            error = data.get('detail')
    return complete, snapshot, status, error


def query(report):
    """Return (title, artist, confirmed_playing) or None.

    Titles and button names stay in memory, not in the diagnostic file.
    """
    interrupted = False
    try:
        proc = subprocess.run(
            [windowsMedia.powershell_path(), '-NoLogo', '-NoProfile', '-NonInteractive',
             '-MTA', '-Command', COMMAND],
            capture_output=True, timeout=12, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        output = proc.stdout
        report['returncode'] = proc.returncode
        interrupted = bool(proc.returncode)
        if proc.stderr:
            report['stderr'] = proc.stderr.decode('utf-8-sig', errors='replace')[:2000]
    except subprocess.TimeoutExpired as e:
        interrupted = True
        report['probe_timeout'] = True
        output = e.stdout or b''
    except OSError as e:
        report.update(status='launch_error', detail=str(e))
        return None
    complete, snapshot, status, error = parse_output(output)
    if error:
        report['detail'] = error
    source = complete or snapshot
    if not source:
        report['status'] = 'timeout' if report.get('probe_timeout') else (status or 'invalid_response')
        return None
    rows = source.get('players')
    if not isinstance(rows, list):
        report['status'] = 'invalid_response'
        return None
    confirmed, provisional = [], []
    diagnostics = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        entry = {'title_available':False, 'playback':'Unknown'}
        if row.get('changed'):
            entry['status'] = 'changed'
            diagnostics.append(entry)
            continue
        result = parse_caption(row.get('caption'))
        entry['title_available'] = bool(result)
        if row.get('accessibility_error'):
            entry['accessibility_error'] = str(row['accessibility_error'])[:1000]
        labels = row.get('labels', [])
        state = playback_state(labels if isinstance(labels, list) else []) if complete and not interrupted else 'Unknown'
        entry['playback'] = state
        diagnostics.append(entry)
        if not result or state == 'NotPlaying':
            continue
        candidate = (*result, state == 'Playing')
        (confirmed if state == 'Playing' else provisional).append(candidate)
    report['players'] = diagnostics
    if confirmed:
        report.update(status='ok', method='window_caption_and_accessibility')
        return confirmed[0]
    # Do not choose arbitrarily between several unconfirmed VLC windows.
    if len(provisional) == 1:
        report.update(status='unconfirmed', method='window_caption')
        return provisional[0]
    if provisional:
        report['status'] = 'ambiguous'
    elif any(row.get('playback') == 'NotPlaying' for row in diagnostics):
        report['status'] = 'not_playing'
    elif any(row.get('status') == 'changed' for row in diagnostics):
        report['status'] = 'changed'
    else:
        report['status'] = 'no_title'
    return None
