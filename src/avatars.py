"""python3 -I avatars.py avatars.json папка_фото кадр_из_видео.jpg: вырезает лица в папка_фото/faces. Координаты: центр и полуширина на снимке, уменьшенном до 290x285"""
import sys,json,os
from PIL import Image
c,d,poster=sys.argv[1:4];os.makedirs(d+'/faces',exist_ok=True)
for k,(x,y,h) in json.load(open(c)).items():
    f=f'{d}/{k}.jpg';im=Image.open(f if os.path.exists(f) else poster).convert('RGB')
    s=max(im.width/290,im.height/285)
    im.crop([round(v*s) for v in (x-h,y-h,x+h,y+h)]).resize((240,240),Image.LANCZOS).save(f'{d}/faces/{k}.jpg',quality=85)
