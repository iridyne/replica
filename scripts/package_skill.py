"""Build the portable writing skill and smoke-test it with no checkout or installed packages."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def main():
    skill = ROOT / 'skills/replica'
    files = {'SKILL.md': skill / 'SKILL.md', 'LICENSE': ROOT / 'LICENSE',
             'scripts/replica_run.py': skill / 'scripts/replica_run.py'}
    for src in sorted((ROOT / 'src/replica').glob('*.py')):
        files['scripts/src/replica/' + src.name] = src
    target = ROOT / 'dist/replica.zip'
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / target.name
        with ZipFile(stage, 'w') as archive:
            for name, source in files.items():
                if source.is_symlink():
                    raise ValueError(f'Symlink not allowed: {name}')
                archive.writestr(ZipInfo('replica/' + name), source.read_bytes(), compress_type=ZIP_DEFLATED)
        with tempfile.TemporaryDirectory() as home, ZipFile(stage) as archive:
            archive.extractall(home)
            runner = Path(home) / 'replica/scripts/replica_run.py'
            result = subprocess.run([sys.executable, '-I', '-S', str(runner), 'check', '--stdin', '--review', '--json'],
                                    cwd=home, env={**os.environ, 'HOME': home, 'USERPROFILE': home, 'REPLICA_HOME': '', 'REPLICA_SRC': ''},
                                    text=True, input='先说明一下，线上还没测。', capture_output=True, check=True)
            data = json.loads(result.stdout)
            if len(data['indicators']['metrics']) != 9 or not any(s['rule_id'] == 'zh-defensive-lead' for s in data['suggestions']):
                raise RuntimeError('Bundled review failed')
        stage.replace(target)
    print(f'{target.relative_to(ROOT)}: {len(files)} files, {target.stat().st_size} bytes; isolated review passed; sha256={hashlib.sha256(target.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
