"""Gráfico interativo Plotly. Todos os cenários diários; detalhe de 15 min no cenário principal."""
import argparse,base64,gzip,json,re
from pathlib import Path
import numpy as np
import pandas as pd
from executar import METRICS,OUT
HERE=Path(__file__).resolve().parent
SCALE={k:1000 for k in METRICS}
SCALE.update(nh3=100000,ph=10000,tan_ref=1000,fraction=10000,aer=1)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dados',type=Path,default=OUT)
    p.add_argument('--output',type=Path)
    p.add_argument('--plotly-js',type=Path);p.add_argument('--license',type=Path)
    a=p.parse_args();out=a.output or a.dados/'index.html'
    df=pd.read_csv(a.dados/'resumo_diario.csv',sep=';',decimal=',')
    config=json.loads((a.dados/'config_executada.json').read_text())
    summaries=json.loads((a.dados/'resumo.json').read_text())
    bio=config['cenarios']['luz_media']['biologia'];od=config['oxigenio']
    d=dict(start=str(df.data.iloc[0])[:10],days=int(df.dia_cultivo.max()),scenarios={},scale=SCALE,metrics=list(METRICS),
           limits=dict(nh3=[bio['alert_nh3_mg_L']],no2=[bio['alert_no2_mg_L']],no3=[bio['alert_no3_mg_N_L']],ph=[bio['ph_screen_low'],bio['ph_screen_high']],od=[od['warning_do_mg_L'],od['critical_do_mg_L']],temp=[26,32]))
    for key,g in df.groupby('cenario',sort=False):
        daily={}
        for m in METRICS:
            daily[m]={op:[float(f'{x:.7g}') for x in g[m+'_'+op]] for op in ('min','mean','max')}
            if m+'_alert_h' in g:daily[m]['alert']=g[m+'_alert_h'].tolist()
        s=next(x for x in summaries if x['cenario']==key)
        d['scenarios'][key]=dict(label=config['cenarios'][key]['descricao'],daily=daily,summary=s['metricas'])
    # Gzip de deltas int32 little-endian; precisão de visualização declarada.
    g=pd.read_csv(a.dados/'serie_luz_media.csv.gz',sep=';',decimal=',',usecols=list(METRICS.values())+['od_min_intervalo_mg_L','od_max_intervalo_mg_L','ph_inicio'])
    blocks=[];cols={**METRICS,'od_min':'od_min_intervalo_mg_L','od_max':'od_max_intervalo_mg_L','ph_start':'ph_inicio'}
    for k,c in cols.items():
        scale=SCALE.get(k,SCALE['ph'] if k=='ph_start' else SCALE['od'])
        y=np.rint(g[c].to_numpy()*scale).astype(np.int64)
        delta=np.diff(y,prepend=0)
        if np.max(np.abs(delta))>2**31-1:raise ValueError('Overflow')
        blocks.append(delta.astype('<i4').tobytes())
    d.update(dense_keys=list(cols),n=len(g))
    b64=base64.b64encode(gzip.compress(b''.join(blocks),mtime=0)).decode()
    data=base64.b64encode(gzip.compress(json.dumps(d,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode(),mtime=0)).decode()
    notices=''
    if a.plotly_js:
        if not a.license:raise ValueError('Informe licença.')
        js=a.plotly_js.read_text()
        if 'plotly.js v2.30.0' not in js[:1000]:raise ValueError('Versão inesperada.')
        plotly='<script>'+re.sub(r'</script',r'<\\/script',js,flags=re.I)+'</script>'
        notices='<script type="text/plain">'+re.sub(r'</script',r'<\\/script',a.license.read_text(),flags=re.I)+'</script>'
    else:plotly='<script src="https://cdn.plot.ly/plotly-2.30.0.min.js"></script>'
    html=(HERE/'template.html').read_text().replace('@@DATA@@',data).replace('@@DENSE@@',b64).replace('@@PLOTLY@@',plotly).replace('@@LICENSE@@',notices)
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(html)
    print(out,out.stat().st_size)
if __name__=='__main__':main()
