"""Offline regression tests. No real credentials, uploads or NVDA installation."""
from pathlib import Path
import builtins
import gettext
import importlib
import json
import sys
import tempfile
import types
import unittest
from unittest.mock import patch, Mock
import wave
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"addon"/"globalPlugins"))
import build

# Provide minimal NVDA bindings so pure logic can run outside Windows.
# Actual WASAPI, wx GUI and keyboard integration require NVDA on Windows.
for name in ("globalPluginHandler","scriptHandler","ui","tones","gui","wx","config","globalVars","core","addonHandler"):
    sys.modules[name]=types.ModuleType(name)
sys.modules["globalPluginHandler"].GlobalPlugin=object
sys.modules["scriptHandler"].script=lambda **kwargs: lambda f:f
sys.modules["addonHandler"].initTranslation=lambda:None
sys.modules["wx"].CallAfter=lambda *args:None
builtins._=lambda s:s
plugin=importlib.import_module("identificadorMusicaNVDA")
services=plugin.services17

class RecognitionTests(unittest.TestCase):
    def test_selected_services(self):
        self.assertEqual(plugin.AUDIO_SERVICES,("AudD","ACRCloud"))
        self.assertEqual(plugin.selected_audio_service({"service":"unexpected"}),"AudD")
        self.assertEqual(plugin.selected_audio_service({}, "ACRCloud"), "ACRCloud")
        self.assertFalse(plugin.audio_service_configured("AudD",{}))
        self.assertTrue(plugin.audio_service_configured("AudD",{"audd":"test"}))
        self.assertFalse(plugin.audio_service_configured("ACRCloud",{"acr_key":"x"}))

    def test_paid_fallback_opt_in(self):
        configured={"audd":"token","acr_host":"example.acrcloud.com","acr_key":"key","acr_secret":"secret"}
        self.assertEqual(plugin.audio_search_order("AudD",True,configured),["AudD"])
        self.assertEqual(plugin.audio_search_order("AudD",False,{**configured,"auto_ACRCloud":True}),["AudD"])
        self.assertEqual(plugin.audio_search_order("AudD",True,{**configured,"auto_ACRCloud":True}),["AudD","ACRCloud"])
        self.assertEqual(plugin.audio_search_order("AudD",True,{"auto_ACRCloud":True}),["AudD"])
        with self.assertRaises(ValueError): plugin.audio_search_order("unexpected",True,configured)

    def test_acoustid_rank_and_redaction(self):
        data={"results":[{"score":0.95,"recordings":[{"title":"Test song","duration":120,"artists":[{"name":"Test artist"}]},{"title":"Test song","duration":120,"artists":[{"name":"Test artist"}]}]}]}
        self.assertEqual(services.rank(data,120),[(0.95,"Test song","Test artist")])
        self.assertEqual(services.redactReport({"v":["token","abc"]},{"audd":"token"}),{"v":["[oculta]","abc"]})

    def test_audd_and_acrcloud_with_mocked_network(self):
        with tempfile.TemporaryDirectory() as td:
            sample=Path(td)/"audio.wav"
            with wave.open(str(sample),"wb") as w:
                w.setparams((1,2,8000,0,"NONE","not compressed"))
                w.writeframes(b"\x00\x00"*8000*12)
            with patch.object(services,"multipart",return_value={"status":"success","result":{"title":"Test song","artist":"Test artist"}}) as send:
                result=services.lookup("AudD",str(sample),{"audd":"test"},{})
                self.assertEqual(result,[(None,"Test song","Test artist")])
                self.assertEqual(send.call_args.args[0],"https://api.audd.io/")
                from io import BytesIO
                with wave.open(BytesIO(send.call_args.args[3]),"rb") as audio:
                    self.assertEqual(audio.getnframes(),80000)
            cfg={"acr_host":"identify-eu-west-1.acrcloud.com","acr_key":"test-key","acr_secret":"test-secret"}
            with patch.object(services,"multipart",return_value={"status":{"code":0},"metadata":{"music":[{"title":"Example","artists":[{"name":"Artist"}]}]}}) as send:
                self.assertEqual(services.lookup("ACRCloud",str(sample),cfg,{}),[(None,"Example","Artist")])
                self.assertEqual(send.call_args.args[0],"https://identify-eu-west-1.acrcloud.com/v1/identify")
                self.assertTrue(send.call_args.args[1]["signature"])
            with patch.object(services,"multipart") as send:
                with self.assertRaises(ValueError): services.lookup("unknown",str(sample),cfg,{})
                with self.assertRaises(RuntimeError): services.lookup("ACRCloud",str(sample),{**cfg,"acr_host":"bad.example.com"}, {})
                send.assert_not_called()

    def test_acoustid_file_lookup_mocked(self):
        p=object.__new__(plugin.GlobalPlugin)
        p.runExternal=Mock(return_value=types.SimpleNamespace(returncode=0,stdout=b'{"duration":180,"fingerprint":"test-fingerprint"}'))
        response=Mock()
        response.__enter__=Mock(return_value=response)
        response.__exit__=Mock(return_value=False)
        response.status=200
        response.read.return_value=json.dumps({"status":"ok","results":[{"score":1,"recordings":[{"title":"Example","duration":180,"artists":[]}]}]}).encode()
        with patch.object(plugin.urllib.request,"urlopen",return_value=response) as urlopen:
            self.assertEqual(p.lookup("AcoustID","app","fpcalc.exe","track.mp3",{},{"user":"user"}),[(1,"Example","")])
            request=urlopen.call_args.args[0]
            self.assertEqual(request.full_url,"https://api.acoustid.org/v2/lookup")
            self.assertIn(b"duration=180",request.data)

