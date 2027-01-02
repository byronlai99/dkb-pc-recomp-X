# Windows x64 optimized Setup

Windows x64 builds now default to generated C O2, function/data sections, debug stripping, GC sections and safe ICF. No profile switch is exposed by Setup or the Builder. `-fno-math-errno` is in both generated and runtime compile flags. O2 worker scheduling reserves twice the O1 per-job memory estimate.

The lifter emits direct shifts and masks for common UBFM/SBFM aliases. Runtime SIMD changes include XMM scalar/transfer paths, scalar and pair loads, vector writes with upper-lane zeroing, and alias-safe views; the existing non-x86 and no-FMA paths remain. `DKB_FAST_FP` and `DKB_FAST_FP_RN` are tested as separate compile-time variants, but are not enabled by default until their ARM-reference differential suite passes. Strict FP semantics remain the default, including guest FPCR rounding, NaNs, signed zero, denormals and saturation.

Lifter and code-generator source changes participate in the installer lift key, and runtime/header source changes participate in compile keys and Ninja dependencies. The workflow runs no-game UBFM/SBFM and FP/SIMD differential cases, builds synthetic PE comparisons and packages a Windows x64 Setup. Its sample sizes are not full-game EXE size claims; full-game size, runtime performance and gameplay need the player's game data and must be measured on that PC.
