"""Replotagem da simulação térmica existente do Fish, sem recalcular o modelo."""
from pathlib import Path
import argparse, csv, datetime as dt, json, math, hashlib, re

HERE = Path(__file__).resolve().parent
VERSION = "2.30.0"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csv',type=Path,default=HERE.parent/'resultados_digital_twin.csv')
    p.add_argument('--output',type=Path,default=HERE.parent/'outputs/temperatura/interativo/index.html')
    p.add_argument('--plotly-js',type=Path,help='Bundle Plotly.js 2.30.0 para gerar HTML autônomo, sem conexão')
    p.add_argument('--license',type=Path,help='Arquivo de avisos de licença do bundle para geração offline')
    a=p.parse_args()
    digest=hashlib.sha256(a.csv.read_bytes()).hexdigest()
    d={k:[] for k in ('timestamps','water','stream','air')}
    with a.csv.open(encoding='utf-8-sig',newline='') as f:
        rows=csv.DictReader(f,delimiter=';')
        prev=None
        for r in rows:
            t=dt.datetime.fromisoformat(r['data'])
            if prev is not None and t-prev!=dt.timedelta(hours=1):
                raise ValueError('Esperado um ciclo horário contínuo.')
            prev=t
            d['timestamps'].append(t.isoformat(sep=' '))
            for key,source in [('water','T_media_C'),('stream','T_corrego_C'),('air','T_ar_C')]:
                x=float(r[source].replace(',','.'))
                if not math.isfinite(x):raise ValueError('Temperatura inválida.')
                d[key].append(x)
    if len(d['water'])!=8760:raise ValueError('Esperados 8760 registros horários (365 dias).')
    d['source_sha256']=digest
    template=(HERE/'temperatura_template.html').read_text(encoding='utf-8')
    license_html=''
    if a.plotly_js:
        if not a.license:raise ValueError('Informe os avisos de licença do bundle Plotly.js via --license.')
        js=a.plotly_js.read_text(encoding='utf-8')
        if not re.search(r'plotly\.js v'+re.escape(VERSION),js[:1000],re.I):raise ValueError('Versão inesperada do Plotly.js.')
        js=re.sub(r'</script',r'<\\/script',js,flags=re.I)
        plotly='<script>'+js+'</script>'
        notices=re.sub(r'</script',r'<\\/script',a.license.read_text(encoding='utf-8'),flags=re.I)
        license_html='<script type="text/plain" id="plotly-license-notices">'+notices+'</script>'
    else:
        plotly='<script src="https://cdn.plot.ly/plotly-'+VERSION+'.min.js" charset="utf-8"></script>'
    payload=json.dumps(d,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</','<\\/')
    html=template.replace('@@DATA@@',payload).replace('@@PLOTLY@@',plotly).replace('@@LICENSE@@',license_html)
    a.output.parent.mkdir(exist_ok=True,parents=True)
    a.output.write_text(html,encoding='utf-8')
    print(f'{a.output}: {len(d["water"])} registros horários; CSV SHA256 {digest}')

if __name__=='__main__':main()