class WindowsMetadataTests(unittest.TestCase):
    def result(self, data, returncode=0, stderr=b''):
        return types.SimpleNamespace(
            stdout=json.dumps(data, ensure_ascii=False).encode('utf-8'),
            stderr=stderr, returncode=returncode)

    def test_playing_metadata(self):
        media=plugin.windowsMedia
        report={}
        with patch.object(media.subprocess, 'run', return_value=self.result(
            {'status':'ok','title':'Canção','artist':'Intérprete','playback':'Playing','sessions':[]}
        )) as run:
            self.assertEqual(media.query(report), ('Canção','Intérprete',True))
            args=run.call_args.args[0]
            self.assertIn('-Command',args)
            self.assertNotIn('-ExecutionPolicy',args)
            self.assertNotIn('title', report)
            self.assertEqual(report['playback'],'Playing')
            self.assertIn('GetSessions()',media.COMMAND)
            self.assertIn('GetCurrentSession()',media.COMMAND)
            media.COMMAND.encode('ascii')

    def test_unconfirmed_playback(self):
        media=plugin.windowsMedia
        with patch.object(media.subprocess,'run',return_value=self.result({'status':'ok','title':'Test','playback':'Unknown'})):
            self.assertEqual(media.query({}),('Test','',False))

    def test_distinct_no_match_messages(self):
        media=plugin.windowsMedia
        for status, message in (
            ('no_session','Nenhuma sessão'),
            ('no_playing','nenhuma está em reprodução'),
            ('no_title','não disponibilizou o título'),
        ):
            report={}
            with self.subTest(status=status), patch.object(media.subprocess,'run',return_value=self.result({'status':status,'sessions':[]})):
                with self.assertRaisesRegex(RuntimeError,message):
                    media.query(report)
                self.assertEqual(report['status'],status)

    def test_winrt_error_detail(self):
        media=plugin.windowsMedia
        report={}
        with patch.object(media.subprocess,'run',return_value=self.result(
            {'status':'error','stage':'request_manager','detail':'Example WinRT error'},returncode=1)):
            with self.assertRaisesRegex(RuntimeError,'Não foi possível consultar'):
                media.query(report)
        self.assertEqual(report['stage'],'request_manager')
        self.assertEqual(report['detail'],'Example WinRT error')

    def test_invalid_response_and_stderr(self):
        media=plugin.windowsMedia
        report={}
        with patch.object(media.subprocess,'run',return_value=types.SimpleNamespace(
            stdout=b'',stderr=b'Example PowerShell failure',returncode=1)):
            with self.assertRaises(RuntimeError): media.query(report)
        self.assertEqual(report['status'],'invalid_response')
        self.assertEqual(report['stderr'],'Example PowerShell failure')

    def test_launch_failure_and_timeout(self):
        media=plugin.windowsMedia
        for exc,status in ((OSError('example'),'launch_error'),
                           (media.subprocess.TimeoutExpired('example',30),'timeout')):
            report={}
            with self.subTest(status=status), patch.object(media.subprocess,'run',side_effect=exc):
                with self.assertRaises(RuntimeError): media.query(report)
                self.assertEqual(report['status'],status)

    def test_native_powershell_preferred(self):
        media=plugin.windowsMedia
        with patch.object(media.os.path,'isfile',return_value=True):
            self.assertIn('Sysnative',media.powershell_path())
        with patch.object(media.os.path,'isfile',return_value=False):
            self.assertIn('System32',media.powershell_path())

