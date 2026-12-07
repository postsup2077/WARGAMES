"""DOS 3.3 .dsk reader + Applesoft detokenizer."""
import sys
TOK = ["END","FOR","NEXT","DATA","INPUT","DEL","DIM","READ","GR","TEXT","PR#","IN#","CALL","PLOT","HLIN","VLIN",
"HGR2","HGR","HCOLOR=","HPLOT","DRAW","XDRAW","HTAB","HOME","ROT=","SCALE=","SHLOAD","TRACE","NOTRACE","NORMAL","INVERSE","FLASH",
"COLOR=","POP","VTAB","HIMEM:","LOMEM:","ONERR","RESUME","RECALL","STORE","SPEED=","LET","GOTO","RUN","IF",
"RESTORE","&","GOSUB","RETURN","REM","STOP","ON","WAIT","LOAD","SAVE","DEF","POKE","PRINT","CONT","LIST","CLEAR",
"GET","NEW","TAB(","TO","FN","SPC(","THEN","AT","NOT","STEP","+","-","*","/","^","AND",
"OR",">","=","<","SGN","INT","ABS","USR","FRE","SCRN(","PDL","POS","SQR","RND","LOG","EXP",
"COS","SIN","TAN","ATN","PEEK","LEN","STR$","VAL","ASC","CHR$","LEFT$","RIGHT$","MID$"]
def sec(d,t,s): o=(t*16+s)*256; return d[o:o+256]
def catalog(d):
    v=sec(d,17,0); t,s=v[1],v[2]; out=[]
    while t:
        c=sec(d,t,s)
        for i in range(7):
            e=c[0x0B+i*35:0x0B+(i+1)*35]
            if e[0] in (0,0xFF): continue
            name=bytes(b&0x7F for b in e[3:33]).decode().rstrip()
            out.append((name,e[2]&0x7F,e[0],e[1],e[0x21]|e[0x22]<<8))
        t,s=c[1],c[2]
    return out
def read_file(d,tt,ts):
    data=b''
    while tt:
        tsl=sec(d,tt,ts)
        for i in range(122):
            t,s=tsl[0x0C+i*2],tsl[0x0D+i*2]
            if t==0 and s==0: 
                if i>0: pass
                continue
            data+=sec(d,t,s)
        tt,ts=tsl[1],tsl[2]
    return data
def detok(prog):
    n=prog[0]|prog[1]<<8; p=2; lines=[]
    while p+1<len(prog):
        nxt=prog[p]|prog[p+1]<<8
        if nxt==0: break
        ln=prog[p+2]|prog[p+3]<<8; p+=4; s=''; inq=False; inrem=False
        while prog[p]!=0:
            b=prog[p]; p+=1
            if b>=0x80 and not inq and not inrem:
                w=TOK[b-0x80]
                if w=='REM': inrem=True; s+=' REM'
                else: s+=' '+w+' '
            else:
                c=chr(b)
                if c=='"': inq=not inq
                s+=c
        p+=1
        lines.append(f"{ln} {s.strip()}")
    return lines
if __name__=='__main__':
    d=open(sys.argv[1],'rb').read(); outdir=sys.argv[2]
    for name,typ,tt,ts,secs in catalog(d):
        raw=read_file(d,tt,ts)
        print(name,typ,secs)
        if typ==0x02: open(f"{outdir}/{name}.BAS","w").write("\n".join(detok(raw))+"\n")
        elif typ==0x04:
            a=raw[0]|raw[1]<<8; l=raw[2]|raw[3]<<8; open(f"{outdir}/{name}.BIN","wb").write(raw[4:4+l]); print(" B addr",hex(a),"len",l)
