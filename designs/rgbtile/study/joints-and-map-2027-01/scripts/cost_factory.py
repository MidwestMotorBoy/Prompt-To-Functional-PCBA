exec(open('/tmp/opt/fac.py').read().split("mod=lambda")[0])
B.setdefault  # price-break table exists
def boards(n,leafp,posts=12):
    b=go([],n); q=8*n+max(2,.05*8*n); p=posts*n*1.05+2
    return b+1.35*(2*3.07+q*leafp+p*.0908+.0017*n*(8*4+posts))
# power board, factory: same Economic fee, 5 boards, 2 assembled
def power(asm=2): return 1.35*(8.18+1.53+3.07*4+asm*(.0367+.4424+.055+.02+.12+2*.0556+3*.0908)+5)
# instead: USB-C input on every park (USB-C, CH224A, TVS, LED, R, caps, reverse FET)
def usb(n): return 1.35*(2*3.07+n*1.05*(.0367+.4424+.0543+.02+.12+.10))
for n in BB:
    a=boards(n,.0556 if n>=10 else .07); g=boards(n,.2115 if n>=10 else .2692)
    print(n,'Hanbo boards',round(a,1),'| +power board',round(a+power(),1),'| +USB on every park',round(a+usb(n),1),'| G-Switch +power',round(g+power(),1),'| now set',{3:92,5:110,10:150,19:250}[n],'| power',round(power(),1),'usb',round(usb(n),1))
