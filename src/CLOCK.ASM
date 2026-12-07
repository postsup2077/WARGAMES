; CLOCK.BIN  -  WOPR session clock, DEFCON strip and no-pause lock for WARGAMES   (WARGAMES V1.0 BETA (2026-12-06))
; Loaded at $8F00 (above HIMEM $8C00 and SPEECH at $8C00-$8EF2; the entry points start at $9000; below DOS buffers at $9600).
; BASIC entry points:
;   CALL 36864  INSTALL : hook the keyboard through DOS, arm RESET-reboot, start the clock
;   CALL 36867  ADDTICK : add MSPER milliseconds of elapsed time (called from long AI loops)
;   CALL 36870  REDRAW  : redraw the two status rows now
;   CALL 36873  HIDE    : stop drawing the status rows (clock keeps running)
; Data (POKE/PEEK from BASIC):
;   36880 ENABLED  36881 DEFCON  36882-4 ELAPSED H,M,S  36885-7 REMAIN H,M,S
;   36888 TIMEUP   36889 FIRED   36891-2 MSPER lo,hi   36893 REPS  36894 INNER
;   36895 VISIBLE  36896 CLICK
        .org $8F00
; ---------------------------------------------------------------- page $8F (free gap above SPEECH)
; FIRE2: time is up.  Whatever program is running (the theater games and RECOMMENDED TARGETS run with BASIC's
; program start moved to $4001, and the theater games lower HIMEM), put BASIC back to normal -- program at $0801,
; HIMEM and string space at $8C00 -- so DOS loads MAP where it belongs, then type the launch into BASIC.
FIRE2:  LDA #0
        STA $AA52
        STA $0800
        STA $73
        STA $6F
        LDA #$01
        STA $67
        LDA #$08
        STA $68
        LDA #$8C
        STA $74
        STA $70
        JSR $03EA
        LDA #<FIREBUF
        STA TXTPTR
        LDA #>FIREBUF
        STA TXTPTR+1
        JMP NEWSTT
; tokens  : PRINT : POKE 779,1 : PRINT CHR$(4);"RUN MAP"
FIREBUF: .byte $3A,$BA,$3A,$B9,$37,$37,$39,$2C,$31,$3A,$BA,$E7,$28,$34,$29,$3B,$22
        .byte $52,$55,$4E,$20,$4D,$41,$50,$22,$00,$00,$00
        .pad $9000
KBD     = $C000
KBDSTRB = $C010
SPKR    = $C030
CH      = $24
BASL    = $28
WNDBTM  = $23
RNDL    = $4E
RNDH    = $4F
TXTPTR  = $B8
REMSTK  = $F8
NEWSTT  = $D7D2
ROW22   = $0750
ROW23   = $07D0

        JMP INSTALL
        JMP ADDTICK
        JMP REDRAW
        JMP HIDE
        JMP DELAY
        .byte 0
ENABLED: .byte 0
DEFCON:  .byte 5
EH:      .byte 0
EM:      .byte 0
ES:      .byte 0
RH:      .byte 1
RM:      .byte 30
RS:      .byte 0
TIMEUP:  .byte 0
FIRED:   .byte 0
ACCLO:   .byte 0
MSPERLO: .byte 50
MSPERHI: .byte 0
REPS:    .byte 1
INNER:   .byte 86
VISIBLE: .byte 1
CLICK:   .byte 1
ACCHI:   .byte 0
SAVECH:  .byte 0
DLYLO:   .byte 0
DLYHI:   .byte 0
SPEEDOK: .byte 0
SAVEX:   .byte 0
TMP:     .byte 0
CNTLO:   .byte 0
CNTHI:   .byte 0
VBLOK:   .byte 0
LASTV:   .byte 0
FRMS:    .byte 30
STMS:    .byte 6
FAST:    .byte 0
LCOK:    .byte 0
PSRCLO:  .byte 0
PSRCHI:  .byte 0
PMONO:   .byte 0
UNPJMP:  JMP UNPACK

