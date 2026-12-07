# Third-party material and notices

The copyright notice in [LICENSE](LICENSE) covers Jon Milano's own work. The
items below are not his, or are deliberately left out.

## Included

**Apple DOS 3.3.** Every disk image in `release/` and `base/` carries Apple's
DOS 3.3 on its boot tracks and in its DOS image, so the disks boot on a real
Apple II or in an emulator. DOS 3.3 is the property of Apple. It is included
only so the game runs, and LICENSE does not claim it. The boot tracks were
written by an unmodified DOS 3.3 System Master (INIT HELLO).

**Map data.** The world and theater maps are drawn from Natural Earth data,
which is in the public domain.

## Not included

**Apple ROMs.** The test emulator in `tools/` needs an Apple IIe (enhanced)
ROM image at `tools/iie_enh.rom`. Apple's ROMs are copyrighted and are not in
this repository. Supply one you are entitled to use. `.gitignore` blocks ROM
files so one is never committed by accident.

**6502 functional test suite.** The emulator's CPU core was checked against
Klaus Dormann's open-source 6502/65C02 functional tests during development.
They are available from their author and are not included here.

## The film

WARGAMES is a fan project inspired by the 1983 film *WarGames*. It is not
affiliated with, sponsored by or endorsed by the film's owners. The film's
title, characters and names belong to their respective owners. The school,
students, courses, artwork, game rules and on-screen wording in this project
are original.
