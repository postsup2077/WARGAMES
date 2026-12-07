# minimal 65C02 disassembler
M={}
def d(op,mn,mode): M[op]=(mn,mode)
tbl="""00 BRK imp|01 ORA izx|05 ORA zp|06 ASL zp|08 PHP imp|09 ORA imm|0A ASL acc|0D ORA abs|0E ASL abs|10 BPL rel|11 ORA izy|12 ORA izp|15 ORA zpx|16 ASL zpx|18 CLC imp|19 ORA aby|1A INC acc|1D ORA abx|1E ASL abx|20 JSR abs|21 AND izx|24 BIT zp|25 AND zp|26 ROL zp|28 PLP imp|29 AND imm|2A ROL acc|2C BIT abs|2D AND abs|2E ROL abs|30 BMI rel|31 AND izy|32 AND izp|35 AND zpx|36 ROL zpx|38 SEC imp|39 AND aby|3A DEC acc|3D AND abx|3E ROL abx|40 RTI imp|41 EOR izx|45 EOR zp|46 LSR zp|48 PHA imp|49 EOR imm|4A LSR acc|4C JMP abs|4D EOR abs|4E LSR abs|50 BVC rel|51 EOR izy|52 EOR izp|55 EOR zpx|56 LSR zpx|58 CLI imp|59 EOR aby|5A PHY imp|5D EOR abx|5E LSR abx|60 RTS imp|61 ADC izx|64 STZ zp|65 ADC zp|66 ROR zp|68 PLA imp|69 ADC imm|6A ROR acc|6C JMP ind|6D ADC abs|6E ROR abs|70 BVS rel|71 ADC izy|72 ADC izp|74 STZ zpx|75 ADC zpx|76 ROR zpx|78 SEI imp|79 ADC aby|7A PLY imp|7C JMP iax|7D ADC abx|7E ROR abx|80 BRA rel|81 STA izx|84 STY zp|85 STA zp|86 STX zp|88 DEY imp|89 BIT imm|8A TXA imp|8C STY abs|8D STA abs|8E STX abs|90 BCC rel|91 STA izy|92 STA izp|94 STY zpx|95 STA zpx|96 STX zpy|98 TYA imp|99 STA aby|9A TXS imp|9C STZ abs|9D STA abx|9E STZ abx|A0 LDY imm|A1 LDA izx|A2 LDX imm|A4 LDY zp|A5 LDA zp|A6 LDX zp|A8 TAY imp|A9 LDA imm|AA TAX imp|AC LDY abs|AD LDA abs|AE LDX abs|B0 BCS rel|B1 LDA izy|B2 LDA izp|B4 LDY zpx|B5 LDA zpx|B6 LDX zpy|B8 CLV imp|B9 LDA aby|BA TSX imp|BC LDY abx|BD LDA abx|BE LDX aby|C0 CPY imm|C1 CMP izx|C4 CPY zp|C5 CMP zp|C6 DEC zp|C8 INY imp|C9 CMP imm|CA DEX imp|CC CPY abs|CD CMP abs|CE DEC abs|D0 BNE rel|D1 CMP izy|D2 CMP izp|D5 CMP zpx|D6 DEC zpx|D8 CLD imp|D9 CMP aby|DA PHX imp|DD CMP abx|DE DEC abx|E0 CPX imm|E1 SBC izx|E4 CPX zp|E5 SBC zp|E6 INC zp|E8 INX imp|E9 SBC imm|EA NOP imp|EC CPX abs|ED SBC abs|EE INC abs|F0 BEQ rel|F1 SBC izy|F2 SBC izp|F5 SBC zpx|F6 INC zpx|F8 SED imp|F9 SBC aby|FA PLX imp|FD SBC abx|FE INC abx|04 TSB zp|0C TSB abs|14 TRB zp|1C TRB abs|34 BIT zpx|3C BIT abx"""
for e in tbl.split('|'):
    o,mn,mo=e.split(); d(int(o,16),mn,mo)
L={'imp':1,'acc':1,'imm':2,'zp':2,'zpx':2,'zpy':2,'izx':2,'izy':2,'izp':2,'rel':2,'abs':3,'abx':3,'aby':3,'ind':3,'iax':3}
def dis(peek,a,n):
    out=[]
    for _ in range(n):
        op=peek(a); mn,mo=M.get(op,('???','imp')); l=L[mo]
        b=[peek(a+i) for i in range(l)]
        arg=''
        if mo=='imm': arg=f'#${b[1]:02X}'
        elif mo in('zp',): arg=f'${b[1]:02X}'
        elif mo=='zpx': arg=f'${b[1]:02X},X'
        elif mo=='zpy': arg=f'${b[1]:02X},Y'
        elif mo=='izx': arg=f'(${b[1]:02X},X)'
        elif mo=='izy': arg=f'(${b[1]:02X}),Y'
        elif mo=='izp': arg=f'(${b[1]:02X})'
        elif mo=='rel': t=(a+2+((b[1]^0x80)-0x80))&0xFFFF; arg=f'${t:04X}'
        elif mo in('abs',): arg=f'${b[1]|b[2]<<8:04X}'
        elif mo=='abx': arg=f'${b[1]|b[2]<<8:04X},X'
        elif mo=='aby': arg=f'${b[1]|b[2]<<8:04X},Y'
        elif mo=='ind': arg=f'(${b[1]|b[2]<<8:04X})'
        elif mo=='iax': arg=f'(${b[1]|b[2]<<8:04X},X)'
        out.append(f'{a:04X}  {" ".join(f"{x:02X}" for x in b):9s} {mn} {arg}')
        a=(a+l)&0xFFFF
    return '\n'.join(out)
