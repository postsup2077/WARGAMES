/* a2emu.c - headless Apple IIe (enhanced) emulator for automated QC of WARGAMES.
 * 65C02 CPU, IIe MMU (aux mem, LC, 80-col switches), Disk II at nibble level (slot 6),
 * keyboard queue, Applesoft error trap.  Built as a shared lib, driven from Python.
 * The Disk II boot PROM is replaced by a two-entry high-level trap ($C600 boot0, $C65C sector read).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32;

/* ---------------- state ---------------- */
static u8 rom[16384];          /* $C000-$FFFF */
static u8 mainram[65536], auxram[65536];
static u8 lcmain[2][4096], lcaux[2][4096]; /* $D000 banks 1/2 (main/aux) ; $E000-$FFFF use mainram/auxram */
static u8 slot6[256];
static u8 nib[35][6656]; static int niblen = 6656;
/* switches */
static int model = 0;            /* 0 IIe enhanced, 1 II Plus, 2 IIc, 3 IIgs */
static long c02_count = 0; static int c02_pc = -1, c02_op = -1;
static long lc_count = 0; static int lc_addr = -1, lc_val = -1;
static const u8 is_c02[256] = { [0x04]=1,[0x0C]=1,[0x12]=1,[0x14]=1,[0x1A]=1,[0x1C]=1,[0x32]=1,[0x34]=1,[0x3A]=1,[0x3C]=1,
  [0x52]=1,[0x5A]=1,[0x64]=1,[0x72]=1,[0x74]=1,[0x7A]=1,[0x7C]=1,[0x80]=1,[0x89]=1,[0x92]=1,[0x9C]=1,[0x9E]=1,[0xB2]=1,[0xD2]=1,[0xDA]=1,[0xF2]=1,[0xFA]=1 };
static int s80store, ramrd, ramwrt, intcxrom, altzp, slotc3rom, col80, altchar;
static int text_m = 1, mixed, page2, hires, intc8rom;
static int lc_bank2 = 1, lc_readram = 0, lc_write = 1, lc_prewrite = 0;
/* disk */
static int halftrack = 0, phases = 0, q6 = 0, q7 = 0, motor = 0, dpos = 0; static u8 wlatch = 0; static int writes = 0, write_protect = 0;
/* keyboard */
static u8 kbd_latch = 0; static int kbd_has = 0;
static int kq[4096]; static int kq_head = 0, kq_tail = 0;
static long empty_polls = 0; static int kw_pc = 0;
static u16 ring[65536]; static int ringp = 0;
/* coverage: per-program bitmap of executed Applesoft line numbers */
#define MAXPROG 16
static u32 prog_sig[MAXPROG]; static int nprog = 0, cur_prog = -1; static u8 cov[MAXPROG][65536];
static int stop_reason = 0, stop_flag = 0;
static int stop_line = -1; static u16 lw[64]; static int nlw = 0; static u16 lwlog[65536]; static int nlwlog = 0;
static u16 last_curlin = 0xFFFF;
static u32 sig_now(void) { u16 b = (u16)(mainram[0x67] | (mainram[0x68] << 8)); if (b < 0x801 || b > 0x9000) b = 0x801; u32 h = 2166136261u; for (int i = b; i < b + 0x40; i++) { h ^= mainram[i]; h *= 16777619u; } return h; }
static void cov_update(void) {
  u16 cl = (u16)(mainram[0x75] | (mainram[0x76] << 8));
  if (cl == last_curlin) return;
  last_curlin = cl;
  if ((cl >> 8) == 0xFF) return;
  u16 tb = (u16)(mainram[0x67] | (mainram[0x68] << 8)); if (tb < 0x801 || tb > 0x9000) tb = 0x801;
  u16 first = (u16)(mainram[tb + 2] | (mainram[tb + 3] << 8));
  if (cur_prog < 0 || cl == first) {
    u32 sg = sig_now(); int k;
    for (k = 0; k < nprog; k++) if (prog_sig[k] == sg) break;
    if (k == nprog && nprog < MAXPROG) { prog_sig[nprog++] = sg; }
    cur_prog = (k < MAXPROG) ? k : MAXPROG - 1;
  }
  cov[cur_prog][cl] = 1;
  if (cl == stop_line) { stop_flag = 1; stop_reason = 5; }
  for (int w = 0; w < nlw; w++) if (lw[w] == cl && nlwlog < 65536) lwlog[nlwlog++] = cl;
}
static long typeahead_gap = 40, keywait_threshold = 400;
/* cpu */
static u8 A, X, Y, SP, P; static u16 PC;
static unsigned long long cycles = 0;
static long speaker = 0;
static unsigned long long *spk_log = 0; static long spk_n = 0, spk_cap = 0;
static void spk_hit(void) { speaker++; if (spk_log && spk_n < spk_cap) spk_log[spk_n++] = cycles; }
/* stop reasons */
enum { R_CYCLES = 0, R_KEYWAIT = 1, R_ERROR = 2, R_BRK = 3, R_HALT = 4 };
static int err_code = -1, err_line = -1, err_count = 0;
static int trap_error_enabled = 1;
static int last_out_cr = 1;

#define FC 0x01
#define FZ 0x02
#define FI 0x04
#define FD 0x08
#define FB 0x10
#define FU 0x20
#define FV 0x40
#define FN 0x80

/* ---------------- disk encoding ---------------- */
static const u8 wtab[64] = {
 0x96,0x97,0x9A,0x9B,0x9D,0x9E,0x9F,0xA6,0xA7,0xAB,0xAC,0xAD,0xAE,0xAF,0xB2,0xB3,
 0xB4,0xB5,0xB6,0xB7,0xB9,0xBA,0xBB,0xBC,0xBD,0xBE,0xBF,0xCB,0xCD,0xCE,0xCF,0xD3,
 0xD6,0xD7,0xD9,0xDA,0xDB,0xDC,0xDD,0xDE,0xDF,0xE5,0xE6,0xE7,0xE9,0xEA,0xEB,0xEC,
 0xED,0xEE,0xEF,0xF2,0xF3,0xF4,0xF5,0xF6,0xF7,0xF9,0xFA,0xFB,0xFC,0xFD,0xFE,0xFF};
