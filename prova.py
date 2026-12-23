"""Controlla i file e simula le prossime sere. Uso: python prova.py [AAAA-MM-GG da mostrare]"""
import sys,json,io,contextlib
import valdarno_in_tasca as v
from datetime import *
D=date.fromisoformat
def m(code=3,mn=2,mx=10,w=20):
    ds=[(date.today()+timedelta(n-10)).isoformat() for n in range(70)]
    return json.dumps({"daily":{"time":ds,"weather_code":[code]*70,"temperature_2m_min":[mn]*70,"temperature_2m_max":[mx]*70,"wind_gusts_10m_max":[w]*70,"precipitation_sum":[0]*70}})
assert v.allerta_meteo(date.today(),m()) is None
for k in (dict(code=75),dict(w=80),dict(mn=-5),dict(code=95),dict(mx=39)): assert v.allerta_meteo(date.today(),m(**k))
for f,k,wd in(('scadenze','esce',0),('consigli','mercoledi',2),('curiosita','sabato',5),('sondaggi','sabato',5),('idee','venerdi',4)):
    for r in v.leggi_csv(f+'.csv'):
        assert None not in r and None not in r.values(),r
        assert not r[k] or D(r[k]).weekday()==wd,r
v.scarica=lambda u:m(); v.raccogli=lambda a,p:{}
import os;os.environ.pop('GITHUB_ACTIONS',None);os.environ.pop('TELEGRAM_TOKEN',None)
show=set(sys.argv[1:]);g=date.today()
fine=g+timedelta(28)
while g<=fine:
    b=io.StringIO();sys.argv=['x','--data',g.isoformat()]
    with contextlib.redirect_stdout(b): v.main()
    o=b.getvalue();ms=[x.strip() for x in o.split('-'*40) if x.strip()]
    print(g,v.GIORNI[g.weekday()][:3],[ (x.split('\n')[0][:32],len(x)) for x in ms])
    if g.isoformat() in show: print(o)
    g+=timedelta(1)
