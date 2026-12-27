from PIL import Image, ImageDraw, ImageFont
import numpy as np, cv2
P='/home/claude/manhwa-history/historias/01-alei-y-karin/portada_libro.png'
W,H=1600,2560
im=Image.open(P).convert('RGB')
# cinta en color original, recortada de la portada
a=np.asarray(im.crop((0,int(H*0.62),W,int(H*0.75)))).astype(float)
red=np.clip(a[...,0]-np.maximum(a[...,1],a[...,2]),0,255)
m=(red>110).astype(np.uint8); n,lab,st,_=cv2.connectedComponentsWithStats(m)
keep=[i for i in range(1,n) if st[i,cv2.CC_STAT_AREA]>3000]
mask=np.isin(lab,keep).astype(np.uint8)*255
mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8)); mask=cv2.GaussianBlur(mask,(7,7),0)
ys,xs=np.where(mask>5); c=np.dstack([a,mask]).astype(np.uint8)[ys.min():ys.max(),xs.min():xs.max()]
cinta=Image.fromarray(c,'RGBA'); cinta=cinta.resize((760,int(cinta.height*760/cinta.width)),Image.LANCZOS)
bg=Image.new('RGB',(W,H),(0,0,0)); d=ImageDraw.Draw(bg)
fq=ImageFont.truetype('/home/claude/portada/dl/Cormorant.ttf',104); fq.set_variation_by_axes([500])
fs=ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/ofl/crimsontext/CrimsonText-Regular.ttf',50)
fa=ImageFont.truetype('/home/claude/portada/dl/Cinzel.ttf',40); fa.set_variation_by_axes([500])
q=['¿Es amor quedarse','donde nunca te eligen','de verdad?']
y=300
for l in q:
    w=d.textlength(l,font=fq); d.text(((W-w)/2,y),l,font=fq,fill=(240,236,232)); y+=135
y+=70; bg.paste(cinta,((W-cinta.width)//2,y),cinta); y+=cinta.height+90
def parrafo(t,y):
    ws=t.split(); lin=''; out=[]
    for w_ in ws:
        p=(lin+' '+w_).strip()
        if d.textlength(p,font=fs)>1150: out.append(lin); lin=w_
        else: lin=p
    out.append(lin)
    for l in out:
        w=d.textlength(l,font=fs); d.text(((W-w)/2,y),l,font=fs,fill=(214,208,202)); y+=72
    return y+40
for t in ['En Gul, un pueblo de apenas quinientas personas, Alei conoce a Karin cuando todavía son niños. Desde entonces, ella es la persona a la que siempre vuelve.',
          'Pasan los años entre reencuentros, promesas a medias y decisiones que los alejan una y otra vez. Cada vez que Karin lo llama, Alei regresa, convencido de que esta vez sí será distinto.',
          'Una historia sobre el primer amor, la lealtad mal entendida y el día en que alguien descubre que su propia vida también merece ser vivida.']:
    y=parrafo(t,y)
# hueco para el código de barras (2 x 1,2 pulgadas a 266 px por pulgada)
bw,bh=534,320
if not __import__("os").environ.get("SIN_CAJA"): d.rectangle((W-140-bw,H-160-bh,W-140,H-160),fill=(255,255,255))
t_='AURZANE'; sp=6; x=140
for ch in t_: d.text((x,H-160-46),ch,font=fa,fill=(150,144,140)); x+=d.textlength(ch,font=fa)+sp
bg.save('contraportada.png'); bg.resize((400,640)).save('contra_peq.png')
print(y)
