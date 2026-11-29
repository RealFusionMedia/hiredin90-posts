import sys, json, re, os
from playwright.sync_api import sync_playwright
from PIL import Image
prefix, slides = os.path.abspath(sys.argv[1]), json.load(open(sys.argv[2]))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
tpl = open('card.html').read()
head, rest = tpl.split('<p>',1); tail = rest[rest.rindex('</p>')+4:]
files=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1080,'height':1350})
    for i,s in enumerate(slides,1):
        html=head+''.join(f'<p>{l}</p>' for l in s)+tail
        open('_t.html','w').write(html); pg.goto('file://'+os.path.abspath('_t.html')); pg.wait_for_timeout(300)
        f=f'{prefix}{i}.png'; pg.screenshot(path=f); files.append(f)
    b.close()
n=len(files); cols=4; rows=(n+cols-1)//cols; w,h=360,450
g=Image.new('RGB',(cols*w+(cols+1)*20,rows*h+(rows+1)*20),'#ddd')
for i,f in enumerate(files):
    im=Image.open(f).resize((w,h)); g.paste(im,(20+(i%cols)*(w+20),20+(i//cols)*(h+20)))
g.save(f'{prefix}-carousel-preview.png')
