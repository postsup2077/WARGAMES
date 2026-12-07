; CHIRP.BIN  -  the WOPR's typing sound on the Apple's own speaker (no sound card needed)   (WARGAMES V1.0 BETA (2026-12-06))
; Loaded at $033F (page 3, free on DOS 3.3 / Applesoft) by HELLO.  Uses TONE, MUTE and DELAY in CLOCK.BIN.
;   POKE 831,1 : chirp on the line being typed (BASIC sets 0 while a speech card speaks it)
;   CALL 832   : after PRINTing one character: a 12 ms beep pitched by that character, then the rest of the
;                ~70 ms character time (both TONE voices on the same pitch and phase: a clean square wave); a space, a muted session or a speaking card get the plain pause.
        .org $033F
T1L     = $9443
T1H     = $9444
T2L     = $9445
T2H     = $9446
DURL    = $9447
DURH    = $9448
MUTE    = $944D
TONE    = $9440
DLYLO   = $9023
DLYHI   = $9024
DELAY   = $900C
CH      = $24
BASL    = $28
FLAG:   .byte 0
CHIRP:  LDA FLAG
        BEQ QUIET
        LDA MUTE
        BNE QUIET
        LDY CH
        BEQ QUIET
        DEY
        LDA (BASL),Y
        AND #$7F
        CMP #$21
        BCC QUIET
        SBC #$20
        LSR
        CLC
        ADC #20
        STA T1H
        STA T2H
        LDA #0
        STA T1L
        STA T2L
        STA DURH
        STA $06
        STA $07
        STA $08
        STA $09
        LDA #12
        STA DURL
        JSR TONE
        LDA #57
        BNE DLY
QUIET:  LDA #69
DLY:    STA DLYLO
        LDA #0
        STA DLYHI
        JMP DELAY
