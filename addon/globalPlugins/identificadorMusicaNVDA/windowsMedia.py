# Copyright Francisco Figueiredo and Francisco José Piedade.
# SPDX-License-Identifier: GPL-3.0-only
"""Read Windows media-session data using a fixed, local PowerShell command.

No audio capture, network traffic, user-supplied commands, or execution-policy
changes. Windows PowerShell is used for its built-in WinRT projection.
"""
import json
import os
import subprocess
import addonHandler
addonHandler.initTranslation()

# The command is fixed at source level, not constructed from media text.
# Keep it ASCII so Windows PowerShell can receive it without codepage issues.
COMMAND = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$stage = 'initializing'
$diagnostics = @()
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $managerType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
    $propsType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties,Windows.Media.Control,ContentType=WindowsRuntime]
    $null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSession,Windows.Media.Control,ContentType=WindowsRuntime]
    $null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionPlaybackInfo,Windows.Media.Control,ContentType=WindowsRuntime]
    $null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionPlaybackStatus,Windows.Media.Control,ContentType=WindowsRuntime]
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and
        $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } | Select-Object -First 1
    if ($null -eq $asTask) { throw 'WinRT AsTask method not found' }
    function Wait-WinRT($operation, [Type]$resultType) {
        $task = $asTask.MakeGenericMethod($resultType).Invoke($null, [object[]]@($operation))
        if (-not $task.Wait(5000)) { throw 'WinRT operation timed out' }
        $task.GetAwaiter().GetResult()
    }
    $stage = 'request_manager'
    $manager = Wait-WinRT ($managerType::RequestAsync()) $managerType
    if ($null -eq $manager) { throw 'No session manager returned' }

    $stage = 'enumerating_sessions'
    $current = $null
    $enumerationError = $null
    try { $current = $manager.GetCurrentSession() }
    catch { $enumerationError = $_.Exception.Message }
    $sessions = @()
    if ($null -ne $current) { $sessions += $current }
    try {
        foreach ($session in $manager.GetSessions()) {
            if ($null -ne $session -and -not [object]::ReferenceEquals($session, $current)) {
                $sessions += $session
            }
        }
    } catch {
        if ($sessions.Count -eq 0) { throw }
        $enumerationError = $_.Exception.Message
    }

    $playing = 0
    $unknown = $null
    $found = $null
    $stage = 'reading_sessions'
    foreach ($session in $sessions) {
        $row = @{ source = ''; playback = 'Unknown'; title_available = $false }
        try { $row.source = [string]$session.SourceAppUserModelId } catch {}
        try {
            $playbackInfo = $session.GetPlaybackInfo()
            if ($null -ne $playbackInfo) { $row.playback = [string]$playbackInfo.PlaybackStatus }
        } catch { $row.playback_error = $_.Exception.Message }
        if ($row.playback -eq 'Playing') { $playing++ }
        if ($row.playback -in @('Playing', 'Unknown')) {
            try {
                $properties = Wait-WinRT ($session.TryGetMediaPropertiesAsync()) $propsType
                if ($null -ne $properties -and -not [string]::IsNullOrWhiteSpace($properties.Title)) {
                    $row.title_available = $true
                    $candidate = @{
                        status = 'ok'
                        title = [string]$properties.Title
                        artist = [string]$properties.Artist
                        source = $row.source
                        playback = $row.playback
                    }
                    if ($row.playback -eq 'Playing') {
                        $found = $candidate
                    } elseif ($null -eq $unknown -and [object]::ReferenceEquals($session, $current)) {
                        $unknown = $candidate
                    }
                }
            } catch { $row.metadata_error = $_.Exception.Message }
        }
        $diagnostics += $row
        if ($null -ne $found) { break }
    }

    if ($null -ne $found) { $result = $found }
    elseif ($sessions.Count -eq 0) { $result = @{status = 'no_session'} }
    elseif ($playing -gt 0) { $result = @{status = 'no_title'} }
    elseif ($null -ne $unknown) { $result = $unknown }
    elseif (@($diagnostics | Where-Object { $_.playback -eq 'Unknown' }).Count -gt 0) {
        $result = @{status = 'no_title'}
    } else { $result = @{status = 'no_playing'} }
    $result.sessions = @($diagnostics)
    if ($null -ne $enumerationError) { $result.enumeration_error = $enumerationError }
    $result | ConvertTo-Json -Compress -Depth 5
} catch {
    @{status = 'error'; stage = $stage; detail = $_.Exception.Message; sessions = @($diagnostics)} |
        ConvertTo-Json -Compress -Depth 5
    exit 1
}
"""


def powershell_path():
    root = os.environ.get('SystemRoot', r'C:\Windows')
    relative = ('WindowsPowerShell', 'v1.0', 'powershell.exe')
    # A 32-bit NVDA on 64-bit Windows can access native PowerShell via Sysnative.
    native = os.path.join(root, 'Sysnative', *relative)
    if os.path.isfile(native):
        return native
    return os.path.join(root, 'System32', *relative)


def query(report):
    """Populate local diagnostics and return the validated result."""
    exe = powershell_path()
    report['powershell'] = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(exe))))
    try:
        proc = subprocess.run(
            [exe, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', COMMAND],
            capture_output=True, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
    except subprocess.TimeoutExpired as e:
        report['status'] = 'timeout'
        raise RuntimeError(_('O Windows demorou demasiado a responder à consulta de metadados.')) from e
    except OSError as e:
        report.update(status='launch_error', detail=str(e))
        raise RuntimeError(_('Não foi possível iniciar o PowerShell para consultar os metadados.')) from e
    report['returncode'] = proc.returncode
    if proc.stderr:
        report['stderr'] = proc.stderr.decode('utf-8-sig', errors='replace')[:4000]
    try:
        data = json.loads(proc.stdout.decode('utf-8-sig'))
        if not isinstance(data, dict):
            raise ValueError('Expected JSON object')
    except (ValueError, UnicodeError) as e:
        report.update(status='invalid_response', stdout=proc.stdout.decode('utf-8-sig', errors='replace')[:4000])
        raise RuntimeError(_('Não foi possível consultar os metadados do Windows.')) from e
    # Successful song titles and artists are not written to the diagnostic file.
    report.update({k: v for k, v in data.items() if k in ('status', 'stage', 'detail', 'sessions', 'source', 'playback', 'enumeration_error')})
    status = data.get('status')
    if not proc.returncode:
        if status == 'no_session':
            raise RuntimeError(_('Nenhuma sessão multimédia foi encontrada. Confirma que o leitor disponibiliza metadados ao Windows.'))
        if status == 'no_playing':
            raise RuntimeError(_('Existem sessões multimédia, mas nenhuma está em reprodução.'))
        if status == 'no_title':
            raise RuntimeError(_('O leitor multimédia não disponibilizou o título ao Windows.'))
        if status == 'ok' and isinstance(data.get('title'), str) and data['title'].strip():
            return data['title'], data['artist'] if isinstance(data.get('artist'), str) else '', data.get('playback') == 'Playing'
    raise RuntimeError(_('Não foi possível consultar os metadados do Windows.'))
