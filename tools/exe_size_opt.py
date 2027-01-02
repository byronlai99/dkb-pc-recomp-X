"""Compiler and linker flags for the game's size and x86 FP/SIMD optimization configuration.

Keep this module independent of build_game.py so the Builder ships and hashes the exact optimization policy used by the
player's build. The Windows x86-64 defaults are the measured 113.6 MiB configuration.
"""


def base_flags(windows, x86):
    """Return fresh (generated-C, runtime, linker) flag lists for this platform."""
    gen = ['-O1', '-fno-strict-aliasing', '-fno-math-errno', '-Wno-return-type', '-Wno-unused-label',
           '-fvisibility=hidden']
    runtime = ['-O2', '-g', '-Wall', '-fno-strict-aliasing', '-fno-math-errno']
    if windows:
        runtime.append('-D_WIN32_WINNT=0x0A00')
        link = ['-fuse-ld=lld', '-Wl,--stack,16777216', '-Xlinker', '"--Map=$builddir/dkb.map"']
        if x86:
            gen[0] = '-Os'
            gen.extend(['-ffunction-sections', '-fdata-sections', '-flto=thin', '-mllvm',
                        '-enable-machine-outliner=always', '-fno-inline-functions', '-DDKB_FAST_FP',
                        '-DDKB_FAST_FP_RN'])
            runtime.extend(['-ffunction-sections', '-fdata-sections'])
            link.extend(['-Wl,--strip-debug', '-Wl,--gc-sections', '-Wl,--icf=safe', '-flto=thin',
                         '-Wl,--thinlto-jobs=12'])
    else:
        link = ['-fuse-ld=lld', '-no-pie', '-Wl,-z,noexecstack', "'-Wl,-rpath,$$ORIGIN'"]
    return gen, runtime, link


def add_arch_flags(gen, runtime, march):
    """Apply the existing x86 lowering contract, including the v2 no-FMA fallback."""
    gen.append('-march=' + march)
    if march.endswith('v2'):
        gen.extend(['-include', 'simd_nofma.h'])
    runtime.append('-march=' + march)
    # FPCR.FZ is MXCSR.DAZ on x86 (rt_fpcr_sync); prevent zero comparisons becoming bit tests.
    gen.append('-fdenormal-fp-math=dynamic')
    runtime.append('-fdenormal-fp-math=dynamic')