class LegacyMetadataTests(unittest.TestCase):
    def setUp(self):
        self.legacy=plugin.legacyMedia

    def winamp(self, caption="2. Artista - Canção - Winamp", playback=1, position=1):
        windows=Mock()
        windows.find.return_value=123
        windows.title.return_value=caption
        windows.ipc.side_effect=lambda hwnd,selector: playback if selector==self.legacy.IPC_ISPLAYING else position
        return windows

    def test_winamp_caption_and_state(self):
        windows=self.winamp()
        report={}
        self.assertEqual(self.legacy.query_winamp(report,windows),("Canção","Artista"))
        self.assertEqual(report,{'playback':1,'status':'ok','method':'window_caption'})
        self.assertNotIn("Canção",json.dumps(report))
        self.assertEqual(windows.find.call_args.args,('Winamp v1.x',))
        self.assertEqual({a.args[1] for a in windows.ipc.call_args_list},{104,125})

    def test_winamp_custom_title_without_artist(self):
        parse=self.legacy.parse_winamp_caption
        self.assertEqual(parse('7. A - B - C - Winamp',6),('A - B - C',''))
        self.assertEqual(parse('3. Canção - Winamp',2),('Canção',''))
        self.assertEqual(parse('Canção - Winamp 5.9.1'),('Canção',''))
        self.assertIsNone(parse('Winamp'))
        self.assertIsNone(parse('Preferences'))
        self.assertIsNone(parse(''))

    def test_winamp_paused_and_changed(self):
        for state in (0,3,None):
            windows=self.winamp(playback=state)
            report={}
            self.assertIsNone(self.legacy.query_winamp(report,windows))
            windows.title.assert_not_called()
        windows=self.winamp()
        windows.ipc.side_effect=[1,1,2,1]
        report={}
        self.assertIsNone(self.legacy.query_winamp(report,windows))
        self.assertEqual(report['status'],'changed')

    def test_winamp_absent(self):
        windows=self.winamp()
        windows.find.return_value=0
        report={}
        self.assertIsNone(self.legacy.query_winamp(report,windows))
        self.assertEqual(report['status'],'not_running')
        windows.ipc.assert_not_called()

    def wmp_result(self, data, returncode=0):
        return types.SimpleNamespace(
          stdout=json.dumps(data,ensure_ascii=False).encode('utf-8'),stderr=b'',returncode=returncode)

    def test_wmp_no_process_no_probe(self):
        windows=Mock(); windows.find.return_value=0
        report={}
        with patch.object(self.legacy.subprocess,'run') as run:
            self.assertIsNone(self.legacy.query_wmp(report,windows))
            run.assert_not_called()
        self.assertEqual(report['status'],'not_running')

    def test_wmp_remote_result(self):
        windows=Mock(); windows.find.return_value=100
        report={}
        with patch.object(self.legacy.subprocess,'run',return_value=self.wmp_result(
          {'status':'ok','playback':3,'title':'Canção','artist':'Artista'})) as run:
            self.assertEqual(self.legacy.query_wmp(report,windows),('Canção','Artista'))
            self.assertIn('-STA',run.call_args.args[0])
            self.assertNotIn('-ExecutionPolicy',run.call_args.args[0])
            self.assertIn('if (-not [bool]$player.isRemote)',run.call_args.args[0][-1])
            self.assertIn('SetClientSite(null)',run.call_args.args[0][-1])
            self.assertEqual(run.call_args.kwargs['timeout'],18)
        self.assertEqual(report['status'],'ok')
        self.assertNotIn('title',report)

    def test_wmp_errors_and_no_playback(self):
        windows=Mock(); windows.find.return_value=100
        for data,code in (({'status':'not_remote'},0),
                          ({'status':'not_playing','playback':2},0),
                          ({'status':'error','stage':'connecting','detail':'Example'},1),
                          ({'status':'ok','playback':2,'title':'Wrong'},0)):
            report={}
            with self.subTest(data=data),patch.object(self.legacy.subprocess,'run',return_value=self.wmp_result(data,code)):
                self.assertIsNone(self.legacy.query_wmp(report,windows))
            self.assertEqual(report['status'],data['status'])
        report={}
        with patch.object(self.legacy.subprocess,'run',side_effect=self.legacy.subprocess.TimeoutExpired('example',18)):
            self.assertIsNone(self.legacy.query_wmp(report,windows))
            self.assertEqual(report['status'],'timeout')

    def test_prefer_windows_playing(self):
        report={}
        with patch.object(self.legacy.windowsMedia,'query',return_value=('Title','Artist',True)),patch.object(self.legacy,'PlayerWindows') as windows:
            self.assertEqual(self.legacy.query(report),('Title','Artist',True,'windows'))
            windows.assert_not_called()
        self.assertEqual(report['source'],'windows')

    def test_fallback_winamp_then_wmp(self):
        for winamp,wmp,expected in [(('Winamp track','Artist'),None,'winamp'),(None,('WMP track','Artist'),'wmp')]:
            report={}
            with self.subTest(expected=expected),patch.object(self.legacy.windowsMedia,'query',side_effect=RuntimeError('No session')),patch.object(self.legacy,'PlayerWindows'),patch.object(self.legacy,'query_winamp',return_value=winamp),patch.object(self.legacy,'query_wmp',return_value=wmp) as query_wmp:
                self.assertEqual(self.legacy.query(report)[3],expected)
                if expected=='winamp': query_wmp.assert_not_called()
            self.assertEqual(report['source'],expected)
            self.assertIn('error',report['attempts']['windows'])

    def test_unconfirmed_windows_fallback(self):
        with patch.object(self.legacy.windowsMedia,'query',return_value=('Provisional','Artist',False)),patch.object(self.legacy,'PlayerWindows'),patch.object(self.legacy,'query_winamp',return_value=None),patch.object(self.legacy,'query_wmp',return_value=None),patch.object(self.legacy.vlcMedia,'query',return_value=None):
            self.assertEqual(self.legacy.query({}),('Provisional','Artist',False,'windows'))

