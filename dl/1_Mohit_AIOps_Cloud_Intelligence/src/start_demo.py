"""One-click local demonstration launcher with a guarded project-server restart."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from urllib.request import urlopen
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:5001'

def listener_pids():
    result = subprocess.run(['lsof','-nP','-t','-iTCP:5001','-sTCP:LISTEN'],
                            capture_output=True,text=True)
    if result.returncode not in (0,1):
        raise RuntimeError('Cannot inspect port 5001: '+result.stderr.strip())
    return sorted({int(line) for line in result.stdout.splitlines() if line.strip()})

def process_directory(pid):
    result = subprocess.run(['lsof','-a','-p',str(pid),'-d','cwd','-Fn'],
                            capture_output=True,text=True)
    directories=[line[1:] for line in result.stdout.splitlines() if line.startswith('n')]
    return Path(directories[0]).resolve() if len(directories)==1 else None

def restart_project_server():
    pids=listener_pids()
    # Check ALL owners before stopping ANY; never stop a different project's app.
    if any(process_directory(pid)!=ROOT for pid in pids):
        raise RuntimeError('Port 5001 belongs to another application. Close that application or free port 5001, then retry. No process was stopped.')
    for pid in pids:
        print(f'Stopping previous project server (PID {pid})…',flush=True)
        try:os.kill(pid,signal.SIGTERM)
        except ProcessLookupError:pass
    deadline=time.monotonic()+10
    while listener_pids():
        if time.monotonic()>deadline:
            raise RuntimeError('The previous server did not release port 5001. Close its Terminal and retry.')
        time.sleep(.25)

def main():
    server=None
    try:
        restart_project_server()
        print('Starting the current project API. Loading PyTorch may take a moment…',flush=True)
        server=subprocess.Popen([sys.executable,'-m','uvicorn','service:app','--app-dir',str(ROOT/'src'),
                                 '--host','127.0.0.1','--port','5001'],cwd=ROOT)
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            if server.poll() is not None:
                raise RuntimeError('The backend exited during startup. Read the error above.')
            try:
                with urlopen(URL+'/health',timeout=2) as response:health=json.load(response)
                if health.get('version')=='3.0.0' and health.get('temporal_model_loaded'):
                    with urlopen(URL+'/api/demo?scenario=normal',timeout=5) as response:demo=json.load(response)
                    if demo.get('status')=='SUCCESS':break
            except (OSError,ValueError):pass
            time.sleep(.5)
        else:raise RuntimeError('The new API did not become ready within 90 seconds. Read the startup log above.')
        print(f'Neural inference verified. Opening {URL}. Keep this Terminal open; Ctrl+C stops the demo.',flush=True)
        webbrowser.open(URL+'/?build='+str(int(time.time())))
        return server.wait()
    except KeyboardInterrupt:
        print('\nStopping the demonstration.')
        return 0
    except (OSError,RuntimeError) as error:
        print(f'\nCould not start the demonstration: {error}',file=sys.stderr)
        return 1
    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()

if __name__=='__main__':raise SystemExit(main())
