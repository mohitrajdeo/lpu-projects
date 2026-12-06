"""Package a portable offline deck with assets, notes and its linked measured report."""
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[1]

def main():
    target=ROOT/'Cloud_Telemetry_Presentation.zip'
    files=[p for p in (ROOT/'presentation').rglob('*') if p.is_file()
           and not any(x in p.parts for x in ('legacy','tests','__pycache__'))
           and p.suffix not in ('.zip','.pyc')]
    files.append(ROOT/'final_report/FINAL_PROJECT_REPORT.html')
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):archive.write(path,path.relative_to(ROOT))
        archive.writestr('START_HERE.txt',
            'Open presentation/Cloud_Telemetry_Lab_Animated.html in a browser.\n'
            'It works offline and contains all styles, pictures, data and animations.\n'
            'Speaker notes: presentation/speaker_notes.html\n'
            'Controls: Arrow keys, N notes, F full screen, A auto-play, R reading mode.\n'
            'Print / PDF creates a static browser export; animations remain in HTML.\n'
            'The live application link requires the project backend on 127.0.0.1:5001.\n'
            'The server-room cover is an AI-generated illustration. Model examples are saved outputs.\n')
        assert archive.testzip() is None
    print(f'Portable presentation: {target.name} ({target.stat().st_size/1024/1024:.2f} MiB)')

if __name__=='__main__':main()
