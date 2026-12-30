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
