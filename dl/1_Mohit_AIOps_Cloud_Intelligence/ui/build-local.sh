#!/bin/sh
# Local offline fallback for the bundled macOS x64 esbuild installation.
set -eu
cd "$(dirname "$0")"
node_modules/@esbuild/darwin-x64/bin/esbuild src/main.jsx --bundle --minify '--define:process.env.NODE_ENV="production"' --outfile=dist/assets/index.js --loader:.js=jsx
if [ -f public/assets/research-results.json ]; then
  cp public/assets/research-results.json dist/assets/research-results.json
fi
if [ -f public/assets/training-study.json ]; then
  cp public/assets/training-study.json dist/assets/training-study.json
fi
if [ -f public/assets/public-benchmark.json ]; then
  cp public/assets/public-benchmark.json dist/assets/public-benchmark.json
fi
# Give every changed bundle a new URL, including when an old server serves the HTML.
python3 - <<'PY'
from pathlib import Path
import hashlib,re
p=Path('dist/index.html')
s=p.read_text()
for suffix in ['js','css']:
    asset=Path(f'dist/assets/index.{suffix}')
    digest=hashlib.sha256(asset.read_bytes()).hexdigest()[:12]
    s=re.sub(r'/assets/index\.'+suffix+r'(?:\?v=[a-f0-9]+)?',f'/assets/index.{suffix}?v={digest}',s)
p.write_text(s)
PY