; ---------------------------------------------------------------- install
INSTALL: JSR SPEED
        LDA #<KEYIN
        STA $AA55
        LDA #>KEYIN
        STA $AA56
        JSR ARMRESET
        JSR LCPATCH
        LDA #1
        STA ENABLED
        STA VISIBLE
        LDA #0
        STA TIMEUP
        STA FIRED
        JSR REDRAW
        RTS

ARMRESET: LDA #<REBOOT
        STA $03F2
        LDA #>REBOOT
        STA $03F3
        LDA #$00
        STA $03F4
        RTS
REBOOT: JMP $C600

; SPEED: pick the 1 ms busy-loop constants (IIgs in fast mode runs about 2.6x)
SPEED:  LDA SPEEDOK
        BNE SP9
        LDA #1
        STA SPEEDOK
        STA REPS
        LDA #86
        STA INNER
        SEC
        JSR $FE1F
        BCS SP9
        LDA $C036
        BPL SP9
        LDA #3
        STA REPS
        STA FAST
        LDA #76
        STA INNER
SP9:    RTS

; DELAY: busy-wait DLYHI:DLYLO milliseconds, counting them on the clock
DELAY:  JSR SPEED
DL1:    LDA DLYLO
        ORA DLYHI
        BEQ DL9
        LDA DLYLO
        BNE DL2
        DEC DLYHI
DL2:    DEC DLYLO
        LDY REPS
DL3:    LDX INNER
DL4:    LDA TMP
        NOP
        DEX
        BNE DL4
        DEY
        BNE DL3
        LDA ENABLED
        BEQ DL1
        LDA #1
        LDX #0
        JSR ADDMS
        JMP DL1
DL9:    JMP RESYNC

; LCPATCH: copy the BASIC/monitor ROM into the language card and hook NEWSTT's
; per-statement Ctrl-C check (JSR $D858) to STMT, which keeps the clock running while
; BASIC computes and makes Ctrl-C a no-op.  Also disables the monitor's Ctrl-S pause.
LCPATCH: LDA LCOK
        BNE LC9
        LDA $FBB3
        CMP #$06
        BNE LCV
        LDA $FBC0
        BEQ LCV
        LDA #1
        STA VBLOK
LCV:    LDA $06
        PHA
        LDA $07
        PHA
        LDA $C081
        LDA $C081
        LDA #0
        STA $06
        LDA #$D0
        STA $07
        LDY #0
LC1:    LDA ($06),Y
        STA ($06),Y
        INY
        BNE LC1
        INC $07
        BNE LC1
        LDA #<STMT
        STA $D7D6
        LDA #>STMT
        STA $D7D7
        LDA #$00
        STA $FB82
        LDA $C080
        PLA
        STA $07
        PLA
        STA $06
        LDA $D7D6
        CMP #<STMT
        BNE LCNO
        LDA $D7D7
        CMP #>STMT
        BNE LCNO
        LDA #1
        STA LCOK
LC9:    RTS
LCNO:   LDA $C082
        RTS

; STMT: once per BASIC statement (in place of the Ctrl-C check)
STMT:   LDA ENABLED
        BEQ ST9
        LDA VBLOK
        BEQ ST5
        LDA $C019
        AND #$80
        CMP LASTV
        BEQ ST8
        STA LASTV
        CMP #$80
        BNE ST8
        LDA FRMS
        LDX FAST
        BEQ ST6
        LDA #17
ST6:    LDX #0
        JSR ADDMS
        JMP ST8
ST5:    LDA STMS
        LDX #0
        JSR ADDMS
ST8:    LDA TIMEUP
        BEQ ST9
        LDA FIRED
        BNE ST9
        JMP FIRE
ST9:    RTS

; RESYNC: forget the VBL level (called when leaving our own timed loops)
RESYNC: LDA VBLOK
        BEQ RS9
        LDA $C019
        AND #$80
        STA LASTV
RS9:    RTS