class VLCMetadataTests(unittest.TestCase):
    def setUp(self):
        self.legacy=plugin.legacyMedia
        self.vlc=self.legacy.vlcMedia

    def output(self,*data):
        return ("\n".join(json.dumps(obj,ensure_ascii=False) for obj in data)+"\n").encode('utf-8')

    def result(self,*data):
        return types.SimpleNamespace(stdout=self.output(*data),stderr=b'',returncode=0)

    def test_caption_format_and_localization(self):
        self.assertEqual(self.vlc.parse_caption('Artista - Canção - VLC media player'),('Canção','Artista'))
        self.assertEqual(self.vlc.parse_caption('Faixa - Reprodutor de Mídias VLC'),('Faixa',''))
        self.assertEqual(self.vlc.parse_caption('A - B - C - Lecteur multimédia VLC'),('A - B - C',''))
        self.assertIsNone(self.vlc.parse_caption('VLC media player'))
        self.assertIsNone(self.vlc.parse_caption('Media information'))
        self.assertIsNone(self.vlc.parse_caption('Artist - Title - Winamp'))

    def test_accessibility_playback_state(self):
        for names in (['Pause the playback'],['Pausar a reprodução'],['Mettre la lecture en pause'],['Pause']):
            self.assertEqual(self.vlc.playback_state(names),'Playing')
        for names in (['Play\nIf the playlist is empty, open a medium'],['Reproduzir'],['Wiedergabe']):
            self.assertEqual(self.vlc.playback_state(names),'NotPlaying')
        for names in ([],['Volume','Next'],['Play','Pause']):
            self.assertEqual(self.vlc.playback_state(names),'Unknown')

    def test_vlc_playing(self):
        report={}
        row={'caption':'Artista - Canção - VLC media player','labels':['Pausar a reprodução']}
        with patch.object(self.vlc.subprocess,'run',return_value=self.result(
            {'status':'captions','players':[{'caption':row['caption']}]},
            {'status':'complete','players':[row]})) as run:
            self.assertEqual(self.vlc.query(report),('Canção','Artista',True))
            args=run.call_args.args[0]
            self.assertIn('-MTA',args)
            self.assertIn('UIAutomationClient',args[-1])
            self.assertNotIn('-ExecutionPolicy',args)
            self.assertNotIn('InvokePattern',args[-1])
            self.assertEqual(run.call_args.kwargs['timeout'],12)
        self.assertEqual(report['status'],'ok')
        self.assertNotIn('Canção',json.dumps(report,ensure_ascii=False))
        self.assertNotIn('labels',json.dumps(report,ensure_ascii=False))

    def test_vlc_paused_changed_and_ambiguous(self):
        caption='Sample - VLC media player'
        for rows,expected in (
            ([{'caption':caption,'labels':['Reproduzir']}],'not_playing'),
            ([{'caption':caption,'labels':['Pause'],'changed':True}],'changed'),
            ([{'caption':caption,'labels':[]},{'caption':'Other - VLC media player','labels':[]}],'ambiguous')):
            report={}
            with self.subTest(expected=expected),patch.object(self.vlc.subprocess,'run',return_value=self.result({'status':'complete','players':rows})):
                self.assertIsNone(self.vlc.query(report))
            self.assertEqual(report['status'],expected)

    def test_vlc_unconfirmed_and_timeout(self):
        row={'caption':'Song - VLC media player','labels':[]}
        report={}
        with patch.object(self.vlc.subprocess,'run',return_value=self.result({'status':'complete','players':[row]})):
            self.assertEqual(self.vlc.query(report),('Song','',False))
        self.assertEqual(report['status'],'unconfirmed')
        report={}
        partial=self.output({'status':'captions','players':[{'caption':row['caption']}]})+b'{"incomplete":'
        with patch.object(self.vlc.subprocess,'run',side_effect=self.vlc.subprocess.TimeoutExpired('example',12,output=partial)):
            self.assertEqual(self.vlc.query(report),('Song','',False))
        self.assertTrue(report['probe_timeout'])
        self.assertEqual(report['status'],'unconfirmed')

    def test_vlc_not_running(self):
        report={}
        with patch.object(self.vlc.subprocess,'run',return_value=self.result({'status':'not_running'})):
            self.assertIsNone(self.vlc.query(report))
        self.assertEqual(report['status'],'not_running')

    def test_vlc_fallback_priority(self):
        for windows,vlc,expected in (
            (('Windows','Artist',False),('VLC','Artist',True),('VLC','Artist',True,'vlc')),
            (('Windows','Artist',False),('VLC','Artist',False),('Windows','Artist',False,'windows')),
            (None,('VLC','Artist',False),('VLC','Artist',False,'vlc')),
        ):
            report={}
            with self.subTest(expected=expected),patch.object(self.legacy.windowsMedia,'query',return_value=windows,side_effect=None if windows else RuntimeError('No session')),patch.object(self.legacy,'PlayerWindows'),patch.object(self.legacy,'query_winamp',return_value=None),patch.object(self.legacy,'query_wmp',return_value=None),patch.object(self.vlc,'query',return_value=vlc):
                self.assertEqual(self.legacy.query(report),expected)
            self.assertEqual(report['source'],expected[3])

