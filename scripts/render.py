"""Generate original, public-data-only GitHub profile dashboard. Python stdlib only."""
from datetime import date, datetime, timezone, timedelta
from html import escape
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import quote
from pathlib import Path
from collections import Counter
import json, math, re, xml.etree.ElementTree as ET

USER='sidunya-lab'
ROOT=Path(__file__).resolve().parent.parent
def get(url):
    req=Request(url,headers={'User-Agent':'sidunya-lab-profile-dashboard','Accept':'application/json' if 'api.github.com/' in url else 'text/html'})
    with urlopen(req,timeout=30) as response: return response.read().decode('utf-8')
def api(path): return json.loads(get('https://api.github.com'+path))

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__(); self.dates={}; self.counts={}; self.target=None; self.buf=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='td' and 'ContributionCalendar-day' in a.get('class','') and a.get('data-date') and a.get('id'):
            self.dates[a['id']]=date.fromisoformat(a['data-date'])
        if tag=='tool-tip' and a.get('for'):
            self.target=a['for']; self.buf=[]
    def handle_data(self,data):
        if self.target: self.buf.append(data)
    def handle_endtag(self,tag):
        if tag=='tool-tip' and self.target:
            s=' '.join(self.buf).strip()
            m=re.match(r'(No|[\d,]+)\s+contribution[s]?\b',s,re.I)
            if m: self.counts[self.target]=0 if m[1].lower()=='no' else int(m[1].replace(',',''))
            self.target=None
    def series(self):
        result={self.dates[k]:v for k,v in self.counts.items() if k in self.dates}
        if len(result)<350 or len(result)!=len(self.dates): raise ValueError('Incomplete publicly visible contribution calendar')
        keys=sorted(result)
        if any((b-a).days!=1 for a,b in zip(keys,keys[1:])): raise ValueError('Noncontiguous calendar')
        return {k:result[k] for k in keys[-365:]}

def snapshot():
    parser=Calendar();parser.feed(get('https://github.com/users/'+USER+'/contributions')); days=parser.series()
    repos=api('/users/'+USER+'/repos?per_page=100&type=owner')
    repos=[r for r in repos if not r['private'] and not r['fork'] and not r.get('archived',False) and r['owner']['login']==USER]
    if len(repos)>=100: raise ValueError('Repository page exceeded')
    langs=Counter()
    for repo in repos:
        if repo['name']==USER: continue
        langs.update(api('/repos/'+USER+'/'+quote(repo['name'])+'/languages'))
    prs=api('/search/issues?q='+quote('author:'+USER+' is:pr is:merged is:public')+'&per_page=1')
    if prs.get('incomplete_results'): raise ValueError('Incomplete pull request search')
    return days,repos,langs,int(prs['total_count'])

THEMES={
'dark':dict(bg='#101a24',panel='#172735',text='#eef6ed',muted='#a5b8c2',grid='#2a414c',empty='#263b42',top='#9ddb78',left='#46865d',right='#256646',hot='#c8f387',accent='#c6f36f',line='#455b66'),
'light':dict(bg='#f5f8f5',panel='#ffffff',text='#18342b',muted='#536e65',grid='#d7e3d9',empty='#dfe9df',top='#71b960',left='#448851',right='#357044',hot='#a0d96a',accent='#397930',line='#ccdcd0')}
def t(x,y,s,size,color,weight='400',anchor='start'):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>'
def rect(x,y,w,h,fill,rx=0,stroke=None):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'+(f' stroke="{stroke}"' if stroke else '')+'/>'
def poly(coords,color,extra=''):
    return '<polygon points="'+' '.join(f'{x:.1f},{y:.1f}' for x,y in coords)+f'" fill="{color}" {extra}/>'
def start(w,h,p,title,desc):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc"><title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc><style>text{{font-family:system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif;font-variant-numeric:tabular-nums}} @media(prefers-reduced-motion:no-preference){{.active-bar{{animation:reveal 1.15s ease-out both;animation-delay:var(--delay)}} @keyframes reveal{{from{{opacity:.24;transform:translateY(5px)}}to{{opacity:1;transform:translateY(0)}}}}}}</style>',rect(0,0,w,h,p['bg'],26)]
def streak(ds):
    longest=cur=0
    for v in ds:
        cur=cur+1 if v else 0;longest=max(longest,cur)
    return longest,cur
