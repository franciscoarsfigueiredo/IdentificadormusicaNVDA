# Copyright Francisco Figueiredo and Francisco José Piedade.
# SPDX-License-Identifier: GPL-3.0-only
"""Isolated Windows Media Player Legacy COM metadata probe.

The public Windows Media Player SDK documents the remote embedding protocol:
https://learn.microsoft.com/windows/win32/wmp/remoting-the-windows-media-player-control
The following minimal OLE client site is original source. No private memory,
external executable, player control commands or network requests are used.
The Windows PowerShell child owns the COM connection and its lifetime.
"""

# PowerShell's built-in Add-Type compiles this fixed source on demand. No
# dynamically supplied code, embedded binaries, or execution-policy overrides.
COMMAND = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$stage = 'checking_player'
$probe = $null
$player = $null
$media = $null
$result = @{status = 'error'}
try {
    # Never instantiate a remote control if the classic player is not running.
    $existing = @(Get-Process -Name wmplayer -ErrorAction SilentlyContinue)
    if ($existing.Count -eq 0) {
        $result = @{status = 'not_running'}
    } else {
        $stage = 'loading_remote_site'
        Add-Type -Language CSharp -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

namespace MusicIdentifierNvda {
    [ComVisible(true), Guid("00000118-0000-0000-C000-000000000046"),
        InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IOleClientSite {
        [PreserveSig] int SaveObject();
        [PreserveSig] int GetMoniker(uint assign, uint which, out IntPtr moniker);
        [PreserveSig] int GetContainer(out IntPtr container);
        [PreserveSig] int ShowObject();
        [PreserveSig] int OnShowWindow([MarshalAs(UnmanagedType.Bool)] bool show);
        [PreserveSig] int RequestNewObjectLayout();
    }

    // Only the first IOleObject method is used. IUnknown occupies slots 0-2.
    [ComImport, Guid("00000112-0000-0000-C000-000000000046"),
        InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IOleObjectSite {
        [PreserveSig] int SetClientSite(
            [MarshalAs(UnmanagedType.Interface)] IOleClientSite site);
    }

    [ComVisible(true), Guid("6D5140C1-7436-11CE-8034-00AA006009FA"),
        InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IRemoteServiceProvider {
        [PreserveSig] int QueryService(ref Guid service, ref Guid iid, out IntPtr ptr);
    }

    [ComVisible(true), Guid("CBB92747-741F-44FE-AB5B-F1A48F3B2A59"),
        InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IWmpRemoteMediaServices {
        [PreserveSig] int GetServiceType([MarshalAs(UnmanagedType.BStr)] out string type);
        [PreserveSig] int GetApplicationName([MarshalAs(UnmanagedType.BStr)] out string name);
        [PreserveSig] int GetScriptableObject(
            [MarshalAs(UnmanagedType.BStr)] out string name, out IntPtr dispatch);
        [PreserveSig] int GetCustomUIMode([MarshalAs(UnmanagedType.BStr)] out string file);
    }

    [ComVisible(true), ClassInterface(ClassInterfaceType.None)]
    public sealed class RemoteSite : IOleClientSite, IRemoteServiceProvider, IWmpRemoteMediaServices {
        const int E_NOTIMPL = unchecked((int)0x80004001);
        const int E_NOINTERFACE = unchecked((int)0x80004002);
        static readonly Guid RemoteServices = typeof(IWmpRemoteMediaServices).GUID;
        static readonly Guid Unknown = new Guid("00000000-0000-0000-C000-000000000046");

        public int QueryService(ref Guid service, ref Guid iid, out IntPtr ptr) {
            ptr = IntPtr.Zero;
            // WMP requests this interface via IServiceProvider; no other services.
            if (iid == RemoteServices)
                ptr = Marshal.GetComInterfaceForObject(this, typeof(IWmpRemoteMediaServices));
            else if (service == RemoteServices && iid == Unknown)
                ptr = Marshal.GetIUnknownForObject(this);
            else return E_NOINTERFACE;
            return 0;
        }
        public int GetServiceType(out string type) { type = "Remote"; return 0; }
        public int GetApplicationName(out string name) { name = "Identificador de Musica NVDA"; return 0; }
        public int GetScriptableObject(out string name, out IntPtr dispatch) {
            name = null; dispatch = IntPtr.Zero; return E_NOTIMPL;
        }
        public int GetCustomUIMode(out string file) { file = null; return E_NOTIMPL; }
        public int SaveObject() { return E_NOTIMPL; }
        public int GetMoniker(uint assign, uint which, out IntPtr moniker) {
            moniker = IntPtr.Zero; return E_NOTIMPL;
        }
        public int GetContainer(out IntPtr container) {
            container = IntPtr.Zero; return E_NOINTERFACE;
        }
        public int ShowObject() { return 0; }
        public int OnShowWindow(bool show) { return 0; }
        public int RequestNewObjectLayout() { return E_NOTIMPL; }
    }

    public sealed class RemoteProbe : IDisposable {
        private object instance;
        private IOleObjectSite ole;
        private RemoteSite site;
        private bool oleInitialized;
        [DllImport("ole32.dll")]
        private static extern int OleInitialize(IntPtr reserved);
        [DllImport("ole32.dll")]
        private static extern void OleUninitialize();
        public object Player { get { return instance; } }
        public RemoteProbe() {
            try {
                Marshal.ThrowExceptionForHR(OleInitialize(IntPtr.Zero));
                oleInitialized = true;
                Type type = Type.GetTypeFromProgID("WMPlayer.OCX", true);
                instance = Activator.CreateInstance(type);
                ole = (IOleObjectSite)instance;
                site = new RemoteSite();
                Marshal.ThrowExceptionForHR(ole.SetClientSite(site));
            } catch {
                Dispose();
                throw;
            }
        }
        public void Dispose() {
            try {
                if (ole != null) Marshal.ThrowExceptionForHR(ole.SetClientSite(null));
            } finally {
                ole = null;
                try {
                    if (instance != null && Marshal.IsComObject(instance))
                        Marshal.FinalReleaseComObject(instance);
                } finally {
                    instance = null;
                    site = null;
                    if (oleInitialized) {
                        oleInitialized = false;
                        OleUninitialize();
                    }
                }
            }
        }
    }
}
'@
        $stage = 'connecting'
        $probe = New-Object MusicIdentifierNvda.RemoteProbe
        $player = $probe.Player
        # A non-remote control represents a different player: never accept it.
        if (-not [bool]$player.isRemote) {
            $result = @{status = 'not_remote'}
        } else {
            $stage = 'reading_playback'
            $state = [int]$player.playState
            if ($state -ne 3) {
                $result = @{status = 'not_playing'; playback = $state}
            } else {
                $stage = 'reading_metadata'
                $media = $player.currentMedia
                $title = ''
                $artist = ''
                if ($null -ne $media) {
                    try { $title = [string]$media.getItemInfo('Title') } catch {}
                    if ([string]::IsNullOrWhiteSpace($title)) { $title = [string]$media.name }
                    try { $artist = [string]$media.getItemInfo('Author') } catch {}
                }
                if ([string]::IsNullOrWhiteSpace($title)) {
                    $result = @{status = 'no_title'; playback = $state}
                } elseif ([int]$player.playState -ne 3) {
                    $result = @{status = 'changed'}
                } else {
                    $result = @{status = 'ok'; title = $title; artist = $artist; playback = $state}
                }
            }
        }
    }
} catch {
    $result = @{status = 'error'; stage = $stage; detail = $_.Exception.Message}
} finally {
    # Release the item and detach only the temporary client site. Never stop,
    # pause or close the user's player.
    if ($null -ne $media) {
        try {
            if ([Runtime.InteropServices.Marshal]::IsComObject($media)) {
                $null = [Runtime.InteropServices.Marshal]::FinalReleaseComObject($media)
            }
        } catch { $result.cleanup_error = $_.Exception.Message }
    }
    $media = $null
    $player = $null
    if ($null -ne $probe) {
        try { $probe.Dispose() } catch { $result.cleanup_error = $_.Exception.Message }
    }
}
$result | ConvertTo-Json -Compress -Depth 3
if ($result.status -eq 'error') { exit 1 }
"""