static const int phys2log[16] = {0,7,14,6,13,5,12,4,11,3,10,2,9,1,8,15};
static u8 dskimg[143360];

static void encode62(const u8 *src, u8 *out /*343*/) {
  u8 work[342]; int rp = 0; u8 off = 0xAC;
  while (off != 0x02) {
    u8 v = 0;
#define ADDV(a) v = (u8)((v << 2) | (((a) & 1) << 1) | (((a) & 2) >> 1))
    ADDV(src[off]); off -= 0x56;
    ADDV(src[off]); off -= 0x56;
    ADDV(src[off]); off -= 0x53;
    work[rp++] = (u8)(v << 2);
  }
  work[rp - 2] &= 0x3F; work[rp - 1] &= 0x3F;
  for (int i = 0; i < 256; i++) work[rp++] = src[i];
  u8 saved = 0; int o = 0;
  for (int i = 0; i < 342; i++) { out[o++] = wtab[(saved ^ work[i]) >> 2]; saved = work[i]; }
  out[o++] = wtab[saved >> 2];
}
static void build_nib(void) {
  for (int t = 0; t < 35; t++) {
    int p = 0; u8 *tr = nib[t];
    for (int i = 0; i < 48; i++) tr[p++] = (i & 1) ? 0xFE : 0xFF;
    for (int s = 0; s < 16; s++) {
      u8 vol = 254, trk = (u8)t, sec = (u8)s, ck = vol ^ trk ^ sec;
      tr[p++] = 0xD5; tr[p++] = 0xAA; tr[p++] = 0x96;
#define FF44(b) tr[p++] = (u8)(((b) >> 1) | 0xAA); tr[p++] = (u8)((b) | 0xAA)
      FF44(vol); FF44(trk); FF44(sec); FF44(ck);
      tr[p++] = 0xDE; tr[p++] = 0xAA; tr[p++] = 0xEB;
      for (int i = 0; i < 6; i++) tr[p++] = (i & 1) ? 0xFE : 0xFF;
      tr[p++] = 0xD5; tr[p++] = 0xAA; tr[p++] = 0xAD;
      encode62(&dskimg[(t * 16 + phys2log[s]) * 256], &tr[p]); p += 343;
      tr[p++] = 0xDE; tr[p++] = 0xAA; tr[p++] = 0xEB;
      for (int i = 0; i < 27; i++) tr[p++] = (i & 1) ? 0xFE : 0xFF;
    }
    while (p < 6656) { tr[p] = (p & 1) ? 0xFE : 0xFF; p++; }
  }
}

/* ---------------- memory ---------------- */
static inline u8 *zp_page(u16 a, int write) { (void)write; return altzp ? &auxram[a] : &mainram[a]; }
static inline int use_aux_main(u16 a, int write) {
  if (s80store && a >= 0x400 && a < 0x800) return page2;
  if (s80store && hires && a >= 0x2000 && a < 0x4000) return page2;
  return write ? ramwrt : ramrd;
}
static u8 io_read(u16 a);
static void io_write(u16 a, u8 v);

static u8 slotrom_read(u16 a) {
  int slot = (a >> 8) & 7;
  if (intcxrom) return rom[a - 0xC000];
  if (slot == 3) { if (!slotc3rom) { intc8rom = 1; return rom[a - 0xC000]; } return 0; }
  if (slot == 6) return slot6[a & 0xFF];
  if ((model == 2 || model == 3) && (slot == 4 || slot == 1 || slot == 2)) return rom[a - 0xC000];
  return 0;
}
static int flat = 0;
static u8 rd(u16 a) {
  if (flat) return mainram[a];
  if (a < 0x200) return *zp_page(a, 0);
  if (a < 0xC000) return use_aux_main(a, 0) ? auxram[a] : mainram[a];
  if (a < 0xC100) return io_read(a);
  if (a < 0xC800) return slotrom_read(a);
  if (a < 0xD000) {
    if (a == 0xCFFF) intc8rom = 0;
    if (intcxrom || intc8rom) return rom[a - 0xC000];
    return 0;
  }
  if (lc_readram) {
    if (a < 0xE000) return altzp ? lcaux[lc_bank2][a - 0xD000] : lcmain[lc_bank2][a - 0xD000];
    return altzp ? auxram[a] : mainram[a];
  }
  return rom[a - 0xC000];
}
 static int watch_hits = 0; static u16 watch_pc[32][64];
