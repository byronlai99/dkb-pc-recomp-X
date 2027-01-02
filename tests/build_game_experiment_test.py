"""Verify default Windows x64 optimization flags and absence of public experiment switches."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import build_game
import exe_size_experiment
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
