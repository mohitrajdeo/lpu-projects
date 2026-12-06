"""Bundle source, trained artifacts and reports without local environments or archives."""
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
EXCLUDED={'.venv','node_modules','__pycache__','.pytest_cache','.git','legacy'}

def main():
    target=ROOT/'AIOps_University_Submission.zip'
    files=[p for p in ROOT.rglob('*') if p.is_file()
           and not any(part in EXCLUDED for part in p.relative_to(ROOT).parts)
           and p.suffix not in ('.zip','.pyc') and p.name!='.DS_Store']
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(files):archive.write(p,p.relative_to(ROOT))
        assert archive.testzip() is None
    print(f'Packaged {len(files)} files: {target.name} ({target.stat().st_size/1024/1024:.2f} MiB)')

if __name__=='__main__':main()