def hero(days,p):
    keys=sorted(days); vals=[days[k] for k in keys]; total=sum(vals); active=sum(v>0 for v in vals); longest,current=streak(vals)
    best=max(vals); best_date=keys[vals.index(best)];first=keys[0]-timedelta(days=(keys[0].weekday()+1)%7)
    x0,y0=164,258; sx,sy=18.1,2.8; dx,dy=-11.3,9.8
    a=start(1200,625,p,'Padel AmbassadoR — GitHub activity',f'{total} contributions visible on the GitHub public calendar, {active} active days, longest streak {longest}.')
    a += [t(50,58,'Padel AmbassadoR  /  sidunya lab',15,p['accent'],'700'), t(50,108,'Code in motion.',45,p['text'],'750'),t(52,142,'365-day activity court  •  publicly visible GitHub data',19,p['muted'])]
    for i,(label,value,sub) in enumerate([('CONTRIBUTIONS',f'{total:,}','Visible calendar'),('ACTIVE DAYS',str(active),f'of {len(keys)} days'),('LONGEST STREAK',str(longest),'consecutive days'),('CURRENT STREAK',str(current),'consecutive days')]):
        xx=50+i*280; a += [rect(xx,168,260,94,p['panel'],13,p['line']),t(xx+16,194,label,12,p['muted'],'650'),t(xx+16,229,value,31,p['text'],'750'),t(xx+244,244,sub,12,p['muted'],anchor='end')]
    y0=322
    def tile(x,y,h,col):
        ux,uy=sx-2.5,sy-.4;vx,vy=dx+1.5,dy-1.1
        A=(x,y-h);B=(x+ux,y+uy-h);C=(x+ux+vx,y+uy+vy-h);D=(x+vx,y+vy-h)
        if h>0:
            a.append(poly([D,C,(C[0],C[1]+h),(D[0],D[1]+h)],p['left']))
            a.append(poly([B,C,(C[0],C[1]+h),(B[0],B[1]+h)],p['right']))
        a.append(poly([A,B,C,D],col))
    cells=[]
    for k in keys:
        n=(k-first).days; w,r=divmod(n,7); cells.append((w,r,k,days[k]))
    # Back-to-front painter order; base and bars share the same isometric projection.
    for w,r,k,v in sorted(cells,key=lambda c:c[0]*sy+c[1]*dy):
        x=x0+w*sx+r*dx; y=y0+w*sy+r*dy
        h=0 if not v else 10+58*math.sqrt(v/max(1,best))
        if v:a.append(f'<g class="active-bar" style="--delay:{w*.012:.2f}s">')
        tile(x,y,h,p['empty'] if not v else p['hot'] if v==best else p['top'])
        if v:a.append('</g>')
    for k in (d for d in keys if d.day==1):
        w=(k-first).days//7; x=x0+w*sx; y=y0+w*sy-14
        # Every other month labelled on the rising edge.
        if k.month%2==1: a.append(t(round(x),round(y),k.strftime('%b'),12,p['muted']))
    a += [rect(50,559,1100,1,p['line']),t(50,589,f'Peak  {best}  /  {best_date.strftime("%d %b %Y")}',16,p['text'],'650'),t(1150,589,f'{keys[0].isoformat()} — {keys[-1].isoformat()}',15,p['muted'],anchor='end'),'</svg>']
    return ''.join(a)
def stats(days,repos,langs,prs,p):
    months=Counter({(k.year,k.month):0 for k in days});months.update({m:sum(v for k,v in days.items() if (k.year,k.month)==m) for m in months})
    stars=sum(r['stargazers_count'] for r in repos);forks=sum(r['forks_count'] for r in repos)
    a=start(1200,465,p,'Public project dashboard',f'{len(repos)} public original repositories; {prs} public merged PRs; {stars} stars; {forks} forks.')
    a += [t(50,53,'LAB  /  PROJECT INTELLIGENCE',14,p['accent'],'700'),t(50,97,'Work in numbers.',36,p['text'],'750')]
    for i,(label,val) in enumerate([('PUBLIC REPOS',len(repos)),('MERGED PUBLIC PRs',prs),('STARS',stars),('FORKS',forks)]):
        xx=50+i*280;a += [rect(xx,120,260,77,p['panel'],12,p['line']),t(xx+16,145,label,12,p['muted'],'650'),t(xx+16,181,str(val),30,p['text'],'750')]
    a += [rect(50,220,670,207,p['panel'],14,p['line']),t(68,247,'Monthly activity',18,p['text'],'650'),rect(738,220,412,207,p['panel'],14,p['line']),t(758,247,'Public code by language',18,p['text'],'650')]
    items=sorted(months.items()); largest=max(1,max(months.values()));bar=634/len(items)
    for i,((yr,mo),v) in enumerate(items):
        xx=68+i*bar; h=100*v/largest;a += [rect(round(xx+5,1),round(375-h,1),round(bar-11,1),round(h if h else 2,1),p['top'] if v else p['empty'],3),t(round(xx+bar/2),399,date(yr,mo,1).strftime('%b'),11,p['muted'],anchor='middle')]
        if v:a.append(t(round(xx+bar/2),round(366-h),v,12,p['text'],weight='650',anchor='middle'))
    total=sum(langs.values());y=285
    if not total:a.append(t(758,y,'No public language data',15,p['muted']))
    for name,count in langs.most_common(4):
        pc=100*count/total; a += [t(758,y,name,15,p['text'],'550'),t(1129,y,f'{pc:.1f}%',14,p['muted'],anchor='end'),rect(758,y+8,370,8,p['empty'],4),rect(758,y+8,round(370*pc/100,1),8,p['accent'],4)]; y+=38
    a += [t(50,451,'Source: public GitHub profile & REST API  •  Profile dashboard excluded from language mix',12,p['muted']),'</svg>']
    return ''.join(a)
def main():
    days,repos,langs,prs=snapshot()
    print(json.dumps({'calendar_days':len(days),'visible_contributions':sum(days.values()),'active_days':sum(v>0 for v in days.values()),'public_repos':len(repos),'public_merged_prs':prs,'languages':dict(langs)},ensure_ascii=False))
    output=ROOT/'assets';output.mkdir(exist_ok=True)
    for theme,p in THEMES.items():
        for name,svg in [('activity',hero(days,p)),('overview',stats(days,repos,langs,prs,p))]:
            ET.fromstring(svg)
            path=output/f'{name}-{theme}.svg';tmp=path.with_suffix('.tmp');tmp.write_text(svg,encoding='utf-8');tmp.replace(path)
if __name__=='__main__': main()
