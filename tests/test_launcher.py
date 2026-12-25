import tempfile,unittest,socket
from pathlib import Path
from chatify.launcher import workspace,pick_port
from chatify.schema import ConfigError,load
class LauncherTests(unittest.TestCase):
    def test_packaged_template_and_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            app=workspace(Path(tmp)/'demo');self.assertEqual(load(str(app))['provider']['type'],'mock')
            self.assertTrue((app.parent/'docs/about.md').is_file())
            app.write_text('custom user content');self.assertEqual(workspace(app.parent).read_text(),'custom user content')
    def test_existing_directory_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ConfigError):workspace(tmp)
    def test_busy_port_fallback(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0));port=s.getsockname()[1]
            if port<=65515:self.assertNotEqual(pick_port(port),port)
    def test_bad_port(self):
        with self.assertRaises(ConfigError):pick_port(65535)
if __name__=='__main__':unittest.main()

class InstalledStartTests(unittest.TestCase):
    def test_locked_start_sets_flag_before_server_import(self):
        import inspect
        from chatify.launcher import start
        source=inspect.getsource(start)
        self.assertLess(source.index('if lock_config:'),source.index('from .server import serve'))

class PortProbeFlags(unittest.TestCase):
    def test_probe_uses_actual_http_server_reuse_flags(self):
        from unittest.mock import patch,MagicMock,call
        from chatify.server import LocalHTTPServer
        self.assertTrue(LocalHTTPServer.allow_reuse_address)
        self.assertFalse(getattr(LocalHTTPServer,'allow_reuse_port',False))
        sock=MagicMock()
        with patch('chatify.launcher.socket.socket') as factory:
            factory.return_value.__enter__.return_value=sock
            self.assertEqual(pick_port(8080),8080)
        self.assertEqual(sock.method_calls[:2],[call.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1),call.bind(('127.0.0.1',8080))])
    def test_denied_reuse_bind_skips_candidate(self):
        from unittest.mock import patch,MagicMock
        first=MagicMock();first.bind.side_effect=PermissionError(10013,'reserved')
        second=MagicMock()
        with patch('chatify.launcher.socket.socket') as factory:
            factory.side_effect=[MagicMock(__enter__=MagicMock(return_value=first)),MagicMock(__enter__=MagicMock(return_value=second))]
            self.assertEqual(pick_port(8080),8081)
        first.setsockopt.assert_called_once_with(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        second.bind.assert_called_once_with(('127.0.0.1',8081))
    def test_exhausted_scan_falls_back_to_an_os_assigned_port(self):
        from unittest.mock import patch,MagicMock
        blocked=[]
        for _ in range(20):
            denied=MagicMock();denied.bind.side_effect=PermissionError(10013,'reserved')
            blocked.append(MagicMock(__enter__=MagicMock(return_value=denied)))
        fallback=MagicMock();fallback.getsockname.return_value=('127.0.0.1',49321)
        blocked.append(MagicMock(__enter__=MagicMock(return_value=fallback)))
        with patch('chatify.launcher.socket.socket') as factory:
            factory.side_effect=blocked
            self.assertEqual(pick_port(8080),49321)
        fallback.setsockopt.assert_called_once_with(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        fallback.bind.assert_called_once_with(('127.0.0.1',0))
    def test_fallback_failure_still_reports_the_range(self):
        from unittest.mock import patch,MagicMock
        blocked=[]
        for _ in range(21):
            denied=MagicMock();denied.bind.side_effect=PermissionError(10013,'reserved')
            blocked.append(MagicMock(__enter__=MagicMock(return_value=denied)))
        with patch('chatify.launcher.socket.socket') as factory:
            factory.side_effect=blocked
            with self.assertRaises(ConfigError):pick_port(8080)
    def test_twenty_busy_ports_still_start_on_a_usable_one(self):
        held=[]
        try:
            base=None
            for start in range(20000,40000,20):
                held=[]
                try:
                    for candidate in range(start,start+20):
                        probe=socket.socket();probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                        probe.bind(('127.0.0.1',candidate));probe.listen(1);held.append(probe)
                    base=start;break
                except OSError:
                    for probe in held:probe.close()
                    held=[]
            self.assertIsNotNone(base,'no run of twenty free ports to hold')
            chosen=pick_port(base)
            self.assertNotIn(chosen,range(base,base+20))
            with socket.socket() as probe:
                probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                probe.bind(('127.0.0.1',chosen))
        finally:
            for probe in held:probe.close()