static u16 curop_pc; static int watch2 = -1, n2 = 0; static u32 rwlog[4096][6]; static int nrw = 0, rwlog_on = 1; static int nboot = 0; static u16 bootctx[8][48]; static u16 w2pc[16]; static u8 w2v[16]; static unsigned long long w2cyc[16]; static u8 w2ctx[16][8];
static void wr(u16 a, u8 v) {
  if (flat) { mainram[a] = v; return; }
  if (a >= 0x36 && a <= 0x39) { for (int i = 0; i < 64; i++) watch_pc[watch_hits & 31][i] = ring[(ringp - 64 + i) & 65535]; watch_hits++; }
  if (a == watch2 && n2 < 16) { w2pc[n2] = ring[(ringp - 1) & 65535]; w2v[n2] = v; w2cyc[n2] = cycles; w2ctx[n2][0]=mainram[0x3E]; w2ctx[n2][1]=mainram[0x3F]; w2ctx[n2][2]=mainram[0xB7EC]; w2ctx[n2][3]=mainram[0xB7ED]; w2ctx[n2][4]=mainram[0xB7F0]; w2ctx[n2][5]=mainram[0xB7F1]; w2ctx[n2][6]=mainram[0xB7F4]; w2ctx[n2][7]=(u8)(halftrack>>1); n2++; }
  if (a < 0x200) { *zp_page(a, 1) = v; return; }
  if (model == 1 && a >= 0x400 && a < 0x800 && (a & 0x7F) < 120 && v >= 0xE0) { if (lc_addr < 0) { lc_addr = a; lc_val = v; } lc_count++; }
  if (a < 0xC000) { if (use_aux_main(a, 1)) auxram[a] = v; else mainram[a] = v; return; }
  if (a < 0xC100) { io_write(a, v); return; }
  if (a < 0xD000) { if (a == 0xCFFF) intc8rom = 0; return; }
  if (lc_write) {
    if (a < 0xE000) { if (altzp) lcaux[lc_bank2][a - 0xD000] = v; else lcmain[lc_bank2][a - 0xD000] = v; }
    else { if (altzp) auxram[a] = v; else mainram[a] = v; }
  }
}
static void lc_access(u16 a, int isread) {
  int lo = a & 0x0F;
  lc_bank2 = (lo & 8) ? 0 : 1;
  int r = lo & 3;
  lc_readram = (r == 0 || r == 3);
  if (r == 1 || r == 3) { if (isread) { if (lc_prewrite) lc_write = 1; lc_prewrite = 1; } }
  else { lc_write = 0; lc_prewrite = 0; }
}
static void disk_phase(int ph, int on) {
  if (on) phases |= (1 << ph); else phases &= ~(1 << ph);
  if (!on) return;
  int cur = halftrack & 3;
  if (ph == ((cur + 1) & 3)) halftrack++;
  else if (ph == ((cur + 3) & 3)) halftrack--;
  if (halftrack < 0) halftrack = 0;
  if (halftrack > 68) halftrack = 68;
}
static u8 disk_io(u16 a) {
  int lo = a & 0x0F;
  if (lo < 8) { disk_phase(lo >> 1, lo & 1); return 0; }
  switch (lo) {
    case 0x8: motor = 0; break; case 0x9: motor = 1; break;
    case 0xA: case 0xB: break;
    case 0xC: q6 = 0; { int t = halftrack >> 1; if (!q7) { u8 n = nib[t][dpos]; dpos = (dpos + 1) % niblen; return n; } else if (!write_protect) { nib[t][dpos] = wlatch; dpos = (dpos + 1) % niblen; writes++; } } break;
    case 0xD: q6 = 1; break;
    case 0xE: q7 = 0; if (q6) return write_protect ? 0x80 : 0x00; break;
    case 0xF: q7 = 1; break;
  }
  return 0;
}
static int last_poll_pc = -1;
static u8 kbd_read(void) {
  int from_pc = ring[(ringp - 1) & 65535];
  /* Polls that are not input requests: Applesoft Ctrl-C check, monitor Ctrl-S check (VIDWAIT) */
  if (from_pc == 0xD858 || (from_pc >= 0xFB78 && from_pc < 0xFB90)) return kbd_has ? (kbd_latch | 0x80) : (kbd_latch & 0x7F);
  int input_routine = !(from_pc >= 0xD000 && from_pc < 0xF800);   /* not Applesoft PEEK */
  if (!kbd_has) {
    if (from_pc != last_poll_pc) { empty_polls = 0; last_poll_pc = from_pc; }
    empty_polls++;
    if (kq_head != kq_tail && empty_polls >= typeahead_gap) {
      kbd_latch = (u8)kq[kq_head]; kq_head = (kq_head + 1) & 4095; kbd_has = 1; empty_polls = 0;
    } else if (input_routine && kq_head == kq_tail && empty_polls >= keywait_threshold) {
      stop_flag = 1; stop_reason = R_KEYWAIT; kw_pc = from_pc;
    }
  }
  return kbd_has ? (kbd_latch | 0x80) : (kbd_latch & 0x7F);
}
static u8 io_read(u16 a) {
  u8 lo = a & 0xFF;
  if (lo < 0x10) return kbd_read();
  if (lo == 0x10) { u8 r = kbd_has ? (kbd_latch | 0x80) : kbd_latch; kbd_has = 0; return r; }
  if (lo < 0x20) {
    u8 k = kbd_latch & 0x7F; int b = 0;
    switch (lo) {
      case 0x11: b = lc_bank2; break; case 0x12: b = lc_readram; break; case 0x13: b = ramrd; break;
      case 0x14: b = ramwrt; break; case 0x15: b = intcxrom; break; case 0x16: b = altzp; break;
      case 0x17: b = slotc3rom; break; case 0x18: b = s80store; break; case 0x19: b = model == 3 ? (cycles % 44278) < 11830 : (cycles % 17030) < 4550; break;
      case 0x1A: b = text_m; break; case 0x1B: b = mixed; break; case 0x1C: b = page2; break;
      case 0x1D: b = hires; break; case 0x1E: b = altchar; break; case 0x1F: b = col80; break;
    }
    return (u8)((b ? 0x80 : 0) | k);
  }
  if (lo == 0x36 && model == 3) return 0x80;   /* IIgs CYAREG: fast mode */
  if (lo >= 0x30 && lo < 0x40) { spk_hit(); return 0; }
  if (lo >= 0x50 && lo < 0x58) {
    switch (lo) { case 0x50: text_m = 0; break; case 0x51: text_m = 1; break; case 0x52: mixed = 0; break; case 0x53: mixed = 1; break;
      case 0x54: page2 = 0; break; case 0x55: page2 = 1; break; case 0x56: hires = 0; break; case 0x57: hires = 1; break; }
    return 0;
  }
  if (lo >= 0x60 && lo < 0x70) return 0;
  if (lo >= 0x80 && lo < 0x90) { lc_access(a, 1); return 0; }
  if (lo >= 0xE0) return disk_io(a);
  return 0;
}
static void io_write(u16 a, u8 v) {
  u8 lo = a & 0xFF;
  if (lo < 0x10) {
    switch (lo) {
      case 0x00: s80store = 0; break; case 0x01: s80store = 1; break; case 0x02: ramrd = 0; break; case 0x03: ramrd = 1; break;
      case 0x04: ramwrt = 0; break; case 0x05: ramwrt = 1; break; case 0x06: intcxrom = 0; break; case 0x07: intcxrom = 1; break;
      case 0x08: altzp = 0; break; case 0x09: altzp = 1; break; case 0x0A: slotc3rom = 0; break; case 0x0B: slotc3rom = 1; break;
      case 0x0C: col80 = 0; break; case 0x0D: col80 = 1; break; case 0x0E: altchar = 0; break; case 0x0F: altchar = 1; break;
    }
    return;
  }
  if (lo == 0x10) { kbd_has = 0; return; }
  if (lo >= 0x30 && lo < 0x40) { spk_hit(); return; }
  if (lo >= 0x50 && lo < 0x58) { io_read(a); return; }
  if (lo >= 0x80 && lo < 0x90) { lc_access(a, 0); return; }
  if (lo >= 0xE0) { if (lo == 0xED || lo == 0xEF) wlatch = v; disk_io(a); return; }
}

