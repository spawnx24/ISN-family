"""python3 -I avatars.py avatars.json папка_фото кадр_из_видео.jpg: вырезает лица в папка_фото/faces. Координаты: центр и полуширина на снимке, уменьшенном до 290x285"""
import sys,json,os
from PIL import Image
c,d,poster=sys.argv[1:4];os.makedirs(d+'/faces',exist_ok=True)
ZOOM=1.55 # сколько оставить вокруг лица
def box(x,y,r,size):
    r=min(r,min(size)/2);x=min(max(x,r),size[0]-r);y=min(max(y,r),size[1]-r)
    return tuple(round(v) for v in (x-r,y-r,x+r,y+r))
for k,(x,y,h) in json.load(open(c)).items():
    f=f'{d}/{k}.jpg';im=Image.open(f if os.path.exists(f) else poster).convert('RGB')
    s=max(im.width/290,im.height/285)
    im.crop(box(x*s,y*s+h*s*.25,h*s*ZOOM,im.size)).resize((440,440),Image.LANCZOS).save(f'{d}/faces/{k}.jpg',quality=84)