; UNPACK: expand a zero-run packed HGR picture at PSRC into $2000-$3FFF.
; Codes: nonzero byte = literal; 0,n = n zero bytes.  PMONO=1: mono cleanup (MONOFX).
UNPACK: LDX #3
UP0:    LDA $06,X
        PHA
        DEX
        BPL UP0
        LDA PSRCLO
        STA $06
        LDA PSRCHI
        STA $07
        LDA #0
        STA $08
        LDA #$20
        STA $09
UP1:    LDA $09
        CMP #$40
        BCS UP9
        LDY #0
        LDA ($06),Y
        JSR UPINC
        CMP #0
        BEQ UP4
        LDX PMONO
        BEQ UP2
        JSR MONOFX
UP2:    LDY #0
        STA ($08),Y
        JSR UPDST
        JMP UP1
UP4:    LDA ($06),Y
        JSR UPINC
        TAX
UP5:    LDA #0
        LDY #0
        STA ($08),Y
        JSR UPDST
        LDA $09
        CMP #$40
        BCS UP9
        DEX
        BNE UP5
        JMP UP1
UP9:    LDX #0
UP10:   PLA
        STA $06,X
        INX
        CPX #4
        BCC UP10
        RTS
UPINC:  INC $06
        BNE UPI9
        INC $07
UPI9:   RTS
UPDST:  INC $08
        BNE UPD9
        INC $09
UPD9:   RTS

HIDE:   LDA #0
        STA VISIBLE
        RTS

; ---------------------------------------------------------------- keyboard input
KEYIN:  STA SAVECH
        STX SAVEX
        LDA VISIBLE
        BEQ KLOOP
        LDA WNDBTM
        CMP #23
        BCC KLOOP
        LDA #22
        STA WNDBTM
KLOOP:  INC RNDL
        BNE K1
        INC RNDH
K1:     LDY REPS
K2:     LDX INNER
K3:     LDA KBD
        BMI KGOT
        DEX
        BNE K3
        DEY
        BNE K2
        LDA ENABLED
        BEQ KLOOP
        LDA #1
        LDX #0
        JSR ADDMS
        JMP KLOOP
KGOT:   STA KBDSTRB
        CMP #$83
        BEQ KLOOP
        CMP #$9B
        BNE KGOK
        JSR PAUSE
        JMP KLOOP
KGOK:
        PHA
        LDA SAVECH
        LDY CH
        STA (BASL),Y
        JSR RESYNC
        LDX SAVEX
        PLA
        RTS

; ---------------------------------------------------------------- BASIC hook for long computations
ADDTICK: INC CNTLO
        BNE AT1
        INC CNTHI
AT1:    LDA ENABLED
        BEQ AT9
        LDA MSPERLO
        LDX MSPERHI
        JSR ADDMS
AT9:    RTS

; ADDMS: add A (lo) X (hi) milliseconds; one second per 1000 ms
ADDMS:  CLC
        ADC ACCLO
        STA ACCLO
        TXA
        ADC ACCHI
        STA ACCHI
AM1:    LDA ACCHI
        CMP #>1000
        BCC AM9
        BNE AM2
        LDA ACCLO
        CMP #<1000
        BCC AM9
AM2:    SEC
        LDA ACCLO
        SBC #<1000
        STA ACCLO
        LDA ACCHI
        SBC #>1000
        STA ACCHI
        JSR SECOND
        JMP AM1
AM9:    LDA TIMEUP
        BEQ AM10
        LDA FIRED
        BNE AM10
        JMP FIRE
AM10:   RTS

; one second: elapsed up, remaining down, tick, redraw
SECOND: INC ES
        LDA ES
        CMP #60
        BCC S2
        LDA #0
        STA ES
        INC EM
        LDA EM
        CMP #60
        BCC S2
        LDA #0
        STA EM
        LDA EH
        CMP #99
        BCS S2
        INC EH