/* ---------------- CPU 65C02 ---------------- */
static const u8 cyc[256] = {
 7,6,2,1,5,3,5,1,3,2,2,1,6,4,6,1, 2,5,5,1,5,4,6,1,2,4,2,1,6,4,6,1,
 6,6,2,1,3,3,5,1,4,2,2,1,4,4,6,1, 2,5,5,1,4,4,6,1,2,4,2,1,4,4,6,1,
 6,6,2,1,3,3,5,1,3,2,2,1,3,4,6,1, 2,5,5,1,4,4,6,1,2,4,3,1,8,4,6,1,
 6,6,2,1,3,3,5,1,4,2,2,1,6,4,6,1, 2,5,5,1,4,4,6,1,2,4,4,1,6,4,6,1,
 3,6,2,1,3,3,3,1,2,2,2,1,4,4,4,1, 2,6,5,1,4,4,4,1,2,5,2,1,4,5,5,1,
 2,6,2,1,3,3,3,1,2,2,2,1,4,4,4,1, 2,5,5,1,4,4,4,1,2,4,2,1,4,4,4,1,
 2,6,2,1,3,3,5,1,2,2,2,1,4,4,6,1, 2,5,5,1,4,4,6,1,2,4,3,1,4,4,7,1,
 2,6,2,1,3,3,5,1,2,2,2,1,4,4,6,1, 2,5,5,1,4,4,6,1,2,4,4,1,4,4,7,1};

#define SETNZ(v) do { P = (u8)((P & ~(FN|FZ)) | ((v) & 0x80) | (((v) & 0xFF) ? 0 : FZ)); } while (0)
static inline u8 fetch(void) { return rd(PC++); }
static inline u16 fetch16(void) { u16 l = fetch(); return (u16)(l | (fetch() << 8)); }
static inline void push(u8 v) { wr((u16)(0x100 | SP), v); SP--; }
static inline u8 pop(void) { SP++; return rd((u16)(0x100 | SP)); }
static inline u16 rd16zp(u8 z) { return (u16)(rd(z) | (rd((u8)(z + 1)) << 8)); }

static void adc(u8 v) {
  if (P & FD) {
    int c = P & FC; int lo = (A & 0x0F) + (v & 0x0F) + c; int hi = (A >> 4) + (v >> 4);
    if (lo > 9) { lo += 6; hi++; }
    if (hi > 9) hi += 6;
    int bin = A + v + c;
    P &= ~(FC | FV);
    if (((A ^ bin) & (v ^ bin) & 0x80)) P |= FV;
    if (hi > 15) P |= FC;
    A = (u8)(((hi << 4) | (lo & 0x0F)) & 0xFF); SETNZ(A);
  } else {
    int r = A + v + (P & FC);
    P &= ~(FC | FV);
    if (r > 0xFF) P |= FC;
    if (((A ^ r) & (v ^ r) & 0x80)) P |= FV;
    A = (u8)r; SETNZ(A);
  }
}
static void sbc(u8 v) {
  if (P & FD) {
    int c = (P & FC) ? 0 : 1;
    int lo = (A & 0x0F) - (v & 0x0F) - c; int hi = (A >> 4) - (v >> 4);
    if (lo < 0) { lo -= 6; hi--; }
    if (hi < 0) hi -= 6;
    int bin = A - v - c;
    P &= ~(FC | FV);
    if (((A ^ v) & (A ^ bin) & 0x80)) P |= FV;
    if (bin >= 0) P |= FC;
    A = (u8)(((hi << 4) | (lo & 0x0F)) & 0xFF); SETNZ(A);
  } else adc((u8)~v);
}
static void cmp(u8 r, u8 v) { int t = r - v; P = (u8)((P & ~FC) | (t >= 0 ? FC : 0)); SETNZ((u8)t); }

/* addressing helpers */
static u16 a_zp(void) { return fetch(); }
static u16 a_zpx(void) { return (u8)(fetch() + X); }
static u16 a_zpy(void) { return (u8)(fetch() + Y); }
static u16 a_abs(void) { return fetch16(); }
static u16 a_absx(void) { return (u16)(fetch16() + X); }
static u16 a_absy(void) { return (u16)(fetch16() + Y); }
static u16 a_indx(void) { return rd16zp((u8)(fetch() + X)); }
static u16 a_indy(void) { return (u16)(rd16zp(fetch()) + Y); }
static u16 a_indzp(void) { return rd16zp(fetch()); }

static void branch(int cond) { int8_t o = (int8_t)fetch(); if (cond) { PC = (u16)(PC + o); cycles++; } }

/* traps */
static void boot0(void) {
  /* emulate Disk II PROM boot0: seek T0, read phys sector 0 into $0800, jump $0801 */
  halftrack = 0; q6 = q7 = 0; motor = 1;
  memcpy(&mainram[0x800], &dskimg[0], 256);
  wr(0x26, 0x00); wr(0x27, 0x09); wr(0x3D, 0x01); wr(0x2B, 0x60); wr(0x41, 0x00);
  X = 0x60; PC = 0x0801;
}
static void prom_read(void) {
  /* $C65C: read physical sector ($3D) of current track into ($26,$27); then loop/jump like PROM */
  for (;;) {
    int sec = rd(0x3D) & 15; int t = halftrack >> 1;
    u16 buf = (u16)(rd(0x26) | (rd(0x27) << 8));
    for (int i = 0; i < 256; i++) wr((u16)(buf + i), dskimg[(t * 16 + phys2log[sec]) * 256 + i]);
    wr(0x27, (u8)(rd(0x27) + 1)); wr(0x3D, (u8)(rd(0x3D) + 1));
    if (rd(0x3D) >= rd(0x800)) break;
  }
  X = 0x60; PC = 0x0801;
}

