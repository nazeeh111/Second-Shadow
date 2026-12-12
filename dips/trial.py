"""Conditional injection-recovery experiment on published photometry. Python 3.10+."""
from math import pi, sqrt
from cmath import exp as cexp
import csv, json, hashlib, sys, subprocess, random, os
from statistics import median
from bisect import bisect_left
from itertools import accumulate
from pathlib import Path
from extract import load
os.chdir(Path(__file__).parent)

# 1D Fresnel diffraction by an opaque strip (Babinet), incident amplitude 1.
# Midpoint integrals of exp(i*pi*x^2/2) in dimensionless Fresnel coordinates.
def fresnel(n):
    tab=list(accumulate((cexp(.5j*pi*((i+.5)/n)**2)/n for i in range(12*n)),initial=0j))
    def lookup(x):
        j=round(abs(x)*n)
        return (1 if x>=0 else -1)*(tab[j] if j<len(tab) else .5+.5j)
    return lookup

V=14.5  # km/s
AU=149597870.7 # km
SCALES=[sqrt(w*1e-12*2.2023*AU/2) for w in (550,700)]
def profile(chord,step=0.0005,n=2048):
    integ=fresnel(n)
    def intensity(x,F):
        return abs(1-(integ((x+chord/2)/F)-integ((x-chord/2)/F))/(1+1j))**2
    # Three-point projected stellar blur, offsets in km
    def loss(x):
        return 1-sum(weight*intensity(x+off,F) for off,weight in
                      ((-.05,.25),(0,.5),(.05,.25)) for F in SCALES)/len(SCALES)
    half=round(2/step)
    tab=list(accumulate((step*loss((i+.5)*V*step) for i in range(half)),initial=0))
    def integral(t):
        return (1 if t>=0 else -1)*tab[min(half,round(abs(t)/step))]
    return lambda x,e:(integral(x+e/2)-integral(x-e/2))/e

def clips(path):
    rows=load(Path(path).read_bytes().splitlines())
    t,y,_=zip(*rows)
    dt=median(b-a for a,b in zip(t,t[1:]))
    assert 0<dt<1.1 and .5<median(y)<1.5 and all(a<b for a,b in zip(t,t[1:]))
    # Entire 20 s chunks outside the original event, no selection by noise.
    out=[]
    for a,b in [(t[0],-45),(45,t[-1])]:
        while a+20<=b:
            i,j=map(lambda z:bisect_left(t,z),(a,a+20))
            u=t[i:j]
            if len(u)>=18 and max(v-w for w,v in zip(u,u[1:]))<1.2*dt:
                m=median(y[i:j])
                out.append(([z-a for z in u],[v/m for v in y[i:j]]))
            a+=20
    assert out
    return dt,out

def run(files):
    main=random.Random(3961221)
    extra=random.Random(3961223)
    trials=[]
    summary={'files':{},'grid':{},'cells':[]}
    for path in files:
        dt,blocks=clips(path)
        summary['files'][path]=dict(cadence_s=dt,blocks=len(blocks),sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())
        for k,(t,y) in enumerate(blocks):
            trials.append((path,0,0,0,k,None,t,y))
        for d in (4.3,4.8,38,5.78,26.66):
            rng = main if d in (4.3,4.8,38) else extra
            for b in (0,.9):
                chord=d*sqrt(1-b*b)
                f=profile(chord)
                fine=profile(chord,.00025,4096)
                summary['grid'][str((path,d,b))]=max(abs(f(i*.0031,dt)-fine(i*.0031,dt)) for i in range(650))
                for fraction in (1,.5):
                    for _ in range(256):
                        k=rng.randrange(len(blocks))
                        t,flux=blocks[k]
                        center=rng.uniform(3,17)
                        depth=(1-10**(-.4*1.3))*fraction
                        y=[v-depth*f(s-center,dt) if abs(s-center)<2.6 else v for s,v in zip(t,flux)]
                        trials.append((path,d,b,fraction,k,center,t,y))
    main.shuffle(trials)
    payload=''.join(json.dumps(row[-2:])+'\n' for row in trials)
    summary['challenge_sha256']=hashlib.sha256(payload.encode()).hexdigest()
    pred=subprocess.run([sys.executable,'-I','detector.py'],input=payload,capture_output=True,text=True,check=True).stdout
    summary['predictions_sha256']=hashlib.sha256(pred.encode()).hexdigest()
    cells={}
    with open('scores.csv','w',newline='') as fp:
        w=csv.writer(fp)
        w.writerow('index,file,D_km,b_over_R,star_fraction,block,injected_s,detected_s,alarm_if_blank_else_recovered'.split(','))
        for i,(row,guess) in enumerate(zip(trials,pred.splitlines(),strict=True)):
            path,d,b,fraction,k,center,t,y=row
            hit=json.loads(guess)
            dt=summary['files'][path]['cadence_s']
            ok=hit is not None and (center is None or abs(hit-center)<=max(dt,.1,.2*d*sqrt(1-b*b)/V))
            w.writerow([i,*row[:-2],hit,int(ok)])
            cells.setdefault(row[:4],[]).append(int(ok))
    # Simultaneous one-sided Clopper-Pearson lower limits over injection cells,
    # conditional on these fixed files. Controls enumerate the finite blocks.
    from math import comb
    for (path,d,b,fraction),values in sorted(cells.items()):
        k,n=sum(values),len(values)
        low,hi=0.,1.
        for _ in range(50):
            p=(low+hi)/2
            if sum(comb(n,i)*p**i*(1-p)**(n-i) for i in range(k,n+1))>.05/(20*len(files)): hi=p
            else: low=p
        a=dict(file=path,D=d,b_R=b,f=fraction,hits=k,N=n,lower95_family=low if d else None)
        print(path,d,b,fraction,k,n,round(low,4) if d else 'blank')
        summary['cells'].append(a)
    Path('report.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':
    run(sorted(str(p) for p in Path('.').glob('20*.txt')))
