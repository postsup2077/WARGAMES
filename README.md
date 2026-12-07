# WARGAMES for the Apple II

**v1.0 Beta** · December 6, 2026 · by Jon Milano

Copyright (c) 2026 Jon Milano. All rights reserved. See [LICENSE](LICENSE).
This is not open source: no permission to copy, modify or share is granted.

A WOPR terminal for the Apple II. Break into the school records, find the
WOPR, and play its fifteen games until Joshua learns the only winning move.
Applesoft BASIC and 6502 machine code on a DOS 3.3 disk. One build runs on the
Apple II Plus, IIe, IIc and IIgs. Keyboard only, entirely text and Apple
graphics, with sound from the Apple's own speaker and optional speech cards.

A fan project inspired by the 1983 film. See [NOTICE.md](NOTICE.md).

## Play it

Boot `release/v1.0-beta/WARGAMES_v1.0_Beta_Game.dsk` in drive 1, slot 6.

| Format | Use it for |
|---|---|
| `.dsk` / `.do` | DOS 3.3 sector order. AppleWin, Virtual ][, MAME, Floppy Emu, ADTPro. Start here. |
| `.woz` | Bit-level image. Applesauce, and emulators that read WOZ. |
| `.nib` | Raw nibble tracks, for older emulators. |
| `.po` | ProDOS sector order, for tools that expect it. The disk is still DOS 3.3. |

The **Source** disk holds every BASIC program with its full comments, plus the
6502 source as text. Boot it for a menu. It is for reading, not playing.

Machine notes are in `release/v1.0-beta/notes/`. The full Play Guide is in
`docs/`; its Secrets section has the passwords.

| File | MD5 |
|---|---|
| `WARGAMES_v1.0_Beta_Game.dsk` | `c5286acf770b0df87e7bf2438ba02771` |
| `WARGAMES_v1.0_Beta_Source.dsk` | `e44cbb5e5e785cba5b35dbbdb1e138fd` |

## What's here

```
src/        Applesoft BASIC (*.BAS), 6502 assembly (*.ASM), assembled
            machine code (*.BIN) and packed map pictures (*.PIC)
tools/      Disk builders, 6502 assembler, test emulator and QC suite
base/       The clean DOS 3.3 disk the builders write onto
release/    v1.0 Beta disks in every format, with machine notes
docs/       Play Guide, QC Report, Playtest Report 2, storyboard
audio/      The Apple speaker recorded while Joshua types his greeting
```

Program flow: HELLO loads SPEECH, CLOCK and CHIRP and runs TITLE. TITLE runs
SCHOOL (or the setup in WARGAMES when Esc is pressed). SCHOOL runs WARGAMES.
WARGAMES runs the card and board games, WARZONE (the theater games), TARGETS
and MAP (the big board and credits); each runs WARGAMES again when it ends.

## Build the disks

Python 3, no other dependencies.

```sh
python3 tools/asm6502.py src/CLOCK.ASM src/CLOCK.BIN    # only if you changed the 6502
python3 tools/asm6502.py src/CHIRP.ASM src/CHIRP.BIN
python3 tools/mk_clean.py  base/WARGAMES_clean0.dsk src GAME.dsk
python3 tools/mk_source.py base/WARGAMES_clean0.dsk src SOURCE.dsk
python3 tools/mk_images.py GAME.dsk   WARGAMES_v1.0_Beta_Game
python3 tools/mk_images.py SOURCE.dsk WARGAMES_v1.0_Beta_Source
```

The Game disk strips comment text to fit (each program keeps its title line);
the Source disk keeps every comment. Built from this repository as committed,
the assembler reproduces both `.BIN` files and both `.dsk` files match the
release checksums above, byte for byte.
`mk_images.py` writes `.do`, `.po`, `.nib` and `.woz` and decodes each one
back to sectors to check it.

## Test

`tools/a2emu.c` is a headless Apple II emulator (65C02, IIe memory, Disk II at
the nibble level) driven from Python. It needs an Apple IIe enhanced ROM image
at `tools/iie_enh.rom`, which is not included (see NOTICE.md).

```sh
gcc -O2 -shared -fPIC -o tools/liba2emu.so tools/a2emu.c
A2MODEL=iie python3 tools/run_matrix.py GAME.dsk matrix.json  # scenario matrix
A2MODEL=iie python3 tools/beta_full.py GAME.dsk out            # one full playthrough
python3 tools/wzsim.py 300                                     # theater balance model
```

`A2MODEL` is `iie`, `iiplus`, `iic` or `iigs`. The QC Report in `docs/` lists
every suite and its results for v1.0 Beta.

## Known limits (beta)

- Tested in emulation on all four machines. The speaker sounds still need a
  listen on real hardware.
- On the II Plus and IIc the clock estimates time while Joshua thinks, so it
  can run a little slow during long chess or gin turns.
- Votrax speech needs a real serial card and was not exercised in testing.

## Copyright

Copyright (c) 2026 Jon Milano. All rights reserved. No part of this
repository may be copied, modified or distributed without written permission.
Third-party material is listed in [NOTICE.md](NOTICE.md).