static int step(void) {
  if (PC == 0xC600 && !intcxrom) { if (nboot < 8) { for (int i = 0; i < 48; i++) bootctx[nboot][i] = ring[(ringp - 48 + i) & 65535]; nboot++; } boot0(); return 0; }
  if (PC == 0xC65C && !intcxrom) { prom_read(); return 0; }
  if (PC == 0xBD00 && nrw < 4096 && rwlog_on) {
    u16 iob = (u16)(Y | (A << 8));
    u16 ret = (u16)((mainram[0x100 + ((SP + 1) & 0xFF)] | (mainram[0x100 + ((SP + 2) & 0xFF)] << 8)) + 1);
    rwlog[nrw][0] = (u32)(cycles / 1020); rwlog[nrw][1] = mainram[(u16)(iob + 4)]; rwlog[nrw][2] = mainram[(u16)(iob + 5)];
    rwlog[nrw][3] = (u32)(mainram[(u16)(iob + 8)] | (mainram[(u16)(iob + 9)] << 8)); rwlog[nrw][4] = mainram[(u16)(iob + 12)]; rwlog[nrw][5] = ret; nrw++;
  }
  if (PC == 0xD412 && trap_error_enabled) {
    err_code = X; err_line = rd(0x75) | (rd(0x76) << 8); err_count++;
    stop_flag = 1; stop_reason = R_ERROR;
  }
  if (PC == 0xFDED) { /* COUT entry: track column-0 state for DOS CHR$(4) analysis */
    u8 c = A & 0x7F; last_out_cr = (c == 0x0D);
  }
  if (PC == 0xFE1F && model == 3 && !lc_readram) { P &= ~FC; PC = pop(); PC |= (u16)(pop() << 8); PC++; cycles += 6; return 0; } /* IIgs ID routine: carry clear */
  ring[ringp] = PC; ringp = (ringp + 1) & 65535;
  if (!altzp) cov_update();
  u8 op = fetch(); cycles += cyc[op]; u16 ad; u8 v; int t;
  if (model == 1 && is_c02[op] && PC - 1 < 0xC000 && !flat) { if (c02_pc < 0) { c02_pc = PC - 1; c02_op = op; } c02_count++; }
  switch (op) {
    /* LDA */
    case 0xA9: A = fetch(); SETNZ(A); break;
    case 0xA5: A = rd(a_zp()); SETNZ(A); break; case 0xB5: A = rd(a_zpx()); SETNZ(A); break;
    case 0xAD: A = rd(a_abs()); SETNZ(A); break; case 0xBD: A = rd(a_absx()); SETNZ(A); break;
    case 0xB9: A = rd(a_absy()); SETNZ(A); break; case 0xA1: A = rd(a_indx()); SETNZ(A); break;
    case 0xB1: A = rd(a_indy()); SETNZ(A); break; case 0xB2: A = rd(a_indzp()); SETNZ(A); break;
    /* LDX */
    case 0xA2: X = fetch(); SETNZ(X); break; case 0xA6: X = rd(a_zp()); SETNZ(X); break;
    case 0xB6: X = rd(a_zpy()); SETNZ(X); break; case 0xAE: X = rd(a_abs()); SETNZ(X); break;
    case 0xBE: X = rd(a_absy()); SETNZ(X); break;
    /* LDY */
    case 0xA0: Y = fetch(); SETNZ(Y); break; case 0xA4: Y = rd(a_zp()); SETNZ(Y); break;
    case 0xB4: Y = rd(a_zpx()); SETNZ(Y); break; case 0xAC: Y = rd(a_abs()); SETNZ(Y); break;
    case 0xBC: Y = rd(a_absx()); SETNZ(Y); break;
    /* STA */
    case 0x85: wr(a_zp(), A); break; case 0x95: wr(a_zpx(), A); break; case 0x8D: wr(a_abs(), A); break;
    case 0x9D: wr(a_absx(), A); break; case 0x99: wr(a_absy(), A); break; case 0x81: wr(a_indx(), A); break;
    case 0x91: wr(a_indy(), A); break; case 0x92: wr(a_indzp(), A); break;
    /* STX STY STZ */
    case 0x86: wr(a_zp(), X); break; case 0x96: wr(a_zpy(), X); break; case 0x8E: wr(a_abs(), X); break;
    case 0x84: wr(a_zp(), Y); break; case 0x94: wr(a_zpx(), Y); break; case 0x8C: wr(a_abs(), Y); break;
    case 0x64: wr(a_zp(), 0); break; case 0x74: wr(a_zpx(), 0); break; case 0x9C: wr(a_abs(), 0); break;
    case 0x9E: wr(a_absx(), 0); break;
    /* transfers */
    case 0xAA: X = A; SETNZ(X); break; case 0xA8: Y = A; SETNZ(Y); break; case 0x8A: A = X; SETNZ(A); break;
    case 0x98: A = Y; SETNZ(A); break; case 0xBA: X = SP; SETNZ(X); break; case 0x9A: SP = X; break;
    /* stack */
    case 0x48: push(A); break; case 0x68: A = pop(); SETNZ(A); break;
    case 0x08: push(P | FB | FU); break; case 0x28: P = pop() | FU; break;
    case 0xDA: push(X); break; case 0xFA: X = pop(); SETNZ(X); break;
    case 0x5A: push(Y); break; case 0x7A: Y = pop(); SETNZ(Y); break;
    /* logic */
#define LOGIC(OP, ADDR) A = (u8)(A OP rd(ADDR)); SETNZ(A); break;
    case 0x29: A &= fetch(); SETNZ(A); break; case 0x25: LOGIC(&, a_zp()) case 0x35: LOGIC(&, a_zpx())
    case 0x2D: LOGIC(&, a_abs()) case 0x3D: LOGIC(&, a_absx()) case 0x39: LOGIC(&, a_absy())
    case 0x21: LOGIC(&, a_indx()) case 0x31: LOGIC(&, a_indy()) case 0x32: LOGIC(&, a_indzp())
    case 0x09: A |= fetch(); SETNZ(A); break; case 0x05: LOGIC(|, a_zp()) case 0x15: LOGIC(|, a_zpx())
    case 0x0D: LOGIC(|, a_abs()) case 0x1D: LOGIC(|, a_absx()) case 0x19: LOGIC(|, a_absy())
    case 0x01: LOGIC(|, a_indx()) case 0x11: LOGIC(|, a_indy()) case 0x12: LOGIC(|, a_indzp())
    case 0x49: A ^= fetch(); SETNZ(A); break; case 0x45: LOGIC(^, a_zp()) case 0x55: LOGIC(^, a_zpx())
    case 0x4D: LOGIC(^, a_abs()) case 0x5D: LOGIC(^, a_absx()) case 0x59: LOGIC(^, a_absy())
    case 0x41: LOGIC(^, a_indx()) case 0x51: LOGIC(^, a_indy()) case 0x52: LOGIC(^, a_indzp())
    /* ADC/SBC */
    case 0x69: adc(fetch()); break; case 0x65: adc(rd(a_zp())); break; case 0x75: adc(rd(a_zpx())); break;
    case 0x6D: adc(rd(a_abs())); break; case 0x7D: adc(rd(a_absx())); break; case 0x79: adc(rd(a_absy())); break;
    case 0x61: adc(rd(a_indx())); break; case 0x71: adc(rd(a_indy())); break; case 0x72: adc(rd(a_indzp())); break;
    case 0xE9: sbc(fetch()); break; case 0xE5: sbc(rd(a_zp())); break; case 0xF5: sbc(rd(a_zpx())); break;
    case 0xED: sbc(rd(a_abs())); break; case 0xFD: sbc(rd(a_absx())); break; case 0xF9: sbc(rd(a_absy())); break;
    case 0xE1: sbc(rd(a_indx())); break; case 0xF1: sbc(rd(a_indy())); break; case 0xF2: sbc(rd(a_indzp())); break;
    /* CMP CPX CPY */
    case 0xC9: cmp(A, fetch()); break; case 0xC5: cmp(A, rd(a_zp())); break; case 0xD5: cmp(A, rd(a_zpx())); break;
    case 0xCD: cmp(A, rd(a_abs())); break; case 0xDD: cmp(A, rd(a_absx())); break; case 0xD9: cmp(A, rd(a_absy())); break;
    case 0xC1: cmp(A, rd(a_indx())); break; case 0xD1: cmp(A, rd(a_indy())); break; case 0xD2: cmp(A, rd(a_indzp())); break;
    case 0xE0: cmp(X, fetch()); break; case 0xE4: cmp(X, rd(a_zp())); break; case 0xEC: cmp(X, rd(a_abs())); break;
    case 0xC0: cmp(Y, fetch()); break; case 0xC4: cmp(Y, rd(a_zp())); break; case 0xCC: cmp(Y, rd(a_abs())); break;
    /* BIT */
    case 0x89: v = fetch(); P = (u8)((P & ~FZ) | ((A & v) ? 0 : FZ)); break;
#define BITOP(ADDR) v = rd(ADDR); P = (u8)((P & ~(FZ|FN|FV)) | ((A & v) ? 0 : FZ) | (v & (FN|FV))); break;
    case 0x24: BITOP(a_zp()) case 0x34: BITOP(a_zpx()) case 0x2C: BITOP(a_abs()) case 0x3C: BITOP(a_absx())
    /* TSB TRB */
    case 0x04: ad = a_zp(); v = rd(ad); P = (u8)((P & ~FZ) | ((A & v) ? 0 : FZ)); wr(ad, v | A); break;
    case 0x0C: ad = a_abs(); v = rd(ad); P = (u8)((P & ~FZ) | ((A & v) ? 0 : FZ)); wr(ad, v | A); break;
    case 0x14: ad = a_zp(); v = rd(ad); P = (u8)((P & ~FZ) | ((A & v) ? 0 : FZ)); wr(ad, v & ~A); break;
    case 0x1C: ad = a_abs(); v = rd(ad); P = (u8)((P & ~FZ) | ((A & v) ? 0 : FZ)); wr(ad, v & ~A); break;
    /* INC DEC */
#define RMW(ADDR, EXPR) ad = ADDR; v = rd(ad); v = (u8)(EXPR); wr(ad, v); SETNZ(v); break;
    case 0xE6: RMW(a_zp(), v + 1) case 0xF6: RMW(a_zpx(), v + 1) case 0xEE: RMW(a_abs(), v + 1) case 0xFE: RMW(a_absx(), v + 1)
    case 0xC6: RMW(a_zp(), v - 1) case 0xD6: RMW(a_zpx(), v - 1) case 0xCE: RMW(a_abs(), v - 1) case 0xDE: RMW(a_absx(), v - 1)
    case 0x1A: A++; SETNZ(A); break; case 0x3A: A--; SETNZ(A); break;
    case 0xE8: X++; SETNZ(X); break; case 0xCA: X--; SETNZ(X); break;
    case 0xC8: Y++; SETNZ(Y); break; case 0x88: Y--; SETNZ(Y); break;
    /* shifts */
#define ASL_(x) (P = (u8)((P & ~FC) | (((x) >> 7) & 1)), (u8)((x) << 1))
#define LSR_(x) (P = (u8)((P & ~FC) | ((x) & 1)), (u8)((x) >> 1))
#define ROL_(x) (t = (P & FC), P = (u8)((P & ~FC) | (((x) >> 7) & 1)), (u8)(((x) << 1) | t))
#define ROR_(x) (t = (P & FC), P = (u8)((P & ~FC) | ((x) & 1)), (u8)(((x) >> 1) | (t << 7)))
    case 0x0A: A = ASL_(A); SETNZ(A); break; case 0x4A: A = LSR_(A); SETNZ(A); break;
    case 0x2A: A = ROL_(A); SETNZ(A); break; case 0x6A: A = ROR_(A); SETNZ(A); break;
    case 0x06: RMW(a_zp(), ASL_(v)) case 0x16: RMW(a_zpx(), ASL_(v)) case 0x0E: RMW(a_abs(), ASL_(v)) case 0x1E: RMW(a_absx(), ASL_(v))
    case 0x46: RMW(a_zp(), LSR_(v)) case 0x56: RMW(a_zpx(), LSR_(v)) case 0x4E: RMW(a_abs(), LSR_(v)) case 0x5E: RMW(a_absx(), LSR_(v))
    case 0x26: RMW(a_zp(), ROL_(v)) case 0x36: RMW(a_zpx(), ROL_(v)) case 0x2E: RMW(a_abs(), ROL_(v)) case 0x3E: RMW(a_absx(), ROL_(v))
    case 0x66: RMW(a_zp(), ROR_(v)) case 0x76: RMW(a_zpx(), ROR_(v)) case 0x6E: RMW(a_abs(), ROR_(v)) case 0x7E: RMW(a_absx(), ROR_(v))
    /* jumps */
    case 0x4C: PC = fetch16(); break;
    case 0x6C: ad = fetch16(); PC = (u16)(rd(ad) | (rd((u16)(ad + 1)) << 8)); break;
    case 0x7C: ad = (u16)(fetch16() + X); PC = (u16)(rd(ad) | (rd((u16)(ad + 1)) << 8)); break;
    case 0x20: ad = fetch16(); PC--; push((u8)(PC >> 8)); push((u8)PC); PC = ad; break;
    case 0x60: PC = pop(); PC |= (u16)(pop() << 8); PC++; break;
    case 0x40: P = pop() | FU; PC = pop(); PC |= (u16)(pop() << 8); break;
    case 0x00: PC++; push((u8)(PC >> 8)); push((u8)PC); push(P | FB | FU); P |= FI; P &= ~FD;
               PC = (u16)(rd(0xFFFE) | (rd(0xFFFF) << 8)); break;
    /* branches */
    case 0x10: branch(!(P & FN)); break; case 0x30: branch(P & FN); break;
    case 0x50: branch(!(P & FV)); break; case 0x70: branch(P & FV); break;
    case 0x90: branch(!(P & FC)); break; case 0xB0: branch(P & FC); break;
    case 0xD0: branch(!(P & FZ)); break; case 0xF0: branch(P & FZ); break;
    case 0x80: branch(1); break;
    /* flags */
    case 0x18: P &= ~FC; break; case 0x38: P |= FC; break; case 0x58: P &= ~FI; break; case 0x78: P |= FI; break;
    case 0xB8: P &= ~FV; break; case 0xD8: P &= ~FD; break; case 0xF8: P |= FD; break;
    case 0xEA: break;
    default:
      if (flat && (op & 0x0F) == 0x07) { int bit = (op >> 4) & 7; ad = fetch(); v = rd(ad); if (op & 0x80) v |= (u8)(1 << bit); else v &= (u8)~(1 << bit); wr(ad, v); break; }
      if (flat && (op & 0x0F) == 0x0F) { int bit = (op >> 4) & 7; ad = fetch(); v = rd(ad); int8_t o = (int8_t)fetch(); int set = (v >> bit) & 1; if ((op & 0x80) ? set : !set) PC = (u16)(PC + o); break; }
      /* 65C02 undefined opcodes are NOPs of varying length */
      if ((op & 0x0F) == 0x02) PC++;
      else if (op == 0x44) PC++;
      else if (op == 0x54 || op == 0xD4 || op == 0xF4) PC++;
      else if (op == 0x5C || op == 0xDC || op == 0xFC) PC += 2;
      break;
  }
  return 0;
}

