import math,os
from PIL import Image, ImageOps, ImageDraw, ImageEnhance
U='/mnt/user-data/uploads/'
W,H=780,1688
bg=Image.new('L',(W,H),236)
def load(f,c=1.12):
    im=ImageOps.grayscale(Image.open(U+f)); return ImageEnhance.Contrast(im).enhance(c)
def by_w(im,w): return im.resize((w,round(im.height*w/im.width)),Image.LANCZOS)
def by_h(im,h): return im.resize((round(im.width*h/im.height),h),Image.LANCZOS)
def feather(size,edge):
    m=Image.new('L',size,255); d=ImageDraw.Draw(m)
    for i in range(edge):
        d.rectangle([i,i,size[0]-1-i,size[1]-1-i],outline=int(255*i/edge))
    return m
def paste(im,xy,edge=50): bg.paste(im,xy,feather(im.size,edge))
cr=by_h(load('3dd33376-image.jpg'),1120); cx=cr.width//2; cr=cr.crop((cx-205,0,cx+205,1120)); paste(cr,(-12,0),60)
kjv=by_w(load('bea83118-image.jpg',1.05),410); paste(kjv,(-12,H-kjv.height+10),60)
dec=by_w(load('3c95b17c-image.jpg'),440); paste(dec,(380,0),50)
con=by_w(load('71463f32-image.jpg'),440); paste(con,(380,H-con.height+5),50)
# flag, flat grayscale, 13 stripes, 13 stars in a circle
fw,fh=400,210; fl=Image.new('L',(fw,fh),245); fd=ImageDraw.Draw(fl)
sh=fh/13
for i in range(13):
    if i%2==0: fd.rectangle([0,round(i*sh),fw,round((i+1)*sh)],fill=95)
cw,chh=round(fw*0.4),round(sh*7); fd.rectangle([0,0,cw,chh],fill=45)
cxs,cys,R=cw/2,chh/2,chh*0.33
for k in range(13):
    a=-math.pi/2+2*math.pi*k/13; sx,sy=cxs+R*math.cos(a),cys+R*math.sin(a)
    pts=[]
    for j in range(10):
        rr=6.5 if j%2==0 else 2.6; b=-math.pi/2+math.pi*j/5
        pts.append((sx+rr*math.cos(b),sy+rr*math.sin(b)))
    fd.polygon(pts,fill=245)
fl=fl.rotate(-3,expand=True,fillcolor=236)
paste(fl,(388,640),30)
pts=[(390,0),(378,140),(400,300),(381,470),(404,640),(379,820),(402,1000),(383,1170),(405,1350),(380,1520),(395,H)]
d=ImageDraw.Draw(bg); d.line(pts,fill=25,width=5,joint='curve'); d.line([(x+3,y) for x,y in pts],fill=250,width=1)
bg.save('bg-phone-full.png')
bg.convert('RGB').save('bg-phone.webp','WEBP',quality=72)
print(os.path.getsize('bg-phone.webp'))