class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package=build.build()

    def test_package_no_external_binary_or_integration(self):
        with ZipFile(self.package) as z:
            self.assertIsNone(z.testzip())
            names=z.namelist()
            self.assertNotIn("shazam"," ".join(names).lower())
            self.assertFalse(any(n.lower().endswith((".exe",".dll",".pyd",".so",".zip")) for n in names))
            self.assertIn("name = identificadorMusicaNVDA",z.read("manifest.ini").decode())
            for n in names:
                if n.endswith(".py"):
                    compile(z.read(n),n,"exec")
                self.assertNotIn(b"shazam",z.read(n).lower())
            self.assertIn("globalPlugins/identificadorMusicaNVDA/__init__.py",names)
            self.assertIn("doc/pt/readme.html",names)
            for lang in ("pt","en"):
                from io import BytesIO
                t=gettext.GNUTranslations(BytesIO(z.read(f"locale/{lang}/LC_MESSAGES/nvda.mo")))
                self.assertNotEqual(t.gettext("Identificador de Música NVDA"),"Music Identifier NVDA") if lang=="pt" else self.assertEqual(t.gettext("Identificador de Música NVDA"),"Music Identifier NVDA")

    def test_reproducible_package(self):
        old=self.package.read_bytes()
        build.build()
        self.assertEqual(old,self.package.read_bytes())

if __name__=="__main__":
    unittest.main()
