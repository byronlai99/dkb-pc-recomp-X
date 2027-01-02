"""Build and measure small Windows x64 PE candidates against the current O2 default.

This measures only the checked-in representative sample. It never measures or predicts the full game EXE.
"""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / 'tests' / 'fixtures' / 'exe-size'
PROFILES = (
    ('O2', '-O2', False),
    ('Os', '-Os', False),
    ('Oz', '-Oz', False),
    ('O2-ThinLTO', '-O2', True),
    ('Os-ThinLTO', '-Os', True),
)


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
    process = subprocess.Popen([str(v) for v in command], cwd=cwd, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    handle = None
    if os.name == 'nt':
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        handle = kernel32.OpenProcess(0x0400, False, process.pid)  # PROCESS_QUERY_INFORMATION
    output, _ = process.communicate()
    peak_working_set = None
    if handle:
        class MemoryCounters(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD),
                        ('PeakWorkingSetSize', ctypes.c_size_t), ('WorkingSetSize', ctypes.c_size_t),
                        ('QuotaPeakPagedPoolUsage', ctypes.c_size_t), ('QuotaPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t), ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                        ('PagefileUsage', ctypes.c_size_t), ('PeakPagefileUsage', ctypes.c_size_t)]

        counters = MemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        psapi = ctypes.WinDLL('psapi', use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD)
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            peak_working_set = counters.PeakWorkingSetSize
        kernel32.CloseHandle(handle)
    elapsed = time.perf_counter() - start
    log_path.write_text(output, encoding='utf-8')
    if process.returncode:
        raise RuntimeError(f'command failed ({process.returncode}): {subprocess.list2cmdline([str(v) for v in command])}\n'
                           f'{output}')
    return elapsed, output, peak_working_set


def profile_flags(profile):
    """Keep Runtime at O2 while changing only generated C optimization and optional ThinLTO."""
    name, gen_opt, thin_lto = next((p for p in PROFILES if p[0] == profile), (None, None, None))
    if name is None:
        raise ValueError(f'unknown PE profile: {profile}')
    cflags = [gen_opt, '-fno-strict-aliasing', '-fno-math-errno', '-Wno-unused-label', '-fvisibility=hidden',
              '-ffunction-sections', '-fdata-sections']
    rtflags = ['-O2', '-g', '-Wall', '-fno-strict-aliasing', '-fno-math-errno',
               '-ffunction-sections', '-fdata-sections']
    ldflags = ['-fuse-ld=lld', '-Wl,--strip-debug', '-Wl,--gc-sections', '-Wl,--icf=safe']
    if thin_lto:
        cflags.append('-flto=thin')
        ldflags.append('-flto=thin')
    return cflags, rtflags, ldflags


def report_markdown(rows, metadata):
    baseline = rows[0]['exe_bytes']
    lines = [
        '# Windows x64 PE sample experiment',
        '',
        '> These are measurements of the checked-in C/C++ sample only. They are not full-game EXE results or estimates.',
        '',
        f"Source revision: `{metadata['revision']}`; compiler: `{metadata['clang_version']}`",
        '',
        '| Profile | Change | EXE bytes | Change vs O2 | Objects | Compile s | Compile peak MiB | Link s | Link peak MiB | Runtime median s | PE SizeOfImage | Raw sections | Virtual sections | Runtime check |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|',
    ]
    for row in rows:
        delta = (row['exe_bytes'] - baseline) * 100 / baseline
        compile_peak = row['compile_peak_working_set_bytes']
        link_peak = row['link_peak_working_set_bytes']
        compile_peak = f'{compile_peak / (1024 * 1024):.1f}' if compile_peak is not None else 'n/a'
        link_peak = f'{link_peak / (1024 * 1024):.1f}' if link_peak is not None else 'n/a'
        lines.append(f"| {row['profile']} | {row['description']} | {row['exe_bytes']} | {delta:+.2f}% | "
                     f"{row['object_bytes']} | {row['compile_seconds']:.3f} | {compile_peak} | "
                     f"{row['link_seconds']:.3f} | {link_peak} | {row['runtime_median_seconds']:.4f} | {row['pe']['image_size']} | "
                     f"{row['pe']['raw_section_bytes']} | {row['pe']['virtual_section_bytes']} | PASS |")
    lines += ['', 'Every EXE executed on the Windows x64 runner and returned success. Peak working set is the Clang driver process value; child-process memory is not aggregated. LLD link errors fail the run; flags are not ignored.',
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
    for profile, gen_opt, thin_lto in PROFILES:
        folder = out / profile
        folder.mkdir(parents=True, exist_ok=True)
        cflags, rtflags, ldflags = profile_flags(profile)
        generated_obj, runtime_obj = folder / 'generated.o', folder / 'runtime.o'
        compile_seconds = 0.0
        compile_peak = 0
        compile_details = {}
        for compiler, source, obj, flags, extra in (
            (clang, sources[0], generated_obj, cflags, []),
            (clangxx, sources[1], runtime_obj, rtflags, [f'-DEXPECTED_GENERATED={expected}']),
        ):
            elapsed, _, peak = run([compiler, *flags, *extra, '-c', source, '-o', obj], cwd=ROOT,
                                   log_path=folder / f'{source.stem}-compile.log')
            compile_seconds += elapsed
            if peak is not None:
                compile_peak = max(compile_peak, peak)
            compile_details[source.stem] = elapsed
        exe = folder / 'sample.exe'
        link_seconds, link_output, link_peak = run([clangxx, *ldflags, generated_obj, runtime_obj, '-o', exe], cwd=ROOT,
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
            'description': f'generated C {gen_opt}' + (' + generated C ThinLTO' if thin_lto else ''),
            'exe_bytes': exe.stat().st_size,
            'object_bytes': generated_obj.stat().st_size + runtime_obj.stat().st_size,
            'compile_seconds': compile_seconds,
            'compile_details_seconds': compile_details,
            'compile_peak_working_set_bytes': compile_peak or None,
            'link_seconds': link_seconds,
            'link_peak_working_set_bytes': link_peak,
            'runtime_median_seconds': sorted(runtimes)[len(runtimes) // 2],
            'pe': pe_sections(exe),
            'runtime_check': 'PASS',
            'link_log': link_output,
            'generated_flags': cflags,
            'runtime_flags': rtflags,
            'link_flags': ldflags,
        })
        compile_peak_display = f"; compile peak {compile_peak / (1024 * 1024):.1f} MiB" if compile_peak else ''
        link_peak_display = f"; link peak {link_peak / (1024 * 1024):.1f} MiB" if link_peak else ''
        print(f"{profile}: {exe.stat().st_size} bytes; objects {rows[-1]['object_bytes']} bytes; "
              f"compile {compile_seconds:.3f}s; link {link_seconds:.3f}s; "
              f"runtime median {rows[-1]['runtime_median_seconds']:.4f}s{compile_peak_display}{link_peak_display}; PASS")
    metadata = {'revision': revision, 'clang_version': compiler_version,
                'toolchain_workflow_run_id': os.environ.get('DKB_EXE_SIZE_TOOLCHAIN_RUN_ID',
                                                             os.environ.get('GITHUB_RUN_ID')),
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