/* ---------------- API ---------------- */
int emu_init(const char *rompath, const char *dskpath) {
  FILE *f = fopen(rompath, "rb"); if (!f) return -1; if (fread(rom, 1, 16384, f) != 16384) { fclose(f); return -2; } fclose(f);
  f = fopen(dskpath, "rb"); if (!f) return -3; if (fread(dskimg, 1, 143360, f) != 143360) { fclose(f); return -4; } fclose(f);
  build_nib();
  memset(slot6, 0, 256);
  slot6[0x01] = 0x20; slot6[0x03] = 0x00; slot6[0x05] = 0x03; slot6[0x07] = 0x3C; slot6[0xFF] = 0x00;
  for (int i = 0; i < 65536; i++) { mainram[i] = (i & 2) ? 0xFF : 0x00; auxram[i] = mainram[i]; }
  return 0;
}
void emu_reset(void) {
  s80store = ramrd = ramwrt = intcxrom = altzp = slotc3rom = col80 = altchar = 0;
  text_m = 1; mixed = page2 = hires = 0; intc8rom = 0;
  lc_bank2 = 1; lc_readram = 0; lc_write = 1; lc_prewrite = 0;
  halftrack = 0; phases = 0; q6 = q7 = 0;
  kbd_has = 0; kq_head = kq_tail = 0; empty_polls = 0;
  /* power-on: invalidate the warm-start checksum so the ROM does a cold boot */
  mainram[0x3F4] = 0;
  SP = 0xFF; P = FU | FI; PC = (u16)(rd(0xFFFC) | (rd(0xFFFD) << 8));
  err_code = -1; err_line = -1;
}
int emu_run(long long maxcyc) {
  unsigned long long end = cycles + (unsigned long long)maxcyc;
  stop_flag = 0; stop_reason = R_CYCLES;
  while (cycles < end) {
    step();
    if (stop_flag) return stop_reason;
  }
  return R_CYCLES;
}
void emu_key(int c) { if (model == 1 && c >= 'a' && c <= 'z') c -= 32; kq[kq_tail] = c & 0x7F; kq_tail = (kq_tail + 1) & 4095; }
int emu_keys_pending(void) { return (kq_tail - kq_head) & 4095; }
void emu_set_typing(long gap, long waitthr) { typeahead_gap = gap; keywait_threshold = waitthr; }
int emu_peek_main(int a) { return mainram[a & 0xFFFF]; }
int emu_peek_aux(int a) { return auxram[a & 0xFFFF]; }
int emu_peek(int a) { return rd((u16)a); }
void emu_poke_main(int a, int v) { mainram[a & 0xFFFF] = (u8)v; }
unsigned long long emu_cycles(void) { return cycles; }
int emu_pc(void) { return PC; }
long emu_speaker(void) { return speaker; }
void emu_spk_log(unsigned long long *buf, long cap) { spk_log = buf; spk_cap = cap; spk_n = 0; }
long emu_spk_n(void) { return spk_n; }
int emu_err_code(void) { return err_code; }
int emu_err_line(void) { return err_line; }
int emu_err_count(void) { return err_count; }
void emu_clear_err(void) { err_code = -1; err_line = -1; }
int emu_col80(void) { return col80; }
int emu_textmode(void) { return text_m; }
int emu_hires(void) { return hires; }
int emu_mixed(void) { return mixed; }
static char scr_char(u8 c) {
  if (c >= 0x80) { c &= 0x7F; if (c < 0x20) c += 0x40; return (char)c; }
  if (c < 0x40) { if (c < 0x20) c += 0x40; return (char)c; }
  c &= 0x3F; if (c < 0x20) c += 0x40; return (char)c;
}
/* returns 24 rows; width 40 or 80 depending on col80 */
int emu_screen(char *out) {
  int w = col80 ? 80 : 40, o = 0;
  for (int r = 0; r < 24; r++) {
    int base = 0x400 + (r & 7) * 0x80 + (r >> 3) * 0x28;
    for (int c = 0; c < w; c++) {
      u8 b;
      if (col80) b = (c & 1) ? mainram[base + c / 2] : auxram[base + c / 2];
      else b = mainram[base + c];
      out[o++] = scr_char(b);
    }
    out[o++] = '\n';
  }
  out[o] = 0; return w;
}
/* raw screen bytes (to detect inverse text) */
int emu_screen_raw(u8 *out) {
  int w = col80 ? 80 : 40, o = 0;
  for (int r = 0; r < 24; r++) {
    int base = 0x400 + (r & 7) * 0x80 + (r >> 3) * 0x28;
    for (int c = 0; c < w; c++) out[o++] = col80 ? ((c & 1) ? mainram[base + c / 2] : auxram[base + c / 2]) : mainram[base + c];
  }
  return w;
}
static unsigned int pchist[65536];
int emu_profile(long long n) { for (long long i = 0; i < n; i++) { pchist[PC]++; step(); } return 0; }
unsigned int emu_pchist(int a) { return pchist[a & 0xFFFF]; }
int emu_halftrack(void) { return halftrack; }

