"""Verify default Windows x64 optimization flags and absence of public experiment switches."""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
import build_game
import exe_size_experiment
import exe_size_opt
from installer.bananza import COMPILE_SOURCE_INPUTS, source_key
win_gen, win_rt, win_link = exe_size_opt.base_flags(True, True)
assert win_gen[:6] == ['-Os', '-fno-strict-aliasing', '-fno-math-errno', '-Wno-return-type', '-Wno-unused-label',
                       '-fvisibility=hidden']
assert all(flag in win_gen for flag in ('-ffunction-sections', '-fdata-sections', '-flto=thin',
                                        '-enable-machine-outliner=always', '-fno-inline-functions',
                                        '-DDKB_FAST_FP', '-DDKB_FAST_FP_RN'))
assert all(flag in win_rt for flag in ('-O2', '-ffunction-sections', '-fdata-sections', '-D_WIN32_WINNT=0x0A00'))
assert all(flag in win_link for flag in ('-Wl,--strip-debug', '-Wl,--gc-sections', '-Wl,--icf=safe',
                                         '-flto=thin', '-Wl,--thinlto-jobs=12'))
v2_gen, v2_rt, _ = exe_size_opt.base_flags(False, True)
exe_size_opt.add_arch_flags(v2_gen, v2_rt, 'x86-64-v2')
assert v2_gen[-3:] == ['-include', 'simd_nofma.h', '-fdenormal-fp-math=dynamic']
assert v2_rt[-2:] == ['-march=x86-64-v2', '-fdenormal-fp-math=dynamic']
assert 'tools/exe_size_opt.py' in COMPILE_SOURCE_INPUTS
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for rel in COMPILE_SOURCE_INPUTS:
        path = root / rel
        if rel.endswith('.py'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('old', encoding='utf-8')
        else:
            path.mkdir(parents=True, exist_ok=True)
            (path / 'input.c').write_text('old', encoding='utf-8')
    layout = SimpleNamespace(root=root)
    before = source_key(layout, *COMPILE_SOURCE_INPUTS)
    (root / 'tools/exe_size_opt.py').write_text('changed flags', encoding='utf-8')
    assert before != source_key(layout, *COMPILE_SOURCE_INPUTS), 'optimization changes must invalidate compile cache'
if build_game.WIN and build_game.X86:
    assert '-Os' in build_game.GEN_FLAGS and '-O1' not in build_game.GEN_FLAGS
    for flags in (build_game.GEN_FLAGS, build_game.RT_FLAGS):
        assert '-ffunction-sections' in flags and '-fdata-sections' in flags
    for flag in ('-Wl,--strip-debug', '-Wl,--gc-sections', '-Wl,--icf=safe'):
        assert flag in build_game.LINK_FLAGS
    assert build_game.JOB_MEM == 1536 << 20
else:
    assert '-O1' in build_game.GEN_FLAGS
    assert build_game.JOB_MEM == 768 << 20
assert '-fno-math-errno' in build_game.GEN_FLAGS
assert '-fno-math-errno' in build_game.RT_FLAGS
if build_game.WIN and build_game.X86:
    assert '-DDKB_FAST_FP' in build_game.GEN_FLAGS and '-DDKB_FAST_FP_RN' in build_game.GEN_FLAGS
else:
    assert not any(flag.startswith('-DDKB_FAST_FP') for flag in build_game.GEN_FLAGS)
assert [name for name, _, _ in exe_size_experiment.PROFILES] == [
    'O2', 'Os', 'Oz', 'O2-ThinLTO', 'Os-ThinLTO']
for profile, _, thin_lto in exe_size_experiment.PROFILES:
    gen, runtime, link = exe_size_experiment.profile_flags(profile)
    assert runtime[0] == '-O2'
    assert gen[0] == ('-Os' if profile.startswith('Os') else '-Oz' if profile == 'Oz' else '-O2')
    assert ('-flto=thin' in gen) == thin_lto
    assert ('-flto=thin' in link) == thin_lto
    assert '-flto=thin' not in runtime
for path in ('installer/gui.py', 'installer/cli.py', 'installer/bananza.py', 'tools/build_game.py'):
    assert '--exe-size-experiment' not in (ROOT / path).read_text(encoding='utf-8'), path
print('GEN_FLAGS=' + ' '.join(build_game.GEN_FLAGS))
print('RT_FLAGS=' + ' '.join(build_game.RT_FLAGS))
print('LINK_FLAGS=' + ' '.join(build_game.LINK_FLAGS))
print(f'GEN_JOB_MEMORY_ESTIMATE_BYTES={build_game.JOB_MEM}')
print('ok')
