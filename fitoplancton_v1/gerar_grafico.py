"""Gerador do gráfico enxuto: todos os cenários e variáveis diárias; clorofila em 15 min."""
import argparse,base64,gzip,json,re,math
from pathlib import Path
import pandas as pd
HERE=Path(__file__).resolve().parent
VERSION='2.30.0'
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dados',type=Path,default=HERE.parent/'outputs/fitoplancton/v1')
    p.add_argument('--output',type=Path)
    p.add_argument('--plotly-js',type=Path);p.add_argument('--license',type=Path)
    a=p.parse_args();out=a.output or a.dados/'index.html'
    df=pd.read_csv(a.dados/'resumo_diario.csv',sep=';',decimal=',')
    config=json.loads((a.dados/'config_executada.json').read_text())
    params=config['cenarios'];d={'start':str(df.data.iloc[0])[:10],'days':int(df.dia_cultivo.max()),'scenarios':{}}
    n_chl=next(iter(params.values()))['biologia']['algae_n_to_chla']
    d['carbon_per_chl']=n_chl/1000*106*12/(16*14)
    dense={}
    col={'chl':'clorofila_a_ug_L','biomass':'fitoplancton_mg_C_L','od':'od_mg_L','ph':'ph_fim','nh3':'nh3_mg_L','photo':'fotossintese_kg','resp':'respiracao_algas_kg','aer':'aeradores_ligados'}
    for key,g in df.groupby('cenario',sort=False):
        if len(g)!=d['days']:raise ValueError('Ciclos incompatíveis.')
        daily={}
        for m,c in col.items():
            if m in ('photo','resp','aer'):
                values=g[c+('_dia' if m!='aer' else '_max')].tolist()
                daily[m]={k:values for k in ('mean','min','max')}
            else:
                daily[m]={k:g[('od_min_mg_L' if m=='od' and k=='min' else 'od_max_mg_L' if m=='od' and k=='max' else c+'_'+k)].tolist() for k in ('min','mean','max')}
        d['scenarios'][key]={'label':params[key]['descricao'],'daily':daily}
        c=pd.read_csv(a.dados/f'serie_{key}.csv.gz',sep=';',decimal=',',usecols=['clorofila_inicio_ug_L','clorofila_a_ug_L'])
        if len(c)!=d['days']*96:raise ValueError('Série incompleta.')
        # 6 algarismos significativos apenas no gráfico; CSV de origem com 10.
        dense[key]=[float(f'{x:.6g}') for x in [c.clorofila_inicio_ug_L.iloc[0],*c.clorofila_a_ug_L.tolist()]]
    encoded=base64.b64encode(gzip.compress(json.dumps(dense,separators=(',',':'),allow_nan=False).encode(),mtime=0)).decode()
    data=json.dumps(d,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</','<\\/')
    notices=''
    if a.plotly_js:
        if not a.license:raise ValueError('Informe avisos de licença.')
        js=a.plotly_js.read_text()
        if 'plotly.js v'+VERSION not in js[:1000]:raise ValueError('Versão inesperada.')
        plotly='<script>'+re.sub(r'</script',r'<\\/script',js,flags=re.I)+'</script>'
        notices='<script type="text/plain">'+re.sub(r'</script',r'<\\/script',a.license.read_text(),flags=re.I)+'</script>'
    else:plotly='<script src="https://cdn.plot.ly/plotly-'+VERSION+'.min.js"></script>'
    html=(HERE/'phyto_template.html').read_text().replace('@@DAILY@@',data).replace('@@DENSE@@',encoded).replace('@@PLOTLY@@',plotly).replace('@@LICENSE@@',notices)
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(html)
    print(out,out.stat().st_size)
if __name__=='__main__':main()