int emu_watch_hits(void) { return watch_hits; }
int emu_watch_pc(int h, int i) { return watch_pc[h][i]; }
static u16 tbuf[200000]; static u8 tA[200000];
int emu_trace(int n) { if (n > 200000) n = 200000; for (int i = 0; i < n; i++) { tbuf[i] = PC; tA[i] = A; step(); } return n; }
int emu_trace_pc(int i) { return tbuf[i]; }
int emu_trace_a(int i) { return tA[i]; }
int emu_ring(int back) { return ring[(ringp - back) & 65535]; }

void emu_watch2(int a) { watch2 = a; n2 = 0; }
int emu_w2n(void) { return n2; }
int emu_w2pc(int i) { return w2pc[i]; }
int emu_w2v(int i) { return w2v[i]; }
double emu_w2t(int i) { return w2cyc[i] / 1020484.0; }
int emu_w2ctx(int i, int k) { return w2ctx[i][k]; }
int emu_nboot(void) { return nboot; }
int emu_bootctx(int b, int i) { return bootctx[b][i]; }
int emu_nrw(void) { return nrw; }
unsigned int emu_rw(int i, int k) { return rwlog[i][k]; }

int emu_flat_test(const char *path, int start, long long maxinstr) {
  FILE *f = fopen(path, "rb"); if (!f) return -1; size_t n = fread(mainram, 1, 65536, f); fclose(f); (void)n;
  flat = 1; PC = (u16)start; SP = 0xFF; P = FU | FI; A = X = Y = 0;
  for (long long i = 0; i < maxinstr; i++) { u16 pc0 = PC; step(); if (PC == pc0) { flat = 0; return pc0; } }
  flat = 0; return -2;
}