S2:     LDA RH
        ORA RM
        ORA RS
        BEQ S9
        DEC RS
        BPL S8
        LDA #59
        STA RS
        DEC RM
        BPL S8
        LDA #59
        STA RM
        DEC RH
S8:     LDA RH
        ORA RM
        ORA RS
        BNE S9
        LDA #1
        STA TIMEUP
S9:     LDA CLICK
        BEQ S10
        JSR TICK
S10:    JSR REDRAW
        RTS


; time is up: leave whatever BASIC was doing and run the big board
FIRE:   LDA #1
        STA FIRED
        LDX REMSTK
        TXS
        JMP FIRE2

; ---------------------------------------------------------------- status rows
; row 22:  " ELAPSED 00:00:00     REMAINING 01:30:00 "
; row 23:  " DEFCON  5  4  3  2  1      WOPR ONLINE  "
REDRAW: LDA VISIBLE
        BNE RD0
        RTS
RD0:    LDY #39
RD1:    LDA TEMPL22,Y
        STA ROW22,Y
        LDA TEMPL23,Y
        STA ROW23,Y
        DEY
        BPL RD1
        LDY #9
        LDA EH
        JSR PUT2
        LDY #12
        LDA EM
        JSR PUT2
        LDY #15
        LDA ES
        JSR PUT2
        LDY #32
        LDA RH
        JSR PUT2
        LDY #35
        LDA RM
        JSR PUT2
        LDY #38
        LDA RS
        JSR PUT2
; DEFCON: levels 5..1 at columns 8,11,14,17,20; current one inverse with its neighbours
        LDA DEFCON
        CMP #1
        BCC RD9
        CMP #6
        BCS RD9
        STA TMP
        LDA #5
        SEC
        SBC TMP
        STA TMP
        ASL
        CLC
        ADC TMP
        CLC
        ADC #8
        TAY
        LDX #3
RD2:    LDA ROW23,Y
        AND #$3F
        STA ROW23,Y
        INY
        DEX
        BNE RD2
RD9:    RTS

; PUT2: two decimal digits of A at ROW22,Y
PUT2:   LDX #$B0
P1:     CMP #10
        BCC P2
        SBC #10
        INX
        JMP P1
P2:     ORA #$B0
        STA ROW22+1,Y
        TXA
        STA ROW22,Y
        RTS

TEMPL22: .byte " ELAPSED 00:00:00     REMAINING 00:00:00"
TEMPL23: .byte " DEFCON  5  4  3  2  1     WOPR ONLINE  "


