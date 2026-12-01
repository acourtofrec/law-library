# Wide (landscape) version of the separation of church and state background, same pieces as the
# 2026-11-06 phone version: church side left (crucifix on the mountain, 1612 KJV title page),
# a crack down the middle with the 13-star flag, state side right (Declaration, Constitution).
import math
from PIL import Image, ImageOps, ImageDraw, ImageEnhance
U='/mnt/user-data/uploads/'
W,H=1920,1080
bg=Image.new('L',(W,H),236)
def load(f,c=1.12):
    im=ImageOps.grayscale(Image.open(U+f)); return ImageEnhance.Contrast(im).enhance(c)
def by_w(im,w): return im.resize((w,round(im.height*w/im.width)),Image.LANCZOS)
def by_h(im,h): return im.resize((round(im.width*h/im.height),h),Image.LANCZOS)
def feather(size,edge):
    m=Image.new('L',size,255); d=ImageDraw.Draw(m)
    for i in range(edge): d.rectangle([i,i,size[0]-1-i,size[1]-1-i],outline=int(255*i/edge))
    return m
def paste(im,xy,edge=60): bg.paste(im,xy,feather(im.size,edge))
cr=by_h(load('3dd33376-image.jpg'),1080); paste(cr,(40,0),80)
kjv=by_h(load('bea83118-image.jpg',1.05),760); paste(kjv,(430,170),70)
dec=by_h(load('3c95b17c-image.jpg'),720); paste(dec,(1000,40),60)
con=by_h(load('71463f32-image.jpg'),640); paste(con,(1480,400),60)
fw,fh=420,220; fl=Image.new('L',(fw,fh),245); fd=ImageDraw.Draw(fl); sh=fh/13
for i in range(13):
    if i%2==0: fd.rectangle([0,round(i*sh),fw,round((i+1)*sh)],fill=95)
cw,chh=round(fw*0.4),round(sh*7); fd.rectangle([0,0,cw,chh],fill=45)
cxs,cys,R=cw/2,chh/2,chh*0.33
for k in range(13):
    a=-math.pi/2+2*math.pi*k/13; sx,sy=cxs+R*math.cos(a),cys+R*math.sin(a)
    fd.polygon([(sx+(6.5 if j%2==0 else 2.6)*math.cos(-math.pi/2+math.pi*j/5),
                 sy+(6.5 if j%2==0 else 2.6)*math.sin(-math.pi/2+math.pi*j/5)) for j in range(10)],fill=245)
fl=fl.rotate(-3,expand=True,fillcolor=236); paste(fl,(990,780),30)
pts=[(965,0),(948,120),(975,260),(950,400),(978,540),(952,680),(976,820),(955,960),(968,H)]
d=ImageDraw.Draw(bg); d.line(pts,fill=25,width=6,joint='curve'); d.line([(x+3,y) for x,y in pts],fill=250,width=1)
bg.convert('RGB').save('background-wide.jpg',quality=80,optimize=True,progressive=True)
