"""Build and measure a small Windows x64 PE sample through the EXE-size profiles A-E.

This measures only the checked-in representative sample. It never measures or predicts the full game EXE.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / 'tests' / 'fixtures' / 'exe-size'
PROFILES = ('A', 'B', 'C', 'D', 'E', 'F')


def generated_expected(seed=17):
    value = seed
    for i in range(128):
        value = ((value * 1664525 + 1013904223) & 0xFFFFFFFF) ^ (i * 97)
    return value


def pe_sections(path):
    data = path.read_bytes()
    if data[:2] != b'MZ' or len(data) < 0x40:
        raise ValueError(f'{path} is not a PE image')
    pe = int.from_bytes(data[0x3C:0x40], 'little')
    if data[pe:pe + 4] != b'PE\0\0':
        raise ValueError(f'{path} has no PE signature')
    count = int.from_bytes(data[pe + 6:pe + 8], 'little')
    optional_size = int.from_bytes(data[pe + 20:pe + 22], 'little')
    optional = pe + 24
    if int.from_bytes(data[optional:optional + 2], 'little') != 0x20B:
        raise ValueError(f'{path} is not PE32+')
    image_size = int.from_bytes(data[optional + 56:optional + 60], 'little')
    table = optional + optional_size
    sections = []
    for i in range(count):
        header = data[table + i * 40:table + (i + 1) * 40]
        if len(header) != 40:
            raise ValueError(f'{path} has a truncated section table')
        name = header[:8].split(b'\0', 1)[0].decode('ascii', 'replace')
        sections.append({
            'name': name,
            'virtual_size': int.from_bytes(header[8:12], 'little'),
            'raw_size': int.from_bytes(header[16:20], 'little'),
        })
    return {'image_size': image_size, 'sections': sections,
            'raw_section_bytes': sum(s['raw_size'] for s in sections),
            'virtual_section_bytes': sum(s['virtual_size'] for s in sections)}


def run(command, *, cwd, log_path):
    start = time.perf_counter()
    result = subprocess.run([str(v) for v in command], cwd=cwd, text=True, capture_output=True)
    elapsed = time.perf_counter() - start
    log_path.write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f'command failed ({result.returncode}): {subprocess.list2cmdline([str(v) for v in command])}\n'
                           f'{result.stdout}{result.stderr}')
    return elapsed, result.stdout + result.stderr


def report_markdown(rows, metadata):
    baseline = rows[0]['exe_bytes']
    lines = [
        '# Windows x64 PE sample experiment',
        '',
        '> These are measurements of the checked-in C/C++ sample only. They are not full-game EXE results or estimates.',
        '',
        f"Source revision: `{metadata['revision']}`; compiler: `{metadata['clang_version']}`",
        '',
        '| Profile | Change | EXE bytes | Change vs A | Objects | Compile s | Link s | Runtime median s | PE SizeOfImage | Raw sections | Virtual sections | Runtime check |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|',
    ]
    for row in rows:
        delta = (row['exe_bytes'] - baseline) * 100 / baseline
        lines.append(f"| {row['profile']} | {row['description']} | {row['exe_bytes']} | {delta:+.2f}% | "
                     f"{row['object_bytes']} | {row['compile_seconds']:.3f} | {row['link_seconds']:.3f} | "
                     f"{row['runtime_median_seconds']:.4f} | {row['pe']['image_size']} | "
                     f"{row['pe']['raw_section_bytes']} | {row['pe']['virtual_section_bytes']} | PASS |")
    lines += ['', 'Every EXE executed on the Windows x64 runner and returned success. LLD link errors fail the run; flags are not ignored.',
              'Exact generated/runtime/link flags are recorded in report.json. Full-game size, gameplay and map smoothness are not measured here.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--clang', type=Path, required=True)
    parser.add_argument('--clangxx', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    clang, clangxx, out = args.clang.resolve(), args.clangxx.resolve(), args.out.resolve()
    if os.name != 'nt':
        parser.error('this harness requires a Windows x64 runner to execute and inspect PE samples')
    for compiler in (clang, clangxx):
        if not compiler.is_file():
            parser.error(f'compiler not found: {compiler}')
    compiler_version = subprocess.run([str(clang), '--version'], text=True, capture_output=True, check=True).stdout.splitlines()[0]
    revision_result = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True, capture_output=True)
    revision = revision_result.stdout.strip() if revision_result.returncode == 0 else 'unknown'
    out.mkdir(parents=True, exist_ok=True)
    expected = generated_expected()
    sources = (FIXTURES / 'generated.c', FIXTURES / 'runtime.cpp')
    rows = []
    for profile in PROFILES:
        folder = out / profile
        folder.mkdir(parents=True, exist_ok=True)
        gen_opt = '-O2' if profile in ('E', 'F') else '-O1'
        cflags = [gen_opt, '-fno-strict-aliasing', '-Wno-unused-label', '-fvisibility=hidden']
        rtflags = ['-O2', '-g', '-Wall', '-fno-strict-aliasing']
        if profile == 'F':
            cflags.append('-fno-math-errno')
            rtflags.append('-fno-math-errno')
        ldflags = ['-fuse-ld=lld']
        if profile != 'A':
            ldflags.append('-Wl,--strip-debug')
        if profile in ('C', 'D', 'E', 'F'):
            cflags += ['-ffunction-sections', '-fdata-sections']
            rtflags += ['-ffunction-sections', '-fdata-sections']
            ldflags.append('-Wl,--gc-sections')
        if profile in ('D', 'E', 'F'):
            ldflags.append('-Wl,--icf=safe')
        generated_obj, runtime_obj = folder / 'generated.o', folder / 'runtime.o'
        compile_seconds = 0.0
        compile_details = {}
        for compiler, source, obj, flags, extra in (
            (clang, sources[0], generated_obj, cflags, []),
            (clangxx, sources[1], runtime_obj, rtflags, [f'-DEXPECTED_GENERATED={expected}']),
        ):
            elapsed, _ = run([compiler, *flags, *extra, '-c', source, '-o', obj], cwd=ROOT,
                             log_path=folder / f'{source.stem}-compile.log')
            compile_seconds += elapsed
            compile_details[source.stem] = elapsed
        exe = folder / 'sample.exe'
        link_seconds, link_output = run([clangxx, *ldflags, generated_obj, runtime_obj, '-o', exe], cwd=ROOT,
                                         log_path=folder / 'link.log')
        if not exe.is_file() or exe.stat().st_size == 0:
            raise RuntimeError(f'{profile}: linker did not produce a non-empty PE')
        runtimes = []
        for _ in range(5):
            start = time.perf_counter()
            check = subprocess.run([str(exe)], cwd=folder, capture_output=True, timeout=30)
            runtimes.append(time.perf_counter() - start)
            if check.returncode != 0:
                raise RuntimeError(f'{profile}: sample runtime check returned {check.returncode}')
        rows.append({
            'profile': profile,
            'description': {'A': 'baseline', 'B': 'strip debug', 'C': 'B + sections/GC',
                            'D': 'C + ICF safe', 'E': 'D + generated C O2',
                            'F': 'E + -fno-math-errno'}[profile],
            'exe_bytes': exe.stat().st_size,
            'object_bytes': generated_obj.stat().st_size + runtime_obj.stat().st_size,
            'compile_seconds': compile_seconds,
            'compile_details_seconds': compile_details,
            'link_seconds': link_seconds,
            'runtime_median_seconds': sorted(runtimes)[len(runtimes) // 2],
            'pe': pe_sections(exe),
            'runtime_check': 'PASS',
            'icf_log': link_output if profile in ('D', 'E') else '',
            'generated_flags': cflags,
            'runtime_flags': rtflags,
            'link_flags': ldflags,
        })
        print(f"{profile}: {exe.stat().st_size} bytes; objects {rows[-1]['object_bytes']} bytes; "
              f"compile {compile_seconds:.3f}s; link {link_seconds:.3f}s; "
              f"runtime median {rows[-1]['runtime_median_seconds']:.4f}s; PASS")
    metadata = {'revision': revision, 'clang_version': compiler_version,
                'sample_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    (out / 'report.json').write_text(json.dumps({'metadata': metadata, 'profiles': rows}, indent=2), encoding='utf-8')
    report = report_markdown(rows, metadata)
    (out / 'report.md').write_text(report, encoding='utf-8')
    print(report)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(f'exe_size_experiment: {error}')
