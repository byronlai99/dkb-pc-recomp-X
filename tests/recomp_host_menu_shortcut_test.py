"""Compile the platform-neutral host menu shortcut state machine at O0/O2."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cc', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for opt in ('-O0', '-O2'):
        exe = out / f'recomp-host-menu-shortcut-{opt[1:]}.exe'
        subprocess.run([
            args.cc, '-std=gnu11', opt, '-Wall', '-Wextra', '-Werror',
            '-I', str(ROOT / 'runtime'),
            str(ROOT / 'tests' / 'recomp_host_menu_shortcut_test.c'),
            str(ROOT / 'runtime' / 'recomp_host_menu_shortcut.c'),
            '-o', str(exe),
        ], check=True)
        subprocess.run([str(exe)], check=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
