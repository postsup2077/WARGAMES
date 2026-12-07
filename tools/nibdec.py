"""Decode emulator nibble tracks back to a DOS-order .dsk."""
WT=[0x96,0x97,0x9A,0x9B,0x9D,0x9E,0x9F,0xA6,0xA7,0xAB,0xAC,0xAD,0xAE,0xAF,0xB2,0xB3,0xB4,0xB5,0xB6,0xB7,0xB9,0xBA,0xBB,0xBC,0xBD,0xBE,0xBF,0xCB,0xCD,0xCE,0xCF,0xD3,0xD6,0xD7,0xD9,0xDA,0xDB,0xDC,0xDD,0xDE,0xDF,0xE5,0xE6,0xE7,0xE9,0xEA,0xEB,0xEC,0xED,0xEE,0xEF,0xF2,0xF3,0xF4,0xF5,0xF6,0xF7,0xF9,0xFA,0xFB,0xFC,0xFD,0xFE,0xFF]
RT={v:i for i,v in enumerate(WT)}
P2L=[0,7,14,6,13,5,12,4,11,3,10,2,9,1,8,15]
def dec62(n):
    vals=[RT[x] for x in n]; s=0; seq=[]
    for v in vals[:342]: s^=v; seq.append(s)
    if s ^ vals[342]: return None
    aux=seq[:86]; pri=seq[86:]; out=bytearray(256)
    for i in range(256):
        a=aux[i%86] >> (2*(i//86)); out[i]=((pri[i]<<2)|((a&1)<<1)|((a&2)>>1))&0xFF
    return bytes(out)
def decode(getnib, tracks=35, L=6656):
    img=bytearray(143360); found={}
    for t in range(tracks):
        tr=[getnib(t,i) for i in range(L)]; tr2=tr+tr
        for i in range(L):
            if tr2[i]==0xD5 and tr2[i+1]==0xAA and tr2[i+2]==0x96:
                f=tr2[i+3:i+11]; vals=[((f[k]<<1)|1)&f[k+1] for k in (0,2,4,6)]
                vol,trk,sec,ck=vals
                if vol^trk^sec^ck or trk!=t: continue
                j=i+11
                for k in range(j,j+60):
                    if tr2[k]==0xD5 and tr2[k+1]==0xAA and tr2[k+2]==0xAD:
                        try: data=dec62(tr2[k+3:k+3+343])
                        except KeyError: data=None
                        if data: img[(t*16+P2L[sec])*256:(t*16+P2L[sec]+1)*256]=data; found[(t,sec)]=vol
                        break
    return bytes(img), found
