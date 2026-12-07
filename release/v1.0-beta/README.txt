WARGAMES v1.0 BETA
A WOPR terminal for the Apple II
Developed for the Apple II by Jon Milano (2026). Dedicated to John Badham.
Release date: December 6, 2026

WHAT THIS IS
Break into the school records, find the WOPR, and play its fifteen games
until Joshua learns the only winning move. Applesoft BASIC and 6502 machine
code on a DOS 3.3 disk, for the Apple II Plus, IIe, IIc and IIgs.

A fan project inspired by the film WarGames (1983). It is not affiliated
with or endorsed by the film's owners. The maps are drawn from
public-domain Natural Earth data; the school, students, courses and
wording are original.

THE TWO DISKS
  GAME disk    Boot this one to play.
  SOURCE disk  Every BASIC program with its full comments, plus the clock
               and sound machine code as text files. Boot it for a menu,
               LOAD a program and LIST it, or RUN SHOW to page through
               CLOCK.ASM or CHIRP.ASM. It is for reading, not playing.

QUICK START
  1. Put the GAME disk in drive 1 (slot 6) and turn the Apple on.
  2. Press any key at the title to dial out, or Esc for setup
     (display color or green, speech card, or silent).
  3. Follow the screen. The Play Guide (in Docs) covers everything, and
     its Secrets section has the passwords if you get stuck.

WHICH FOLDER
  Apple II Plus, Apple IIe, Apple IIc, Apple IIgs
      The same two disks in the two most useful formats (.dsk and .woz),
      with notes for that machine. The disks are identical in every
      folder: one build runs on all four machines.
  All Formats
      Both disks as .dsk, .do, .po, .nib and .woz.
  Docs
      Play Guide, QC Report and Playtest Report 2 as PDFs, plus an offline
      copy of the storyboard (open Storyboard/index.html in a browser).
  Source
      The commented Applesoft BASIC and 6502 assembly source as text.
  Audio
      A recording of the Apple speaker while Joshua types his greeting.

WHICH DISK FORMAT
  .dsk / .do  DOS 3.3 sector order. Works almost everywhere: AppleWin,
              Virtual ][, MAME, Floppy Emu, and ADTPro to write a real
              5.25-inch floppy. Start here.
  .woz        A bit-level image with real sync bytes. Best for Applesauce
              (writing a real floppy) and for emulators and drive
              emulators that read WOZ.
  .nib        Raw nibble tracks, for older emulators.
  .po         ProDOS sector order, for tools that expect it. The disk
              inside is still DOS 3.3.
Every image was decoded back to sectors and checked against the .dsk.

WHAT'S NEW SINCE THE LAST BUILD
  - The countdown is 20 minutes.
  - The setup screen saves the WOPR's name for the logon.
  - Look up any student by FIRST LAST name; each gets a random profile.
  - Sound on the Apple's own speaker with no card: a chirp for every
    character Joshua types, phone tones, the clock tick, the DEFCON
    klaxon, and rumbles for strikes and battles. Setup choice 5 is silent.
  - Fighter Combat and Desert Warfare rebuilt on real doctrine of the era:
    parking on the sites now loses; sound tactics win.
  - Joshua plays chess 15 to 20 percent faster with exactly the same moves.

KNOWN LIMITS (BETA)
  - Tested in emulation on all four machines (see the QC Report). The
    speaker sounds were measured from the emulated speaker and still
    need a listen on real hardware.
  - On the II Plus and IIc the clock estimates time while Joshua thinks,
    so it can run a little slow during long chess or gin turns.
  - Votrax speech needs a real serial card and was not exercised in
    testing.

CHECKSUMS (MD5)
  WARGAMES_v1.0_Beta_Game.dsk          c5286acf770b0df87e7bf2438ba02771
  WARGAMES_v1.0_Beta_Source.dsk        e44cbb5e5e785cba5b35dbbdb1e138fd

CHECKSUMS (SHA-256), every image in All Formats
  WARGAMES_v1.0_Beta_Game.do           51a8624ff82890255dc54d0ceb12f74266c084d21f8dfa544f3c279ec1e2cb98
  WARGAMES_v1.0_Beta_Game.dsk          51a8624ff82890255dc54d0ceb12f74266c084d21f8dfa544f3c279ec1e2cb98
  WARGAMES_v1.0_Beta_Game.nib          e7fc5d51ef8e80e7b313e1918e5b1ea40bd6de654d8e53c0341a844474a72748
  WARGAMES_v1.0_Beta_Game.po           5f82d7d4207c9c41b6557aaeb9db81c7c5c14b392130a3d15b0841e8b07ac784
  WARGAMES_v1.0_Beta_Game.woz          d9591c2874659058197094df1fe16a918d118df608a5dd7f307c7f2a9767f1d3
  WARGAMES_v1.0_Beta_Source.do         46a84956b76148f4b50df967ade8a3cf6d385bce9b8fd883915dacbfd1454c34
  WARGAMES_v1.0_Beta_Source.dsk        46a84956b76148f4b50df967ade8a3cf6d385bce9b8fd883915dacbfd1454c34
  WARGAMES_v1.0_Beta_Source.nib        37ac1e3fcfb9a4db51425117c6fc35ba21217e86c2bd740381df10ef93246d5a
  WARGAMES_v1.0_Beta_Source.po         37bc44aa6f8d5ed6dc9c95584d5eb9f551b6731b798a847f11e5b4228bc4704f
  WARGAMES_v1.0_Beta_Source.woz        f8e1731ac4120a1dcffedc0b73c9a3bd71445445fdd8376e16ba9cf681974c0b

MORE
  Storyboard online: https://claude.ai/artifact/KSvDDvZ3HVtgkP6h3xwXcD
  (private to its owner unless shared; the offline copy is in Docs/Storyboard)