; ---------------------------------------------------------------------------------
; TONE: telephone sounds on the one-bit speaker.  Two square waves at F1 and F2 are
; mixed on three levels: both high or both low holds the speaker there, and when they
; differ it toggles every sample, which averages to the middle level (a 6.7 kHz carrier).
; Fixed 76-cycle sample loop plus 1 ms bookkeeping (13.2 kHz); phase increment = Hz * 4.979.
;   CALL 37952  TONE  : play T1 (lo,hi) + T2 (lo,hi) for DUR (lo,hi) ms.  T2 = 0: one tone
;   CALL 37961  DIGIT : play touch-tone key DIG (0-9, 10 = *, 11 = #) for DUR ms
;   37955-6 T1   37957-8 T2   37959-60 DUR   37964 DIG   37965 MUTE (1 = silent: TONE and DIGIT return at once)
; The time is added to the session clock; on a IIgs the CPU drops to 1 MHz while it plays.
        .pad $9440
ZA1L    = $06
ZA1H    = $07
ZA2L    = $08
ZA2H    = $09
TONEJ:  JMP TONE
T1L:    .byte 0
T1H:    .byte 0
T2L:    .byte 0
T2H:    .byte 0
DURL:   .byte 0
DURH:   .byte 0
DIGJ:   JMP DIGIT
DIG:    .byte 0
MUTE:   .byte 0
A1L:    .byte 0
A1H:    .byte 0
A2L:    .byte 0
A2H:    .byte 0
LASTB:  .byte 0
MSL:    .byte 0
MSH:    .byte 0
SV36:   .byte 0
DIGIT:  LDX DIG
        CPX #12
        BCS TN9
        LDA ROWL,X
        STA T1L
        LDA ROWH,X
        STA T1H
        LDA COLL,X
        STA T2L
        LDA COLH,X
        STA T2H
TONE:   LDA MUTE
        BEQ TN0
TN9:    RTS
TN0:    JSR SPEED
        LDA DURL
        STA MSL
        LDA DURH
        STA MSH
        ORA MSL
        BEQ TN9
        LDA FAST
        BEQ TN1
        LDA $C036
        STA SV36
        AND #$7F
        STA $C036
TN1:    LDX #13
TNS:    CLC
        LDA ZA1L
        ADC T1L
        STA ZA1L
        LDA ZA1H
        ADC T1H
        STA ZA1H
        CLC
        LDA ZA2L
        ADC T2L
        STA ZA2L
        LDA ZA2H
        ADC T2H
        STA ZA2H
        EOR ZA1H
        BMI TND
        LDA ZA1H
        AND #$80
        CMP LASTB
        BEQ TNQ
        STA LASTB
        BIT SPKR
        JMP TNN
TNQ:    NOP
        NOP
        BIT ZA1L
        JMP TNN
TND:    LDA LASTB
        EOR #$80
        STA LASTB
        BIT SPKR
        NOP
        NOP
        JMP TNN
TNN:    DEX
        BNE TNS
        LDA MSL
        BNE TN2
        DEC MSH
TN2:    DEC MSL
        LDA MSL
        ORA MSH
        BNE TN1
        LDA FAST
        BEQ TN3
        LDA SV36
        STA $C036
TN3:    LDA ENABLED
        BEQ TN8
        LDA DURL
        LDX DURH
        JSR ADDMS
TN8:    JMP RESYNC
ROWL:   .byte 77,142,142,142,250,250,250,146,146,146,77,77
ROWH:   .byte 18,13,13,13,14,14,14,16,16,16,18,18
COLL:   .byte 252,132,252,186,132,252,186,132,252,186,132,186
COLH:   .byte 25,23,25,28,23,25,28,23,25,28,23,28

; ---------------------------------------------------------------------------------
; PAUSE: Esc at any keyboard wait once logged on to the WOPR (the clock, if running, stops).  The bottom row
; shows PAUSED in inverse and the clock stops; any key restores the row and the clock
; carries on from where it stopped.  That key is swallowed, not passed to the game.
PAUSE:  LDY #39
PS1:    LDA ROW23,Y
        STA PSAVE,Y
        LDA PMSG,Y
        STA ROW23,Y
        DEY
        BPL PS1
PS2:    LDA KBD
        BPL PS2
        STA KBDSTRB
        LDY #39
PS3:    LDA PSAVE,Y
        STA ROW23,Y
        DEY
        BPL PS3
        JSR REDRAW
        JMP RESYNC
PMSG:   .byte 32,32,32,16,1,21,19,5,4,46,32,32,16,18,5,19,19,32,1,14,25,32,11,5,25,32,20,15,32,18,5,19,21,13,5,46,32,32,32,32
PSAVE:  .res 40

; TICK: an audible click each second; in the last five minutes a longer, harsher one
TICK:   LDX #4
        LDA RH
        BNE TK1
        LDA RM
        CMP #5
        BCS TK1
        LDX #14
TK1:    BIT SPKR
        LDY #24
TK2:    DEY
        BNE TK2
        DEX
        BNE TK1
        RTS

; MONOFX: for a monochrome monitor, close one-dot gaps inside a byte so colored lines (every
; other dot) read as solid one-pixel lines, without thickening them; two-dot white lettering
; stays bold, so labels stand out from the outlines.
MONOFX: STA TMP
        AND #$7F
        LSR
        STA UTMP
        LDA TMP
        ASL
        AND UTMP
        ORA TMP
        RTS
UTMP:   .byte 0
