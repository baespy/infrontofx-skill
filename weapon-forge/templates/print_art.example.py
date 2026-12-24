import argparse
import math
import pathlib
import random


class StickerArt:
    def __init__(s,fonts):
        s.fonts=fonts; s.ink='#17090b'

    def chili(s,face='grin',c=('#ff4a35','#d3121f','#8f0717')):
        eyes={'grin':f'<path d="M-46-52 L-8-34 L-12-10 Q-36-4 -46-24Z" fill="#fff" stroke="{s.ink}" stroke-width="7"/><path d="M52-56 L12-34 L16-10 Q42-4 52-26Z" fill="#fff" stroke="{s.ink}" stroke-width="7"/><circle cx="-22" cy="-22" r="7" fill="{s.ink}"/><circle cx="26" cy="-22" r="7" fill="{s.ink}"/><path d="M-58-66L-4-42M64-70L8-42" stroke="{s.ink}" stroke-width="13" stroke-linecap="round"/>',
              'dizzy':f'<g stroke="{s.ink}" stroke-width="12" stroke-linecap="round"><path d="M-44-50l26 26m0-26l-26 26M14-50l26 26m0-26l-26 26"/></g>',
              'wink':f'<path d="M-50-32q20-22 40 0" fill="none" stroke="{s.ink}" stroke-width="12" stroke-linecap="round"/><ellipse cx="32" cy="-34" rx="17" ry="21" fill="#fff" stroke="{s.ink}" stroke-width="7"/><circle cx="29" cy="-30" r="9" fill="{s.ink}"/>'}[face]
        mouth={'grin':f'<path d="M-48 14 Q2 34 56 8 Q50 66 6 68 Q-38 66 -48 14Z" fill="{s.ink}" stroke="{s.ink}" stroke-width="7" stroke-linejoin="round"/><path d="M-42 19 Q2 36 50 14 L47 30 Q2 50 -39 35Z" fill="#fff"/><path d="M-22 26v16M0 29v16M24 25v16" stroke="{s.ink}" stroke-width="5"/><path d="M-20 60 Q4 44 30 58 Q8 70-20 60Z" fill="#ff7b7b"/>',
              'dizzy':f'<path d="M-34 22q12-16 22 0t22 0t22 0" fill="none" stroke="{s.ink}" stroke-width="11" stroke-linecap="round"/><path d="M-4 24 q18 4 20 0 l2 34 q-12 16 -22 0Z" fill="#ff8f9b" stroke="{s.ink}" stroke-width="7"/>',
              'wink':f'<path d="M-34 14 Q4 48 46 8" fill="none" stroke="{s.ink}" stroke-width="11" stroke-linecap="round"/><path d="M6 30 q22 2 26-10 l8 26 q-16 22-32 4Z" fill="#ff8f9b" stroke="{s.ink}" stroke-width="7"/>'}[face]
        return f'''<g><path d="M-78-70 C-96 10 -70 92 -10 138 C36 176 96 178 132 150 C92 150 70 128 74 92 C84 40 98-10 84-72 C60-118 -52-120 -78-70Z" fill="{c[1]}" stroke="{s.ink}" stroke-width="11" stroke-linejoin="round"/><path d="M84-72 C98-10 84 40 74 92 C70 128 92 150 132 150 C60 160 30 110 44 40 C52-10 56-60 40-98 C60-94 76-86 84-72Z" fill="{c[2]}"/><path d="M-62-62 C-72-6 -62 40 -38 74" fill="none" stroke="{c[0]}" stroke-width="17" stroke-linecap="round"/><path d="M-60-64 C-64-40 -64-26 -62-10" fill="none" stroke="#ffd9c9" stroke-width="8" stroke-linecap="round"/>
<path d="M-84-74 C-70-104 -40-92 -26-108 C-12-88 14-90 24-108 C40-90 74-100 92-74 C66-84 52-66 36-78 C20-62 -8-62 -22-80 C-40-64 -62-82 -84-74Z" fill="#3fa535" stroke="{s.ink}" stroke-width="10" stroke-linejoin="round"/><path d="M-4-98 C-10-130 6-150 34-160 L46-140 C24-134 18-120 18-98Z" fill="#6ccb3f" stroke="{s.ink}" stroke-width="10" stroke-linejoin="round"/>{eyes}{mouth}</g>'''
    def flame(s,k=1): return f'<g transform="scale({k})"><path d="M0 120 C-80 120 -104 50 -70-6 C-62 20 -50 24 -44 18 C-62-40 -20-90 10-128 C6-84 40-66 50-26 C60-34 62-48 60-64 C96-18 110 120 0 120Z" fill="#ff5a12" stroke="{s.ink}" stroke-width="11" stroke-linejoin="round"/><path d="M0 108 C-48 108 -58 60 -34 24 C-28 42 -18 40 -14 34 C-20 0 2-26 14-44 C14-12 44 6 46 44 C52 90 30 108 0 108Z" fill="#ffc21a"/><path d="M2 104 C-22 104 -28 78 -10 56 C0 66 12 52 12 40 C30 62 30 104 2 104Z" fill="#fff3c4"/></g>'
    def burst(s,n,r0,r1,fill,seed=1):
        g=random.Random(seed); p=[]
        for i in range(n*2): r=(r1 if i%2==0 else r0)*(1+g.uniform(-.07,.07)); a=i/n*math.pi; p.append(f'{r*math.cos(a):.0f},{r*math.sin(a):.0f}')
        return f'<polygon points="{" ".join(p)}" fill="{fill}" stroke="{s.ink}" stroke-width="11" stroke-linejoin="round"/>'
    def text(s,t,size,fill,font='Kanit',sw=16,extra='',dy=.34): return f'<g {extra}><text text-anchor="middle" y="{size*dy:.0f}" font-family="{font}" font-size="{size}" fill="{s.ink}" stroke="{s.ink}" stroke-width="{sw}" stroke-linejoin="round" transform="translate(6,9)">{t}</text><text text-anchor="middle" y="{size*dy:.0f}" font-family="{font}" font-size="{size}" fill="{fill}" stroke="{s.ink}" stroke-width="{sw}" stroke-linejoin="round" paint-order="stroke">{t}</text></g>'
    def skull(s): return f'<g><path d="M-86-20 C-90-104 90-104 86-20 C86 14 70 28 58 36 L54 78 L-54 78 L-58 36 C-70 28-86 14-86-20Z" fill="#fff4e0" stroke="{s.ink}" stroke-width="11" stroke-linejoin="round"/><path d="M86-20C86 14 70 28 58 36L54 78L20 78C44 40 62-20 40-74C70-62 84-44 86-20Z" fill="#e9cfae"/><path d="M-60-8 C-60-38 -14-40 -12-10 C-12 16 -56 20-60-8Z M60-8 C60-38 14-40 12-10 C12 16 56 20 60-8Z M0 16 L-12 36 L12 36Z" fill="{s.ink}"/><circle cx="-36" cy="-8" r="9" fill="#ff3b1f"/><circle cx="36" cy="-8" r="9" fill="#ff3b1f"/><path d="M-32 78V52M-11 78V54M11 78V54M32 78V52" stroke="{s.ink}" stroke-width="8"/><path d="M-30-88C-60-140 -10-170 -6-206 C24-176 6-160 22-144 C30-152 32-160 30-168 C66-130 50-100 30-86Z" fill="#ff5a12" stroke="{s.ink}" stroke-width="10" stroke-linejoin="round"/><path d="M-10-92C-22-120 4-132 4-152 C24-130 26-108 14-92Z" fill="#ffc21a"/></g>'
    def lips(s): return f'<g><path d="M-110-6 C-70-66 -30-62 0-40 C30-62 70-66 110-6 C70 66 -70 66 -110-6Z" fill="#e4162b" stroke="{s.ink}" stroke-width="11" stroke-linejoin="round"/><path d="M-82-4 C-30-26 30-26 82-4 C40 26-40 26-82-4Z" fill="{s.ink}"/><path d="M-66-10 C-24-24 24-24 66-10 L60 0 C20-8-20-8-60 0Z" fill="#fff"/><path d="M-34 8 C-10-2 14-2 38 8 L44 78 C40 122-34 122-38 78Z" fill="#ff7f93" stroke="{s.ink}" stroke-width="10"/><path d="M2 16V84" stroke="#c93a58" stroke-width="7" stroke-linecap="round"/><path d="M-84-24C-62-44-44-44-30-40" stroke="#ff9a9a" stroke-width="9" fill="none" stroke-linecap="round"/></g>'
    def mortar(s): return f'<g><path d="M20-20 L84-130 a18 18 0 0 1 32 18 L58 0Z" fill="#c98a4b" stroke="{s.ink}" stroke-width="11"/><path d="M-96-24 H96 C96 50 60 72 40 84 L52 112 H-52 L-40 84 C-60 72-96 50-96-24Z" fill="#6c7787" stroke="{s.ink}" stroke-width="11" stroke-linejoin="round"/><path d="M96-24C96 50 60 72 40 84L52 112H14C30 70 56 40 56-24Z" fill="#47505f"/><ellipse cx="0" cy="-24" rx="96" ry="26" fill="#39414e" stroke="{s.ink}" stroke-width="11"/><path d="M-60-24C-40-60-20-20 6-40S50-46 62-22Q0 2-60-24Z" fill="#e4162b" stroke="{s.ink}" stroke-width="7"/></g>'
    def eye(s): return f'<g><circle r="72" fill="#fff" stroke="{s.ink}" stroke-width="11"/><circle cx="8" cy="4" r="38" fill="#12b5a6" stroke="{s.ink}" stroke-width="8"/><circle cx="8" cy="4" r="17" fill="{s.ink}"/><circle cx="-6" cy="-10" r="9" fill="#fff"/><path d="M-64 6l26-8l-10 16m-8-50l24 14M20 66l-2-24l18 12" stroke="#e4162b" stroke-width="6" fill="none"/></g>'
    def bolt(s): return f'<path d="M20-110 L-54 14 H-6 L-26 112 L62-28 H10 L44-110Z" fill="#ffd21f" stroke="{s.ink}" stroke-width="12" stroke-linejoin="round"/>'
    def star(s,c='#ffd21f'): return f'<polygon points="'+' '.join(f'{(78 if i%2==0 else 34)*math.sin(i*math.pi/5):.0f},{-(78 if i%2==0 else 34)*math.cos(i*math.pi/5):.0f}' for i in range(10))+f'" fill="{c}" stroke="{s.ink}" stroke-width="12" stroke-linejoin="round"/>'
    def bottle(s): return f'<g><path d="M-24-140h48v40c36 24 40 44 40 76V112q0 18-18 18H-46q-18 0-18-18V-24c0-32 4-52 40-76Z" fill="#e4162b" stroke="{s.ink}" stroke-width="11"/><path d="M-30-172h60v40h-60Z" fill="#3fa535" stroke="{s.ink}" stroke-width="10"/><rect x="-64" y="-14" width="128" height="104" fill="#fff4e0" stroke="{s.ink}" stroke-width="9"/><g transform="translate(-4,30) scale(.34) rotate(20)">{s.chili("grin")}</g><path d="M-46-40q2-22 18-34" stroke="#ff9a8a" stroke-width="11" fill="none" stroke-linecap="round"/></g>'
    def tag(s,t,bg,fg,w,size=70,font='Kanit'): return f'<g><path d="M{-w}-52 H{w} L{w-16} 0 L{w} 52 H{-w} L{-w+16} 0Z" fill="{bg}" stroke="{s.ink}" stroke-width="10" stroke-linejoin="round"/><text text-anchor="middle" y="{size*.34:.0f}" font-family="{font}" font-size="{size}" fill="{fg}">{t}</text></g>'
    def round(s,top,mid,c): return f'<g><circle r="112" fill="{c}" stroke="{s.ink}" stroke-width="11"/><circle r="92" fill="none" stroke="#fff4e0" stroke-width="5" stroke-dasharray="3 9"/>'+s.text(mid,92,'#fff4e0','Kanit',14)+f'<path id="q" d="M-76 0A76 76 0 0 1 76 0" fill="none"/><text font-family="TitanOne" font-size="25" fill="#ffd21f" letter-spacing="3"><textPath href="#q" startOffset="50%" text-anchor="middle">{top}</textPath></text><text text-anchor="middle" y="74" font-family="TitanOne" font-size="22" fill="#ffd21f">SPICY</text></g>'
    def list(s):
        W='#fff4e0'
        return [(s.chili('grin'),1.25,3),(s.chili('dizzy',('#ffd76a','#ff9d12','#c85e05')),1.0,2),(s.chili('wink',('#a8e66a','#46b13a','#1f7a2c')),.95,2),(s.burst(13,96,150,'#ffd21f')+s.text('เผ็ด!',104,'#e4162b','Kanit',18),1.05,3),(s.burst(11,104,150,'#e4162b',4)+s.text('แซ่บ',108,'#fff4e0','Kanit',18),1.0,3),(s.skull(),.92,3),(s.flame(),.8,3),(s.lips(),.85,2),(s.mortar(),.85,2),(s.eye(),.75,2),(s.bolt(),.7,3),(s.star(),.6,3),(s.star('#12b5a6'),.5,3),(s.bottle(),.85,2),(s.tag('พริก 100 เม็ด',s.ink,'#ffd21f',250),.8,2),(s.tag('HOT HOT HOT','#ffd21f',s.ink,250,62,'TitanOne'),.72,2),(s.tag('ไฟลุก','#12b5a6',W,140,84),.8,2),(s.round('LEVEL 99','เผ็ดมาก','#b30f1f') if 0 else s.round('LEVEL  99','99','#b30f1f'),.85,2),(s.text('ซี้ด~',130,'#12b5a6','Kanit',20),.8,2),(s.text('BURN',120,'#ff5a12','TitanOne',20),.8,2)]
    def sheet(s,W,H,seed,size,gap,wrap=False,bg=1):
        g=random.Random(seed); L=s.list(); out=[]; pts=[]
        bgx=f'<rect width="{W}" height="{H}" fill="{s.ink}"/>'
        for i in range(int(W*H/52000)):
            x,y=g.uniform(0,W),g.uniform(0,H); q=g.uniform(60,190); c=g.choice(['#e4162b','#ffd21f','#12b5a6','#ff5a12','#b30f1f']); bgx+=f'<g transform="translate({x:.0f},{y:.0f}) rotate({g.uniform(0,360):.0f})"><path d="M{-q}-14Q0-46 {q} -10Q{q*.6:.0f} 22 0 18T{-q} 20Z" fill="{c}"/></g>'
        for i in range(0,W,26):
            for j in range(0,H,26): bgx+=f'<circle cx="{i+(13 if (j//26)%2 else 0)}" cy="{j}" r="4.2" fill="{s.ink}" opacity=".55"/>'
        bag=[]; tries=0
        for layer,(k,m) in enumerate(((1.0,.62),(1.0,.80),(.62,.62))):
            for _ in range(2600):
                x,y=g.uniform(-40,W+40),g.uniform(-20,H+20); r=size*k
                if any(math.hypot(min(abs(x-a),W-abs(x-a)) if 0 else x-a,min(abs(y-b),H-abs(y-b)) if wrap else y-b)<(r+q)*m*gap for a,b,q,l in pts if l==layer): continue
                pts.append((x,y,r,layer)); 
                if not bag: bag=[i for i,(a,b,n) in enumerate(L) for _ in range(n)]; g.shuffle(bag)
                a,b,n=L[bag.pop()]; z=b*k*size/150; rot=g.uniform(-28,28)+(0 if g.random()<.75 else g.choice((-60,60)))
                for dy in((0,H,-H) if wrap else (0,)):
                    if -260<y+dy<H+260: out.append(f'<g filter="url(#die)"><g transform="translate({x:.0f},{y+dy:.0f}) rotate({rot:.0f}) scale({z:.3f})">{a}</g></g>')
        return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><defs><filter id="die" x="-30%" y="-30%" width="160%" height="160%"><feMorphology in="SourceAlpha" operator="dilate" radius="{size*.055:.1f}" result="a"/><feFlood flood-color="#fffaf0"/><feComposite in2="a" operator="in" result="w"/><feGaussianBlur in="a" stdDeviation="{size*.035:.1f}" result="b"/><feOffset in="b" dx="{size*.03:.1f}" dy="{size*.05:.1f}" result="o"/><feFlood flood-color="#000" flood-opacity=".65"/><feComposite in2="o" operator="in" result="s"/><feMerge><feMergeNode in="s"/><feMergeNode in="w"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>{bgx}{"".join(out)}</svg>'''
    def page(s,svg): return f'<!DOCTYPE html><meta charset="utf-8"><style>@font-face{{font-family:Kanit;src:url({s.fonts}Kanit-BlackItalic.ttf)}}@font-face{{font-family:TitanOne;src:url({s.fonts}TitanOne-Regular.ttf)}}body{{margin:0;background:transparent}}svg{{display:block}}</style>{svg}'
    def wave(s,W,H):
        g=random.Random(4); o=f'<rect width="{W}" height="{H}" fill="#f3ead8"/><circle cx="2960" cy="345" r="200" fill="#d8211d"/>'; R=118
        for j in range(-1,int(H/(R*.5))+3):
            for i in range(-1,int(W/(R*2))+3):
                x=i*R*2+(R if j%2 else 0); y=j*R*.5+H*.30+70*math.sin(x/420); 
                if y<H*.40+150*math.sin(x/520+1.0): continue
                o+=''.join(f'<circle cx="{x:.0f}" cy="{y+R:.0f}" r="{R*q:.0f}" fill="{c}"/>' for q,c in((1,'#14161c'),(.90,'#f3ead8'),(.74,'#14161c'),(.62,'#f3ead8'),(.46,'#14161c'),(.33,'#f3ead8'),(.18,'#14161c')))
        for k in (0,1,2,3,4,5,8):
            x=120+k*430+g.uniform(-60,60); y=H*.40+150*math.sin(x/520+1.0); q=g.uniform(.8,1.35); o+=f'<g transform="translate({x:.0f},{y:.0f}) scale({q:.2f})"><path d="M-190 150C-170 20-90-90 40-110C120-120 170-70 160-20C150 20 100 30 84 0C74-22 96-40 112-28C96-72 20-62-20-10C-50 30-50 100-40 150Z" fill="#14161c"/><path d="M-160 150C-140 40-70-60 34-84C-30-50-74 40-80 150Z" fill="#f3ead8"/><g fill="#f3ead8" stroke="#14161c" stroke-width="9"><circle cx="66" cy="-124" r="22"/><circle cx="118" cy="-112" r="17"/><circle cx="162" cy="-70" r="20"/><circle cx="182" cy="-20" r="13"/><circle cx="20" cy="-136" r="13"/><circle cx="206" cy="-96" r="9"/></g></g>'
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">{o}</svg>'
    def cyber(s,W,H):
        g=random.Random(9); o=''; C=['#19f0d8','#19f0d8','#19f0d8','#ff2e88']
        for k in range(34):
            x=g.uniform(-200,W*.8); y=round(g.uniform(40,H-40)/36)*36; c=g.choice(C); P=[(x,y)]
            for _ in range(g.randint(3,7)):
                L=g.choice((120,190,280,380)); x+=L; P.append((x,y)); d=g.choice((-1,1))*g.choice((36,72)); 
                if 30<y+d<H-30: y+=d; x+=abs(d); P.append((x,y))
            w=g.choice((6,6,9,13)); o+=f'<polyline points="{" ".join(f"{a:.0f},{b:.0f}" for a,b in P)}" fill="none" stroke="{c}" stroke-width="{w}"/><circle cx="{P[0][0]:.0f}" cy="{P[0][1]:.0f}" r="15" fill="none" stroke="{c}" stroke-width="8"/><circle cx="{P[-1][0]:.0f}" cy="{P[-1][1]:.0f}" r="17" fill="{c}"/>'
        for i in range(60): o+=f'<rect x="{i*60}" y="{H*.5-2:.0f}" width="{34 if i%5 else 50}" height="{5 if i%5 else 14}" fill="#19f0d8" opacity=".8"/>'
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">{o}</svg>'

    def run(s,out):
        out=pathlib.Path(out); out.mkdir(parents=True,exist_ok=True)
        for name,svg in (("chili",s.sheet(3600,900,7,150,1.0)),("wave",s.wave(3600,900)),("cyber",s.cyber(3600,900))): (out/(name+".html")).write_text(s.page(svg),encoding="utf-8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(prog="print_art.example.py"); parser.add_argument("--out",required=True)
    fonts=(pathlib.Path(__file__).resolve().parents[2]/"poster-forge"/"engine"/"fonts").as_uri()+"/"
    StickerArt(fonts).run(parser.parse_args().out)
