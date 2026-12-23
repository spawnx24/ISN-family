"""python3 -I photos.py исходники папка_фото: уменьшает снимки до 1400 px и убирает из них метаданные (в том числе координаты съёмки)"""
import sys,os,io
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageOps,ImageCms
src,dst=sys.argv[1:3]
def go(n):
    s=os.path.join(src,n);k=n.rsplit('.',1)[0]
    if n.endswith('.mp4'): return
    im=Image.open(s);gps=bool(im.getexif().get_ifd(0x8825));icc=im.info.get('icc_profile')
    im=ImageOps.exif_transpose(im).convert('RGB')
    if icc: im=ImageCms.profileToProfile(im,ImageCms.ImageCmsProfile(io.BytesIO(icc)),ImageCms.createProfile('sRGB'))
    im.thumbnail((1400,1400));im.info.clear();im.save(f'{dst}/{k}.jpg',quality=82)
    return f'{n} {im.size} gps={gps}'
with ThreadPoolExecutor(4) as x: print(*filter(None,x.map(go,sorted(os.listdir(src)))),sep='\n')
