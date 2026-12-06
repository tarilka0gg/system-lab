# thinkpad-tuning

Battery / power tuning of the ThinkPad T480 (i5-8350U, UHD 620, 2 × 24 Wh packs, Alpine 3.24, vxwm), 2026-11-29/30.
Everything below was measured on the machine. Package numbers come from RAPL / turbostat (the CPU's own meter); whole-laptop numbers come from the battery gauge while unplugged.

> The batteries were swapped/the controller was reflashed at a repair shop, so the gauge reports 1 cycle / 100 % health. Capacity numbers are therefore not trustworthy until a few full cycles have passed.

## Results

| | before | after |
|---|---|---|
| whole laptop, idle, screen 5 %, Wi-Fi on (battery gauge) | ~3.0–3.5 W (old settings, powerd off) | not yet re-measured on battery (was on AC all night) |
| CPU package, idle, lid closed (turbostat) | 0.72 W, PC10 0 % (powerd v1 with offline cores) | **0.23–0.24 W, PC10 ~89–91 %** |
| CPU package, light load (EPP) | 0.64 W (balance_performance) | **0.36 W** (balance_power) |
| fixed heavy job, package energy | 216 J (normal: bal_perf, 3.6 GHz, 25/29 W) | **123 J** (powersave: bal_power, 2.0 GHz, 9/15 W) — 1.6× slower |
| iGPU at full load | 8.0 W @ 1100 MHz | **2.9 W @ 700 MHz** (powersave cap) |

## Undervolt (MSR 0x150 mailbox)

- OC lock bit (MSR 0x194 bit 20) = 0, the BIOS (N24ET81W 1.56) accepts offsets.
- **Core and cache share one rail and must move together** ("who holds it" test at fixed 2 GHz: core −50 alone −17 mV, cache −50 alone ~0, both −50 → −41..−46 mV, −1.2 W). Core-only rows in `data/uv-thinkpad.csv` are marked invalid.
- Bracket (core = cache), y-cruncher all-core + single-core + idle per point: −70…−100 pass, **−110 kernel panic at idle**, −130 crashes earlier (stress-ng).
- **Final: core = cache = −85 mV**, long validation passed (30 min idle, 20 min y-cruncher all-core, 10 min single-core, 0 MCE). Under the 70 °C cap all-core goes 1.8 → 2.1 GHz.
- **iGPU plane: offset is ignored by this firmware** (fixed 700 MHz: 0 mV 2.87/2.88 W vs −80 mV 2.86/2.89 W). Stable to −80 but useless → GPU stays 0. Bracket stopped at −80.
- UNCORE / System Agent never touched (rule from victus-tuning).
- Crash signature on this machine: MCE `be00000000800400` (internal timer error) on CPU 0/3 printed at the next boot — unlike the Victus, MCE is a usable detector here.

## The big mistakes and finds

1. **Offlining cores blocks package C-states.** powerd v1 took cores 2+3 offline in powersave → PC2..PC10 all 0 %, package 0.72 W. All cores online → PC10 75–80 %, 0.28 W. `SAVE_OFFLINE_CPUS` is empty now. Do not re-enable.
2. **Runtime PM is essential**: all `power/control=on` → PC10 0 %, 1.17 W.
3. **btop is an EC interrupt storm**: ~14 GPE 0x16 (EC) interrupts/s from battery reads; paused → 0.4/s; costs ~0.06 W package plus EC power. Close btop on battery.
4. **KFENCE** (`toggle_allocation_gate`) ~10 wakeups/s → `kfence.sample_interval=0`.
5. Clock caps and EPP make **no difference at idle**; EPP is what matters at light load; caps matter for heavy load (energy optimum 1.6–2.0 GHz once the ~2.5 W platform baseline is counted).
6. The Thunderbolt controller sits behind root port 00:1d.0 with "ASPM not supported", but it does **not** block PC10. PCIe ASPM policy is BIOS-controlled (FADT), `pcie_aspm=force` deliberately not used.
7. Panel has no PSR (`i915_edp_psr_status`: No such device). DMC 1.4 loaded, DC6 reached. HuC left off (only helps encode; taints kernel).
8. T480 firmware throttles at 70 °C (TCC offset 30, the known DPTF issue). Left unchanged (user decision pending; it is a performance, not battery, question).

## What is installed on the thinkpad

| file | purpose |
|---|---|
| `/usr/local/sbin/powerd` + `/etc/init.d/powerd` + `/etc/powerd.conf` | profile daemon (see rules below) |
| `/usr/local/bin/powerctl` | `powerctl [status\|auto\|save\|normal]` |
| `/usr/local/bin/uvplane.py` | read/set core/gpu/cache offsets (refuses planes 3/4) |
| `/usr/local/bin/pcstate.py` | package/core C-state residency + package W over N seconds |
| `/usr/local/bin/batstat` | average draw on battery over the last N minutes + hours left |
| `/root/pwrlog.sh` | 10-second battery log → `/root/power-baseline.csv` |
| `/usr/local/bin/lidsleep` | `lidsleep off/on` (temporary, `/run` flag; handler patched, backup `handler.sh.bak`) |
| `/etc/sysctl.d/90-powersave.conf` | nmi_watchdog 0, watchdog 0, writeback 15 s |
| `/etc/modprobe.d/iwlwifi-powersave.conf` | iwlwifi power_save=1, iwlmvm power_scheme=3 (tested live with auto-rollback: OK) |
| GRUB cmdline | `workqueue.power_efficient=1 nmi_watchdog=0 nowatchdog block.events_dfl_poll_msecs=0 kfence.sample_interval=0` (backup `/etc/default/grub.bak`, `/boot/grub/grub.cfg.bak`) |
| `/etc/fstab` | root `noatime,commit=60` (backup `fstab.bak`) |

### powerd rules

- powersave at boot; on AC < 30 min → powersave; on AC ≥ 30 min → normal; unplugged → powersave after 60 s.
- always (both modes): USB/PCI/SATA-port runtime PM, SATA ALPM med_power_with_dipm, HDA power save, Wi-Fi power save, Wake-on-LAN off, NMI watchdog off, background daemons + IRQs + workqueues on core 0, undervolt −85/−85/0 re-applied every minute (it resets after suspend; verified 00:03 after a lid-sleep).
- powersave: EPP balance_power, PL1/PL2 9/15 W, CPU max 2.0 GHz, iGPU max+boost 700 MHz, writeback 60 s + laptop_mode.
- normal: EPP balance_performance, 25/29 W, 3.6 GHz, iGPU 1100 MHz, writeback 15 s.
- never touches screen brightness or Bluetooth (user rule).
- Known wart: restarting powerd resets the "on AC for N min" timer.

## Rollback

- `doas rc-service powerd stop; doas rc-update del powerd` and reboot (undervolt and all sysfs values reset on reboot).
- Undervolt only: set `UV_APPLY=no` in `/etc/powerd.conf`, restart powerd, then `doas /usr/local/bin/uvplane.py set 0 0; ... set 2 0` (or reboot).
- Boot options: `cp /etc/default/grub.bak /etc/default/grub && grub-mkconfig -o /boot/grub/grub.cfg`.
- Wi-Fi scheme: `rm /etc/modprobe.d/iwlwifi-powersave.conf`, reboot.

## Still open

- Re-measure whole-laptop idle **on battery** with everything active (needs one reboot for the boot options; then unplug ~5 min and run `doas batstat 5`).
- Suspend (S3) drain per hour.
- Battery charge thresholds (75/80) for battery lifespan — needs user approval (battery-controller write).
- r/thinkpad could not be read (Reddit blocks automated access; Redlib behind Anubis). Option: read it through the user's own Chrome.

## Data

- `data/uv-thinkpad.csv`, `data/uv-campaign.log` — CPU undervolt campaign
- `data/uv-gpu.csv`, `data/uv-gpu.log` — iGPU bracket (stopped at −80)
- `data/power-baseline.csv` — 10 s battery log (`ac,bat0_w,bat1_w,total_w,brightness`)
- `data/wifi-ps-test.log` — Wi-Fi power_scheme=3 live test

## December 2026: second round (12-01 … 12-06)

Machine is now booted with Limine (not GRUB), custom kernel, and Firefox 160 built from patched source. Everything below was measured on battery with the screen at 1 %.

### Results

| state | before | after |
|---|---|---|
| idle, screen on, 60 Hz | 2.4 W | 2.33 W (new kernel) |
| idle, screen on, 48 Hz | — | ~2.1 W (48 Hz now always on battery) |
| idle, screen off (idle dim/off) | 0.8 W | ~0.6 W, package 0.17 W, PC10 94 % |
| package wake groups / s | 22.9 | 8.6 (RCU_LAZY kernel) + pinning |
| EC (GPE 0x16) interrupts / s | ~7 | ~2 |
| YouTube 1080p fullscreen, Ambient off (Firefox) | 4.5 W | ~4.2 W (honest; see `firefox-patches/`) |

### Lessons / traps

- **Never disable devices in the T480 BIOS.** Thunderbolt disabled in BIOS = controller hidden but powered: +1.1 W. Card reader + fingerprint disabled: +0.3 W. Keep everything enabled (+ Thunderbolt BIOS Assist) and let powerd remove them on battery.
- 48 Hz is the panel's floor: a 40 Hz modeline is rejected by i915. Screen-on PC2 time is display fetch (19 % at 60 Hz, 15 % at 48 Hz); disabling C1–C6 does not change it. `teo` is worse than `menu`.
- EC interrupts came from software polling sysfs: homectl (thinkpad hwmon + battery, plus hwmon rediscovery every 60 s), `AC/online` (uncached `_PSR`) and a 1 s battery cache. `ec_read`/`acpi_ec_space_handler` ftrace with func_stack_trace finds the caller.
- `pcstate.py` itself causes one function-call IPI per CPU per read (MSR access) — don't count those as load.
- ssh + heredoc + single quotes can break out and run fragments locally: send patch scripts as files (`ssh host python3 - < file`).

### What changed (files in this folder)

- **Kernel** `vmlinuz-t480l`: `kernel/t480l-vs-t480n.config.diff` (RCU_EXPERT, RCU_NOCB_CPU + DEFAULT_ALL, RCU_LAZY, CAN off) + cmdline `pcie_port_pm=force` (`config/boot_limine.conf`). Old t480n stays as menu entry 2.
- **powerd** (`scripts/powerd`, `config/etc_powerd.conf`): fork-free timer-slack pass, iw/ethtool + pinning every 10 min, kthreads (RCU, kswapd, kcompactd) and session daemons pinned to core 0, 48 Hz always on battery, idle dim/off timeouts per AC state, AC state only re-read after an acpid event (`config/etc_acpi_handler.sh`) or once a minute and shared via `/run/powerd/ac`, 5-minute average draw for the bar (`/run/powerd/avg_uw`), lid-closed-with-audio = no suspend until 60 s of silence (`scripts/audio-playing`), power LED + lid dot off.
- **sysctl / modprobe**: `vm.stat_interval=10`, `compaction_proactiveness=0`, battery `cache_time=29000`, `video.brightness_switch_enabled=0`.
- **Bar** (`scripts/vxwm-status`): Bluetooth state from sysfs (no bluetoothctl/dbus), AC from powerd, averaged watts/time left.
- **Idle dimming** `src/idledim.c`: XScreenSaver events (no polling) dim to 1/4, DPMS turns the panel off.
- **Menus**: `scripts/rofi` wrapper + `scripts/waitrelease` (wait for the mouse release before the next rofi, otherwise the release closed the new menu).
- **Software Fn Lock**: `config/etc_keyd_default.conf`, `scripts/fnlock`, `config/etc_local.d_30-fnlock.start` (hardware Fn Lock off, keyd swaps, Super+Esc toggles, bar icon).
- **Messengers**: nchat static release; `scripts/chat` (xterm with sixel), `scripts/nchat-view` (chafa in-terminal pictures, `--probe=off`), `scripts/nchat-open`.
- **Gallery**: patched qimgv 1.0.2 (`qimgv-patches/`: folder previews, folder names on tiles, no file labels, fill-width grid; patch 1 is followed by a manual `foldergridview.cpp:310` style change before patches 2–4) — fork branch `tarilka0gg/qimgv:gallery-local`, upstream PR easymodo/qimgv#670 for folder previews. `scripts/gallery`, Mod+G in vxwm.
- **homectl** (server code, not here): EC-backed sensors cached ≥300 s and hwmon rediscovery every 10 min while no client is watching.

### Hardware plan (bought / planned)

- Panel Innolux **N140HCG-EQ1** (bought): 1500:1, 8-bit 100 % sRGB, DC dimming, panel logic 0.41 W vs 0.85 W for the stock LG LP140WF6-SPB7 → expected ≈ −0.44 W with the screen on. No PSR listed. Needs brackets (no screw tabs).
- Internal battery replaced 2026-12-06 (new pack, label 01AV421 / SB10K97578; gauge reports LGC 01AV420, 1 cycle). Rated 24 Wh, but holds **~26 Wh**: the first charge counted up to 26.6 Wh (111 %) before the gauge clamped it back to its factory full-charge value of 23.93 Wh at charge end, so "100 %" understates it until the gauge relearns. Charges at 24 W. External: 01AV424 24 Wh pack at 18.9 Wh (79 %). External **72 Wh 61++** (FRU 01AV427 / 01AV492 — *not* 01AV424) still planned. Runtime with both packs at the weekly average of 3.05 W: ~14 h.
- NVMe instead of the 2.5" Kingston A400 + caddy: ≈ −0.15 W and ≈ −60 g. Smart-card filler removed (−8 g, laptop 1644 g).

### Still open

- Measure the EQ1 panel (EDID, DPCD PSR caps, idle power) and the new batteries' real capacity after install.
- Left USB-C port has broken pins: socket replacement on the system board (no separate USB board on the T480).
