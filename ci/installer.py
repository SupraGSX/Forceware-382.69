"""Fetch pinned installers or reconstruct the November 9 XP32 release offline."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'sources/november9/stock-manifest.json').read_text())
DOWNLOADS = json.loads((ROOT / 'ci/downloads.json').read_text())


def verify(path, expected):
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError(f'{path.name} SHA-256 mismatch: {actual}')


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for record in DOWNLOADS.values():
        url = record['url']
        dest = folder / url.rsplit('/', 1)[1]
        if dest.exists():
            verify(dest, record['archive_sha256'])
            continue
        with tempfile.NamedTemporaryFile(dir=folder) as download:
            subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location',
                            '--proto', '=https', '--proto-redir', '=https', '--retry', '3',
                            '--connect-timeout', '30', '--max-time', '1200',
                            '--output', download.name, url], check=True)
            verify(Path(download.name), record['archive_sha256'])
            # Publish the verified download atomically without replacing an existing file.
            try:
                dest.hardlink_to(download.name)
            except FileExistsError:
                verify(dest, record['archive_sha256'])


def donor_module(archive, folder):
    folder.mkdir()
    subprocess.run(['7z', 'e', '-y', '-ssc-', f'-o{folder}', str(archive),
                    'Display.Driver/nvlddmkm.sys', 'Display.Driver/nvlddmkm.sy_'],
                   check=True, stdout=subprocess.DEVNULL)
    files = list(folder.iterdir())
    if len(files) != 1:
        raise ValueError(f'Expected one display driver in {archive.name}')
    module = files[0]
    if module.suffix.lower() == '.sy_':
        expanded = folder / 'expanded'
        subprocess.run(['7z', 'e', '-y', '-ssc-', f'-o{expanded}', str(module),
                        'nvlddmkm.sys'], check=True, stdout=subprocess.DEVNULL)
        module, = expanded.iterdir()
    return module


def build(folder, output):
    output.mkdir(parents=True, exist_ok=True)
    name = MANIFEST['release_title'] + '.exe'
    if (output / name).exists():
        raise FileExistsError(output / name)
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        cmd = [sys.executable, str(ROOT / 'rebuild_november9.py')]
        for key, record in DOWNLOADS.items():
            archive = folder / record['url'].rsplit('/', 1)[1]
            verify(archive, record['archive_sha256'])
            item = archive if key == 'stock' else donor_module(archive, scratch / key)
            verify(item, MANIFEST['inputs'][key])
            cmd.extend(['--' + key, str(item)])
        result = scratch / 'rebuild'
        subprocess.run([*cmd, '--out', str(result)], check=True)
        verify(result / name, MANIFEST['release_installer_sha256'])
        subprocess.run([sys.executable, str(ROOT / 'verify_november9_sources.py'),
                        '--package', str(result / 'Forceware 382.69'),
                        '--out', str(scratch / 'source-check')], check=True)
        with tempfile.NamedTemporaryFile(dir=output) as staged:
            with (result / name).open('rb') as installer:
                shutil.copyfileobj(installer, staged)
            staged.flush()
            (output / name).hardlink_to(staged.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='operation', required=True)
    subs.add_parser('fetch').add_argument('inputs', type=Path)
    rebuild = subs.add_parser('build')
    rebuild.add_argument('inputs', type=Path)
    rebuild.add_argument('output', type=Path)
    args = parser.parse_args()
    if set(DOWNLOADS) != set(MANIFEST['inputs']):
        raise ValueError('Download list differs from release manifest')
    if args.operation == 'fetch':
        fetch(args.inputs.resolve())
    else:
        build(args.inputs.resolve(), args.output.resolve())


if __name__ == '__main__':
    main()
