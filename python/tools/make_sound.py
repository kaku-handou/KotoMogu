#モニターで 2027→2127年と進むときの音 monitor/sounds/toki.wav を作る（計算だけで作るので、著作権の心配がない）
#  作り直すとき：python フォルダで .venv\Scripts\python.exe -m tools.make_sound monitor\sounds\toki.wav（scipy が要る）
#  KEYS（[秒, 年の進む速さ]）は、index.html の YEAR_SPEED と同じ数字にそろえる。7秒が 2127年に着く瞬間
import sys,wave
import numpy as np
from scipy.signal import stft,istft,fftconvolve
SR=44100; T=11.0; N=int(SR*T); t=np.arange(N)/SR; R=np.random.default_rng(7)
KEYS=[(0,1.2),(2.0,1.8),(3.6,14),(4.7,38),(6.45,38),(7,5)]
sp=np.interp(t,*zip(*KEYS)); sp[t>7]=0; years=np.cumsum(sp)/SR; sp*=100/years[-1]; years*=100/years[-1]; fast=sp/sp.max()
out=np.zeros(N)
def put(at,x,gain=1):
    i=int(at*SR); n=min(len(x),N-i); out[i:i+n]+=x[:n]*gain
def tone(f,sec,decay,f2=None):
    x=np.arange(int(sec*SR))/SR; ph=2*np.pi*np.cumsum(np.full(len(x),f) if f2 is None else f2+(f-f2)*np.exp(-x/0.07))/SR
    return np.sin(ph)*np.exp(-x/decay)*np.minimum(1,x/0.002)
#1年ごとの「カチ」。速くなるほど、小さく高く
for y in range(1,101):
    i=min(N-1,np.searchsorted(years,y-1e-6)); v=fast[min(i,int(6.99*SR))]; p=1+0.5*v
    put(i/SR,tone(1750*p,0.06,0.011)+0.6*tone(2930*p,0.06,0.007)+0.35*R.standard_normal(int(0.06*SR))*np.exp(-np.arange(int(0.06*SR))/SR/0.0025),0.34*(1-0.72*v))
#10年ごとの「ドン」。時代が 1つ通りすぎる
for y in range(3,103,10):
    if y>98: continue
    i=np.searchsorted(years,y); v=fast[i]; b=tone(95,0.5,0.13,48); put(i/SR,np.tanh(2.2*b),0.16+0.2*v)
#音の高さが変わっていく、風の音
def wind(center,width,amp,seed):
    f,tt,Z=stft(np.random.default_rng(seed).standard_normal(N),SR,nperseg=2048,noverlap=1536)
    c=np.interp(tt,t,center); a=np.interp(tt,t,amp); g=np.exp(-0.5*(np.log2(np.maximum(f,20)[:,None]/c[None,:])/width)**2)/np.sqrt(c/600)[None,:]
    x=istft(Z*g*a[None,:],SR,nperseg=2048,noverlap=1536)[1]; return np.pad(x,(0,max(0,N-len(x))))[:N]
hold=np.interp(t,[0,6.8,6.98,7.0],[1,1,0.12,0]); hold[t>7]=0      #着く直前に、一瞬だけ息をのむ
out+=wind(260*2**(3.6*fast*np.clip(t/7,0,1)),0.55,fast**1.15*hold,1)*2.3
#だんだん高く、明るくなる和音
pad=np.zeros(N); rise=np.clip((t-1.6)/5.2,0,1)
for f,a in ((110,1),(164.8,.8),(220,.7),(277.2,.6),(329.6,.55),(440,.45),(554.4,.35),(659.3,.3)):
    for d in (-0.0022,0.0025): pad+=a*np.sin(2*np.pi*np.cumsum(f*(1+d)*2**(rise**2*1.0))/SR+R.random()*6)*np.clip(rise*8-np.log2(f/110)*2,0,1)
out+=pad*0.034*rise**1.4*hold
#2127年：バサッ
def flap(sec,att,dec,lo,hi,seed):
    n=int(sec*SR); x=np.arange(n)/SR; s=np.fft.rfft(np.random.default_rng(seed).standard_normal(n)); f=np.fft.rfftfreq(n,1/SR)
    s*=1/(1+(f/hi)**4)*(f/lo)**2/(1+(f/lo)**2); y=np.fft.irfft(s,n); y/=np.abs(y).max(); return y*np.minimum(1,x/att)*np.exp(-np.maximum(0,x-att)/dec)
put(6.94,flap(0.8,0.07,0.11,220,2400,3),0.95); put(7.2,flap(0.7,0.08,0.1,260,1700,4),0.4); put(7.72,flap(0.7,0.1,0.12,240,1300,5),0.22)
put(7.0,np.tanh(3*tone(120,1.6,0.42,46)),0.62)
for i,f in enumerate((440,554.4,659.3,880,987.8,1318.5)):          #着いたときの、あたたかい鐘
    put(7.03+0.055*i,sum(a*tone(f*m,3.2,d) for m,a,d in ((1,1,1.1),(2.0,.35,.6),(2.76,.22,.3),(5.4,.08,.12))),0.13)
penta=np.array([880,987.8,1108.7,1318.5,1480,1760,1975.5,2217.5,2637])
for i in range(26):                                                    #羽が舞い落ちる間の、小さなきらめき
    at=7.35+2.6*(i/26)**1.15+0.06*R.random(); put(at,tone(R.choice(penta),0.7,0.16),0.05*(1-0.7*i/26)*(0.5+R.random()))
#部屋のひびき
n=int(2.2*SR); x=np.arange(n)/SR; ir=R.standard_normal(n)*np.exp(-x/0.45); ir=np.convolve(ir,np.ones(6)/6,'same'); ir/=np.sqrt((ir**2).sum())
wet=fftconvolve(out,ir)[:N]; out=out+0.24*wet; out*=np.interp(t,[0,0.02,9.6,11],[0,1,1,0])
out=np.tanh(out*1.05); out*=0.84/np.abs(out).max()
with wave.open(sys.argv[1],'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype('<i2').tobytes())
rms=[round(float(np.sqrt(np.mean(out[int(a*SR):int((a+1)*SR)]**2))),3) for a in range(11)]; print('秒ごとの大きさ',rms)
