"""The named Windows x64 EXE-size profiles must add only their documented flags."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import build_game  # noqa: E402

base_gen, base_rt, base_link, base_win = (list(build_game.GEN_FLAGS), list(build_game.RT_FLAGS),
                                          list(build_game.LINK_FLAGS), build_game.WIN)
try:
    build_game.WIN = True
    expected = {
        'A': (False, False, False, False),
        'B': (True, False, False, False),
        'C': (True, True, True, False),
        'D': (True, True, True, True),
        'E': (True, True, True, True),
    }
    for profile, (strip, sections, gc, icf) in expected.items():
        build_game.GEN_FLAGS = list(base_gen)
        build_game.RT_FLAGS = list(base_rt)
        build_game.LINK_FLAGS = list(base_link)
        build_game.configure_exe_size_experiment(profile)
        assert ('-Wl,--strip-debug' in build_game.LINK_FLAGS) == strip, profile
        assert ('-Wl,--gc-sections' in build_game.LINK_FLAGS) == gc, profile
        assert ('-Wl,--icf=safe' in build_game.LINK_FLAGS) == icf, profile
        for flags in (build_game.GEN_FLAGS, build_game.RT_FLAGS):
            assert ('-ffunction-sections' in flags) == sections, profile
            assert ('-fdata-sections' in flags) == sections, profile
        assert ('-O2' in build_game.GEN_FLAGS) == (profile == 'E'), profile
    try:
        build_game.configure_exe_size_experiment('F')
    except ValueError:
        pass
    else:
        raise AssertionError('an unknown experiment profile must fail')
finally:
    build_game.GEN_FLAGS, build_game.RT_FLAGS, build_game.LINK_FLAGS, build_game.WIN = (
        base_gen, base_rt, base_link, base_win)
print('ok')
