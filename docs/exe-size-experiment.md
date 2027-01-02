# Windows x64 EXE-size experiment Setup

The experimental DKB-Setup package includes named build profiles for a full Windows x64 game build. It does not include
game data. Give the same legal game source and build inputs to each run, and use a separate destination per profile to
keep the baseline EXE and save data intact.

Run the bundled Python from the Setup folder, for example:

```powershell
.\python\python.exe -I -m installer --game bananza --nup D:\Game\game.nup --dest D:\Builds\dkb-profile-D --exe-size-experiment D
```

The setup CLI also accepts a folder with `exefs/` and `romfs/` using `--source`. Profile A is the baseline and is the
default. B adds debug stripping. C adds function/data sections and garbage collection. D adds safe ICF. E adds O2 for
generated C. Each profile includes all preceding profile changes. The profile is part of the compile cache key, so a
changed profile rebuilds the EXE. The generated-C setting does not change runtime optimization flags.

The manual `Windows x64 EXE size experiment` workflow measures only a checked-in C/C++ sample. Its sample size changes
must not be presented as full-game size changes. Full-game PE size, compile/link time, memory, startup, shader reuse,
gameplay, map smoothness and controller behavior require separate measurements from actual Windows x64 game builds.