int emu_disk_writes(void) { return writes; }
void emu_write_protect(int w) { write_protect = w; }
int emu_get_nib(int t, int i) { return nib[t][i]; }
int emu_load_dsk(const char *p) { FILE *f = fopen(p, "rb"); if (!f) return -1; size_t n = fread(dskimg, 1, 143360, f); fclose(f); if (n != 143360) return -2; build_nib(); dpos = 0; return 0; }
int emu_load_dsk_bytes(const u8 *b) { memcpy(dskimg, b, 143360); build_nib(); dpos = 0; return 0; }
int emu_kw_pc(void) { return kw_pc; }

int emu_nprog(void) { return nprog; }
unsigned int emu_prog_sig(int k) { return prog_sig[k]; }
int emu_cov(int k, int line) { return cov[k][line & 0xFFFF]; }
unsigned int emu_sig_now(void) { return sig_now(); }

void emu_linewatch_add(int l) { if (nlw < 64) lw[nlw++] = (u16)l; }
int emu_linewatch_n(void) { return nlwlog; }
int emu_linewatch_get(int i) { return lwlog[i & 0xFFFF]; }
void emu_stop_line(int l) { stop_line = l; }

void emu_set_model(int m) {
  model = m; c02_count = 0; c02_pc = -1; lc_count = 0; lc_addr = -1;
  if (m == 1) rom[0xFBB3 - 0xC000] = 0xEA;                       /* Apple II Plus ID byte */
  if (m == 2) { rom[0xFBB3 - 0xC000] = 0x06; rom[0xFBC0 - 0xC000] = 0x00; }  /* IIc */
  if (m == 3) { rom[0xFBB3 - 0xC000] = 0x06; rom[0xFBC0 - 0xC000] = 0xE0; }  /* IIgs reports like an enhanced IIe here */
}
long emu_c02_count(void) { return c02_count; } int emu_c02_pc(void) { return c02_pc; } int emu_c02_op(void) { return c02_op; }
long emu_lc_count(void) { return lc_count; } int emu_lc_addr(void) { return lc_addr; } int emu_lc_val(void) { return lc_val; }
int emu_video(void) { return text_m | (mixed << 1) | (hires << 2) | (page2 << 3) | (col80 << 4) | (altchar << 5); }
