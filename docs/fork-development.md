# Fork development handoff

Updated 2027-01-01. Default branch: `dev`. Upstream: Lucas-blip-png/dkb-pc-recomp (`bananza`).

## Fork changes
- Reuse installed RomFS during updates.
- Build workflows manual; Content guard and Installer tests remain automatic.
- Windows Setup CI caching and single ZIP artifact: PR #5.
- Remove redundant downloaded LLVM archive after successful assembly when extracted stamp exists: PR #6.

## Upstream-owned features (historical validation)

Independent stick deadzones (#809), dynamic build workers (#811), and RenHDrum 0.9.1 (#854 via #856) are merged upstream and are no longer fork-specific features. Follow upstream implementations, including memory-aware worker limits and RenHDrum follow-up fixes. Do not reapply old fork patches.

### RenHDrum 0.9.1 historical validation

Issue #8 uses upstream commit `6a80e889a0071f1841a9cc9fe9fd3c2acaad5e7e`. The bridge retains DKB's live speaker volume and animation preset priority. Global trigger strength and sensitivity are live in Controls. Independent L2/R2 action strengths are applied first, then the bridge applies global strength once. Zero global strength releases force. The host attaches only player 1 to the bridge; player 2 and virtual Switch 2 pads keep their existing paths. The latest upstream trigger-release fix requires physical verification.

Installer pins cover Windows x64 and Linux x64/ARM64. The bridge checks the additive ABI and struct sizes, and rejects older libraries. The existing Windows Setup workflow remains manual and its cache keys and single-directory artifact layout are unchanged.

Windows x64 verification used [run 52885740454](https://github.com/byronlai99/dkb-pc-recomp-X/actions/runs/52885740454) at
`615f27e10132ed8b0e1ddcb9849bb56c22499c66`. The run was initiated by a temporary branch-only push trigger, removed after verification.
The setup assembly took about 18.4 seconds. Download, unpacked toolchain, SDL and translator caches all hit. The
Windows bridge, input action, SDL reference and installer tests passed. The uploaded artifact SHA-256 is
`2f08f51ac69407c858d35eeace1faac766b9b0caf5a32e053d7ec47430b691a3`; its ZIP integrity and Setup executable were checked.

A local Windows x64 runtime library build compiled 195 objects in 15.3 seconds using the Setup toolchain. The bridge
loaded the pinned 0.9.1 DLL and rejected 0.7.2. No game data or physical DualSense was used. USB and Bluetooth
haptics, speaker volume, action presets, pause/map release and hotplug still need hardware verification.


## Windows Setup CI
`gh workflow run dkb-setup-win-only.yml --repo byronlai99/dkb-pc-recomp-X --ref dev`

Artifact DKB-Setup-windows-only contains the Setup directory contents directly, not a nested release ZIP. Compression level 3; hidden files included. Keep all runtime dependencies.

Caches: pinned downloads v2 (SHA-256 checked on download/use), extracted LLVM/TclTk/uv, SDL installed outputs and stamp, NativeAOT EXE and identity keyed by source and SDK version, NuGet packages on translator rebuild. Cache scopes are branch-specific; first dev build may be cold. Do not reuse stale extracted caches across pin changes.

| Run | Seconds | Result |
|---|---:|---|
| 50952889690 original | 229 | pass |
| 50954123449 cold | 250 | pass |
| 50955280055 warm | 84 | pass |
| 50958514840 single ZIP warm | 78 | pass |
| 50959310898 dedup cold | 187 | pass |
| 50960216623 dedup warm | 88 | pass |

Warm cache bytes before: 441810708; after: 257831342 (excluding NuGet). About 421.3 to 245.9 MiB. No demonstrated speed gain from dedup alone. Old downloads-v1 caches can be removed with gh cache delete by ID after filtering exact prefix.

## Branch lifecycle
Completed squash-merged branches: feat/independent-stick-deadzones (#3), feat/dynamic-build-workers (#4), perf/setup-win-ci-cache (#5), perf/setup-cache-dedup (#6). Archive refs preserve original history after squash merges.

Archive inventory (2026-12-22):
- `archive/feat/independent-stick-deadzones`
- `archive/feat/dynamic-build-workers`
- `archive/perf/setup-win-ci-cache`
- `archive/perf/setup-cache-dedup`
- `archive/feature/recomp-host-menu-shortcut`
- `archive/feature/skip-ultrawide-layouts`
- `archive/perf/reuse-installed-romfs-057-test`

The last three legacy branches are archived by request, not certified as merged into dev. Merged upstream submission branches may be deleted. The RenHDrum feature history is retained at `archive/feat/renhdrum-091`. Remove obsolete active refs only after verifying ancestry or upstream acceptance.

## Local installer notes
Windows release_layout in installer/layout.py defaults to temp=root / 'build' if WIN else None. This is a committed fork default, including RAMDisk setups. POSIX retains the upstream default. Versioned launcher folders may lose incremental cache on update. Explicit --temp takes priority. --temp alone is not a GUI option; use --dest with CLI mode. Shader translation and warmup have separate worker controls; installer --jobs does not govern them.

## Next work
Benchmark dev cold/warm after cache population; inspect actual artifact contents and cache transfer/assembly/upload timing before further optimization. Keep upstream changes isolated from fork-specific CI.

## Upstream synchronization protection

Use a three-way merge from the actual common ancestor, not a wholesale upstream tree replacement. Preserve fork-specific changes in:
- `installer/layout.py`: Windows release-local build directory; retain upstream worker and POSIX logic.
- `.github/workflows/dkb-setup-win-only.yml` and `dkb-cache-keepalive.yml`: manual Setup, caches, single artifact and keepalive.
- `.github/workflows/dkb-macos.yml`, `dkb-release.yml`, `installer-tests.yml`: fork trigger policy.
- `AGENTS.md` and `docs/fork-development.md`: fork instructions and handoff.

Before updating dev, compare the proposed tree with both parents and inspect every fork-only change; verify the Windows layout default and CI settings. Do not blindly overwrite overlapping files. Upstream PR #854 was accepted via #856; retain upstream follow-up fixes. Physical Bluetooth HD haptics and adaptive triggers were confirmed on the earlier fork build; the latest upstream trigger-release fix still needs physical verification.
