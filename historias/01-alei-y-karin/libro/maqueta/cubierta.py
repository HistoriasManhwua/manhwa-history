from PIL import Image, ImageDraw, ImageFont
DPI=300; PAG=146; LOMO=PAG*0.0025   # papel crema
W=int(round((2*6+LOMO+0.25)*DPI)); H=int(round(9.25*DPI)); PW=int(round(6.125*DPI)); SW=W-2*PW
print('lomo pulgadas',LOMO,'px',SW,'total',W,H)
c=Image.new('RGB',(W,H),(0,0,0))
def panel(path,x0):
    im=Image.open(path).convert('RGB'); s=H/im.height; im=im.resize((int(im.width*s),H),Image.LANCZOS)
    c.paste(im,(x0+(PW-im.width)//2,0))
panel('contra_sincaja.png',0)
panel('/home/claude/manhwa-history/historias/01-alei-y-karin/portada_libro.png',PW+SW)
# lomo
sp=Image.new('RGB',(H,SW),(0,0,0)); d=ImageDraw.Draw(sp)
ft=ImageFont.truetype('/home/claude/portada/dl/Cormorant.ttf',54); ft.set_variation_by_axes([500])
fa=ImageFont.truetype('/home/claude/portada/dl/Cinzel.ttf',36); fa.set_variation_by_axes([500])
t='LA PERSONA QUE NUNCA PUDE OLVIDAR'; a='ADRIAN SÁNCHEZ'
d.text((240, SW/2), t, font=ft, fill=(240,236,232), anchor='lm')
d.text((H-240, SW/2), a, font=fa, fill=(220,214,208), anchor='rm')
sp=sp.rotate(-90,expand=True)
c.paste(sp,(PW,0))
c.save('cubierta_papel.pdf',resolution=DPI); c.resize((W//6,H//6)).save('cubierta_prev.png')
