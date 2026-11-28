"""Prepare the public app download from the verified GitHub Actions artifact."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

APK_SHA256 = 'a80231dd76e4b036421b3e84403d20b72bd827b8e678f118b453f325fcc66079'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact_directory', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = root / 'dist'
    apk = args.artifact_directory / 'app/build/outputs/apk/debug/app-debug.apk'
    if hashlib.sha256(apk.read_bytes()).hexdigest() != APK_SHA256:
        raise SystemExit('APK does not match the verified main-branch build; output unchanged')
    for folder in ['downloads', 'audio']:
        (output / folder).mkdir(parents=True, exist_ok=True)
    for name in ['index.html', 'style.css', 'app.js']:
        shutil.copy2(root / name, output / name)
    shutil.copy2(apk, output / 'downloads/ev-synthetic-engine-v1.0.apk')
    for engine in ['v8', 'i4', 'f6']:
        name = f'drive-{engine}.wav'
        shutil.copy2(args.artifact_directory / 'demo-sounds' / name, output / 'audio' / name)
    (output / 'downloads/SHA256SUMS.txt').write_text(f'{APK_SHA256}  ev-synthetic-engine-v1.0.apk\n')
    (output / 'build.json').write_text(json.dumps({
        'version': '1.0', 'build_type': 'debug',
        'source_commit': '62c5ad7741b8e55ac863fb5e2d9d997c986d4ae3',
        'workflow_run': 'https://github.com/jiradejcu/ev-synthetic-engine/actions/runs/43517158929',
        'apk_sha256': APK_SHA256,
    }, indent=2) + '\n')
    print(f'Prepared {output}')

if __name__ == '__main__':
    main()
