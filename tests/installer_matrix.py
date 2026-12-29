"""Real shared-installer scenario matrix, repeated10x. No cloud or model calls."""
import argparse,json,os,signal,socket,subprocess,sys,tempfile,time,urllib.request,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def occupied_port_socket():
    # Keep room for the launcher's 20-port fallback; port0 can return65516-65535.
    for _ in range(100):
        blocker=socket.socket()
        try:
            blocker.bind(('127.0.0.1',random.randrange(20000,60000)));blocker.listen(1)
            return blocker
        except OSError:blocker.close()
    raise RuntimeError('Could not reserve an occupied test port in20000-59999')

def wait_for_port(url,deadline=20.0):
    # The launcher writes server.json just before it starts accepting, so on a slow
    # Windows runner the first ask can arrive while the listener is not up yet and
    # urllib raises ConnectionRefusedError(10061) (run 52411449242, and once on PR
    # #131). Wait for the port to accept a connection before asking, bounded so a
    # genuinely dead server still fails the scenario instead of hanging.
    from urllib.parse import urlsplit
    parts=urlsplit(url);host=parts.hostname or '127.0.0.1';port=parts.port or 80
    end=time.monotonic()+deadline
    while True:
        try:
            with socket.create_connection((host,port),timeout=0.5):return True
        except OSError:
            if time.monotonic()>=end:return False
            time.sleep(.1)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--wheel',required=True);ap.add_argument('--uv',default='uv');ap.add_argument('--repeat',type=int,default=10);args=ap.parse_args()
    counts={k:0 for k in ['fresh','already_installed','partial_receipt','broken_venv','offline_rerun','occupied_port','active_rerun','concurrent_setup']}
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        for n in range(args.repeat):
            print('Iteration '+str(n+1)+'/'+str(args.repeat),flush=True)
            state=base/str(n);workspace=base/('work'+str(n))
            cmd=[sys.executable,str(ROOT/'scripts/install.py'),'--uv',args.uv,'--source',str(Path(args.wheel).resolve()),'--state',str(state),'--directory',str(workspace)]
            def prep(extra=()):
                r=subprocess.run(cmd+['--prepare-only',*extra],capture_output=True,text=True,timeout=90)
                assert r.returncode==0,r.stderr+r.stdout
                return r.stdout
            prep();counts['fresh']+=1
            assert 'skipped' in prep();counts['already_installed']+=1
            (state/'installed.json').write_text('{partial');prep();counts['partial_receipt']+=1
            py=state/'venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python');py.unlink();prep();counts['broken_venv']+=1
            assert 'skipped' in prep(['--offline']);counts['offline_rerun']+=1
            with occupied_port_socket() as blocker:
                port=blocker.getsockname()[1]
                assert 20000<=port<60000,'Bounded occupied test port'
                log=state/'test.log'
                with open(log,'w') as out:p=subprocess.Popen(cmd+['--port',str(port),'--no-browser','--lock-config','--offline','--stop-after-seconds','4'],stdout=out,stderr=subprocess.STDOUT)
                try:
                    url=None
                    for _ in range(450):
                        if p.poll() is not None:raise RuntimeError(log.read_text())
                        if (state/'server.json').exists():url=json.loads((state/'server.json').read_text())['url'];break
                        time.sleep(.1)
                    assert url and not url.endswith(':'+str(port)), 'Readiness/port failed; installer log: '+log.read_text()+'; server log: '+((state/'server.log').read_text() if (state/'server.log').exists() else 'missing');counts['occupied_port']+=1
                    print('Server ready at '+url,flush=True)
                    assert wait_for_port(url), 'Server never accepted a connection at '+url
                    server_log=(state/'server.log').read_text()
                    if 'Timeout (' in server_log:print(server_log,flush=True)
                    assert 'Already running' in prep(['--offline']);counts['active_rerun']+=1
                    req=urllib.request.Request(url+'/api/ask',data=b'{"question":"What is Chatify?"}',headers={'Content-Type':'application/json'})
                    result=None
                    for _attempt in range(3):
                        try:result=json.load(urllib.request.urlopen(req));break
                        except (ConnectionResetError,urllib.error.URLError) as _ask_err:
                            if _attempt==2:
                                _tail=(state/'server.log').read_text()[-2000:] if (state/'server.log').exists() else 'missing'
                                raise RuntimeError('ask failed after 3 attempts: %r; server poll=%r; server log tail:\n%s'%(_ask_err,p.poll(),_tail))
                            time.sleep(0.5*(2**_attempt))
                    assert '[1]' in result['answer'] and len(result['evidence'])==1 and result['evidence'][0]['title']=='What is Chatify'
                    try:urllib.request.urlopen(url+'/api/settings');raise AssertionError('lock failed')
                    except urllib.error.HTTPError as e:assert e.code==404
                finally:
                    try:p.wait(timeout=15)
                    except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=10)
            # Hold actual OS lock, ensure competing invocation exits without writes.
            sys.path.insert(0,str(ROOT/'scripts'));import install
            with install.locked(state/'install.lock'):
                r=subprocess.run(cmd+['--prepare-only'],capture_output=True,text=True,timeout=10)
                assert r.returncode!=0 and 'Another installer' in r.stderr
            counts['concurrent_setup']+=1
    print(json.dumps(dict(platform=sys.platform,repeat=args.repeat,counts=counts,network_bootstrap_tested=False)))
if __name__=='__main__':main()
