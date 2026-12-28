"""Compara 26 e 28 aeradores sem modificar a referência."""
import argparse,base64,gzip,json,re
from pathlib import Path
import numpy as np
import pandas as pd
from executar import ROOT,OUT,METRICS
SCALE={k:1000 for k in METRICS}
SCALE.update(nh3=100000,ph=10000,tan_ref=1000,fraction=10000,aer=1)
HERE=Path(__file__).resolve().parent
def read_json(p):return json.loads(p.read_text())
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,default=OUT)
    p.add_argument('--novo',type=Path,default=OUT/'aeradores_28')
    p.add_argument('--output',type=Path)
    p.add_argument('--plotly-js',type=Path);p.add_argument('--license',type=Path)
    a=p.parse_args();out=a.output or a.novo/'index.html'
    configs={n:read_json(d/'config_executada.json') for n,d in ((26,a.base),(28,a.novo))}
    assert configs[26]['sha256_termico']==configs[28]['sha256_termico']
    c26=configs[26]['oxigenio'];c28=configs[28]['oxigenio']
    assert c26['aerators']==26 and c28['aerators']==28
    assert {k:v for k,v in c26.items() if k!='aerators'}=={k:v for k,v in c28.items() if k!='aerators'}
    assert configs[26]['cenarios']==configs[28]['cenarios']
    bio=configs[28]['cenarios']['luz_media']['biologia']
    data={'start':None,'days':None,'scenarios':{},'scale':SCALE,
          'limits':{'nh3':[bio['alert_nh3_mg_L']],'no2':[bio['alert_no2_mg_L']],'no3':[bio['alert_no3_mg_N_L']],'ph':[bio['ph_screen_low'],bio['ph_screen_high']],'od':[c28['warning_do_mg_L'],c28['critical_do_mg_L']],'temp':[26,32],'aer':[26,28]}}
    summaries={n:{s['cenario']:s for s in read_json(d/'resumo.json')} for n,d in ((26,a.base),(28,a.novo))}
    daily={n:pd.read_csv(d/'resumo_diario.csv',sep=';',decimal=',') for n,d in ((26,a.base),(28,a.novo))}
    rows=[];ops=[];denseblocks=[];densecols={**METRICS,'od_min':'od_min_intervalo_mg_L','od_max':'od_max_intervalo_mg_L','ph_start':'ph_inicio'}
    for key in configs[28]['cenarios']:
        scenario={'label':configs[28]['cenarios'][key]['descricao']}
        dates=None;ref_growth=None
        for n,d in ((26,a.base),(28,a.novo)):
            g=daily[n].loc[daily[n].cenario==key].reset_index(drop=True)
            if dates is None:dates=g.data.tolist()
            assert g.data.tolist()==dates
            if data['start'] is None:data['start']=dates[0];data['days']=len(dates)
            assert len(dates)==data['days']
            scenario[str(n)]={}
            summary=summaries[n][key]
            for m in METRICS:
                md={op:[float(f'{x:.7g}') for x in g[m+'_'+op]] for op in ('min','mean','max')}
                if m+'_alert_h' in g:md['alert']=g[m+'_alert_h'].tolist()
                scenario[str(n)][m]=md
                rows.append(dict(cenario=key,aeradores=n,variavel=m,**summary['metricas'][m]))
            cols=list(dict.fromkeys([*densecols.values(),'data_inicio','data_fim','dia_cultivo','peso_g','racao_kg','energia_estimada_kWh','aerador_horas','capacidade_insuficiente','critico_od','n_desnitrificado_kg','n_nitrificado_etapa1_kg','n_nitrificado_etapa2_kg','n_efluente_kg','n_assimilado_tan_kg','n_assimilado_no3_kg','nitrificacao_o2_kg','carbono_troca_gas_kg','deficit_oxigenio_kg']))
            series=pd.read_csv(d/f'serie_{key}.csv.gz',sep=';',decimal=',',usecols=cols)
            assert len(series)==data['days']*96
            control=series[['data_inicio','data_fim','peso_g','racao_kg','temperatura_fim_C']]
            if ref_growth is None:ref_growth=control
            else:pd.testing.assert_frame_equal(ref_growth,control,check_exact=True)
            h=c28['step_minutes']/60
            unit_kw=c28['aerator_cv']*.73549875/c28['motor_efficiency']
            ops.append(dict(cenario=key,aeradores=n,dias=summary['dias'],peso_final_g=summary['peso_final_g'],racao_kg=float(series.racao_kg.sum()),
                       potencia_eixo_kW=n*c28['aerator_cv']*.73549875,potencia_eletrica_estimada_kW=n*unit_kw,energia_estimada_kWh=float(series.energia_estimada_kWh.sum()),
                       aerador_horas=float(series.aerador_horas.sum()),horas_todos_ligados=float((series.aeradores_ligados==n).sum()*h),
                       horas_acima_26=float((series.aeradores_ligados>26).sum()*h),
                       horas_capacidade_insuficiente=float(series.capacidade_insuficiente.sum()*h),horas_od_critico=float(series.critico_od.sum()*h),
                       n_desnitrificado_kg=float(series.n_desnitrificado_kg.sum()),n_nitrificado_etapa1_kg=float(series.n_nitrificado_etapa1_kg.sum()),n_nitrificado_etapa2_kg=float(series.n_nitrificado_etapa2_kg.sum()),
                       n_efluente_kg=float(series.n_efluente_kg.sum()),n_assimilado_algas_kg=float((series.n_assimilado_tan_kg+series.n_assimilado_no3_kg).sum()),
                       nitrificacao_o2_kg=float(series.nitrificacao_o2_kg.sum()),carbono_troca_gas_kg=float(series.carbono_troca_gas_kg.sum()),deficit_oxigenio_kg=float(series.deficit_oxigenio_kg.sum())))
            if key=='luz_media':
                for m,c in densecols.items():
                    scale=SCALE.get(m,SCALE['ph'] if m=='ph_start' else SCALE['od'])
                    arr=np.rint(series[c].to_numpy()*scale).astype(np.int64)
                    delta=np.diff(arr,prepend=0)
                    if np.max(np.abs(delta))>2**31-1:raise ValueError('Overflow')
                    denseblocks.append(delta.astype('<i4').tobytes())
        data['scenarios'][key]=scenario
    data['dense_keys']=list(densecols);data['n']=data['days']*96
    results=pd.DataFrame(rows);oper=pd.DataFrame(ops)
    a.novo.mkdir(parents=True,exist_ok=True)
    results.to_csv(a.novo/'comparacao_26_28.csv',sep=';',decimal=',',index=False,float_format='%.10g')
    oper.to_csv(a.novo/'operacao_26_28.csv',sep=';',decimal=',',index=False,float_format='%.10g')
    data['operacao']={k:{str(int(r['aeradores'])):dict(energia_estimada_kWh=r['energia_estimada_kWh'],horas_acima_26=r['horas_acima_26'],horas_capacidade_insuficiente=r['horas_capacidade_insuficiente']) for r in g.to_dict('records')} for k,g in oper.groupby('cenario')}
    blob=lambda b:base64.b64encode(gzip.compress(b,mtime=0)).decode()
    packed=blob(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())
    dense=blob(b''.join(denseblocks))
    notices=''
    if a.plotly_js:
        if not a.license:raise ValueError('Informe licença.')
        js=a.plotly_js.read_text()
        if 'plotly.js v2.30.0' not in js[:1000]:raise ValueError('Versão inesperada.')
        plotly='<script>'+re.sub(r'</script',r'<\\/script',js,flags=re.I)+'</script>'
        notices='<script type="text/plain">'+re.sub(r'</script',r'<\\/script',a.license.read_text(),flags=re.I)+'</script>'
    else:plotly='<script src="https://cdn.plot.ly/plotly-2.30.0.min.js"></script>'
    html=(HERE/'template_aeradores.html').read_text().replace('@@DATA@@',packed).replace('@@DENSE@@',dense).replace('@@PLOTLY@@',plotly).replace('@@LICENSE@@',notices)
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(html)
    print(out,out.stat().st_size)
if __name__=='__main__':main()
