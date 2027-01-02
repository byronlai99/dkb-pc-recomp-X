"""Differential UBFM/SBFM/BFM lowering against Unicorn; needs no game files."""
import random
import struct
import tempfile
from pathlib import Path

import unicorn
from unicorn import arm64_const as A

from common import BUF, BUF_SIZE, Emu, build_harness, diff_state, rand_x, rand_v, run_harness
from lifter import Lifter

CODE = 0x7210000000


def main():
    r = random.Random(0xB17F1E1D)
    cases, bodies, words = [], [], []
    # Cover all common aliases and shifts plus randomized extraction/insertion and wraparound masks.
    immediates = {(0, 0), (0, 7), (0, 15), (0, 31), (0, 63), (1, 0), (7, 0),
                  (31, 0), (63, 0), (31, 31), (63, 63), (32, 31), (63, 31)}
    immediates.update((r.randrange(64), r.randrange(64)) for _ in range(100))
    for sf in (0, 1):
        size = 64 if sf else 32
        edges_and_random = sorted((a, b) for a, b in immediates if a < size and b < size)
        # Exhaust BFM's immediate pairs. It includes BFI (imms < immr) and BFXIL
        # (imms >= immr), covering every immediate boundary without duplicating the larger SIMD matrix.
        for opc in (0, 1, 2):  # SBFM, BFM (BFI/BFXIL), UBFM
            valid = ((a, b) for a in range(size) for b in range(size)) if opc == 1 else edges_and_random
            for immr, imms in valid:
                rd, rn = 4, 7
                base = (0x93400000 if sf else 0x13000000) if opc == 0 else \
                    (0xB3400000 if sf else 0x33000000) if opc == 1 else \
                    (0xD3400000 if sf else 0x53000000)
                word = base | (immr << 16) | (imms << 10) | (rn << 5) | rd
                ins = Lifter(0, 'c').lift(word, CODE)
                bodies.append(ins.code)
                words.append(word)
                x = [rand_x(r) for _ in range(31)]
                # Exercise sign bits, zero, all ones, and mixed high/low patterns in source register.
                x[rn] = r.choice([0, 1, (1 << size) - 1, 1 << (size - 1),
                                  0x80000000FFFFFFFF, 0x7FFFFFFF80000000, rand_x(r)])
                if opc == 1:
                    x[rd] = r.choice([0, 1, (1 << size) - 1, 1 << (size - 1), rand_x(r)])
                cases.append((len(cases), 0, x, BUF + 0x800, r.getrandbits(4) << 28,
                              [rand_v(r) for _ in range(32)], False))

    with tempfile.TemporaryDirectory(prefix='dkb-bitfield-diff-') as td:
        work = Path(td)
        exe = build_harness(work, bodies, 4, '-march=x86-64-v2')
        image = work / 'code.bin'
        image.write_bytes(bytes(4))
        got, err = run_harness(exe, work, bytes(BUF_SIZE), cases, [(CODE, image)])
        if err:
            raise SystemExit(err)
        emu = Emu([(CODE, bytes(4))])
        for i, (word, case) in enumerate(zip(words, cases)):
            _, fpcr, x, sp, nzcv, v, _ = case
            emu.mu.mem_write(CODE, struct.pack('<I', word))
            emu.mu.ctl_remove_cache(CODE, CODE + 4)
            want = emu.run(CODE, fpcr, x, sp, nzcv, v)
            diff = diff_state(got[i], want + (0,), False, False)
            if diff:
                raise SystemExit(f'{word:08x}: {diff[:5]}')
    print(f'UBFM/SBFM/BFM (BFI/BFXIL alias regions) differential: {len(words)} encodings matched Unicorn')


if __name__ == '__main__':
    main()
