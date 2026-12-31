#!/usr/bin/env python3
"""Build pinned legacy oracle and exercise its pinned differential runner."""
import argparse
import difflib
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile

ZIG_REV = 'b19bccc3b3acb8be20692d6c7c32750affc982be'
RUNNER_REV = '643ac976799cb9a1086f6725368b762c82aa4ac6'
RUNNER_SHA256 = '92befb452f083cb8358d8db40cd5764750e1a983589ce2550ef9e161e170fa6a'


def run(argv, **kwargs):
    print('+', ' '.join(map(str, argv)), flush=True)
    return subprocess.run(argv, check=True, **kwargs)


def export(repo, rev, dest):
    archive = dest.parent / (dest.name + '.tar')
    run(['git', '-C', str(repo), 'archive', '--format=tar', '-o', str(archive), rev])
    dest.mkdir()
    # Git archives are trusted local source trees; use tar's safe data filter.
    with tarfile.open(archive) as tar:
        tar.extractall(dest, filter='data')
    archive.unlink()


def seed_package_cache(dest):
    source = Path(os.environ.get('ZIG_GLOBAL_CACHE_DIR', Path.home() / '.cache/zig')) / 'p'
    if not source.is_dir():
        return
    packages = dest / 'p'
    packages.mkdir(parents=True, exist_ok=True)
    for item in sorted(source.iterdir()):
        if item.is_file():
            shutil.copy2(item, packages / item.name)


def identity_run(args, temp, label):
    root = Path(temp) / label
    root.mkdir()
    source, runner = root / 'zig-source', root / 'runner-source'
    export(args.zig_repo, ZIG_REV, source)
    export(args.runner_repo, RUNNER_REV, runner)
    parity = runner / 'scripts/parity.py'
    if hashlib.sha256(parity.read_bytes()).hexdigest() != RUNNER_SHA256:
        raise SystemExit('Pinned parity runner digest mismatch')
    env = os.environ.copy()
    cache = root / 'zig-global-cache'
    seed_package_cache(cache)
    env['ZIG_GLOBAL_CACHE_DIR'] = str(cache)
    run(['zig', 'build'], cwd=source, env=env)
    binary = source / 'zig-out/bin/boris'
    run([str(binary), '--version'])
    print(label, 'binary sha256:', hashlib.sha256(binary.read_bytes()).hexdigest(), flush=True)
    base = [sys.executable, str(parity), '--oracle', str(binary), '--corpus', str(source)]
    cmd = base + ['--self-test']
    print('+', ' '.join(cmd), flush=True)
    result = subprocess.run(cmd, text=True, capture_output=True)
    print(result.stdout, end='')
    if result.stderr:
        print(result.stderr, file=sys.stderr, end='')
    return {
        'label': label,
        'binary': binary,
        'base': base,
        'returncode': result.returncode,
        'lines': [line.replace(str(root), '<RUN>') for line in result.stdout.splitlines()],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--zig-repo', type=Path, default=Path.home() / 'dev/boris')
    ap.add_argument('--runner-repo', type=Path, default=Path.home() / 'dev/boris-blood')
    ap.add_argument('--candidate', type=Path, help='also compare this executable against the oracle')
    args = ap.parse_args()
    if args.candidate:
        args.candidate = args.candidate.resolve(strict=True)
    version = subprocess.check_output(['zig', 'version'], text=True).strip()
    if version != '0.17.1':
        raise SystemExit('Expected Zig 0.17.1, found ' + version)
    print('platform:', platform.platform(), 'zig:', version, flush=True)
    with tempfile.TemporaryDirectory(prefix='bloodmark-oracle-') as temp:
        runs = [identity_run(args, temp, label) for label in ('run1', 'run2')]
        for result in runs:
            if result['returncode'] != 0:
                raise SystemExit('Identity %s self-test failed with exit %d' % (
                    result['label'], result['returncode']))
        if runs[0]['lines'] != runs[1]['lines']:
            diff = difflib.unified_diff(
                runs[0]['lines'], runs[1]['lines'],
                fromfile='run1', tofile='run2', lineterm='')
            print('\n'.join(diff), file=sys.stderr)
            raise SystemExit('Clean-directory identity runs produced different normalized result lines')
        print('Clean-directory identity: two independent runs matched (%d normalized lines)'
              % len(runs[0]['lines']), flush=True)

        binary, base = runs[1]['binary'], runs[1]['base']
        # The wrapper executes the actual compiler, then alters its stdout.
        mutant = Path(temp) / 'mutant.py'
        mutant.write_text('#!' + sys.executable + '\nimport os, subprocess, sys\n'
                          + 'p = subprocess.run([' + repr(str(binary)) + '] + sys.argv[1:])\n'
                          + 'sys.stdout.write("MUTATED-OUTPUT\\n")\nsys.exit(p.returncode)\n')
        mutant.chmod(0o755)
        cmd = base + ['--candidate', str(mutant), '--cases', 'fixtures-valid', '--commands', 'validate']
        print('+', ' '.join(cmd), flush=True)
        result = subprocess.run(cmd, text=True, capture_output=True)
        print(result.stdout, end='')
        if result.stderr:
            print(result.stderr, file=sys.stderr, end='')
        if result.returncode != 1 or 'FAIL fixtures-valid validate' not in result.stdout or 'stdout line' not in result.stdout or '--- 0/1 passed' not in result.stdout:
            raise SystemExit('Real compiler mutation was not detected as expected')
        print('Real compiler stdout mutation: detected', flush=True)

        print('Comparator mutation categories:', flush=True)
        check_env = os.environ.copy()
        check_env['BORIS_BLOOD_REPO'] = str(args.runner_repo)
        run([sys.executable, str(Path(__file__).resolve().parents[1] / 'host-checks/check_mutations.py')],
            env=check_env)

        if args.candidate:
            run(base + ['--candidate', str(args.candidate)])
    return 0


if __name__ == '__main__':
    sys.exit(main())
