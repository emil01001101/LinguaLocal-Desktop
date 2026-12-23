"""Draw launcher/lingualocal.ico: the same teal rounded square with a white "L" as the window icon.

python tools/make_icon.py   (needs Pillow)
"""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
out=Path(__file__).resolve().parent.parent/'launcher'/'lingualocal.ico'
size=256
img=Image.new('RGBA',(size,size),(0,0,0,0));d=ImageDraw.Draw(img)
d.rounded_rectangle((0,0,size-1,size-1),radius=60,fill='#087766')
font=None
for name in ('DejaVuSans-Bold.ttf','arialbd.ttf','segoeuib.ttf'):
    try:font=ImageFont.truetype(name,150);break
    except OSError:pass
font=font or ImageFont.load_default()
box=d.textbbox((0,0),'L',font=font)
d.text(((size-(box[2]-box[0]))/2-box[0],(size-(box[3]-box[1]))/2-box[1]),'L',font=font,fill='white')
img.save(out,sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
print(out)
