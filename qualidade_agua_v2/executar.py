"""Reexecuta qualidade da água (15 min); não recalibra o modelo V1."""
import argparse,hashlib,json
from dataclasses import replace,asdict
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from modelo_qualidade import QualityBalance
from rodar import make_scenarios
from dissolved_oxygen_model import Config,load_thermal,simulate
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/qualidade_agua/v2'
METRICS={'nh3':'nh3_mg_L','tan':'tan_mg_N_L','tan_ref':'tan_ref_nh3_mg_N_L','nh4':'nh4_mg_L','no2':'no2_mg_L','no3':'no3_mg_N_L',
         'ph':'ph_fim','od':'od_mg_L','co2':'co2_livre_mg_L','alk':'alcalinidade_mg_CaCO3_L','dic':'dic_mg_C_L',
         'chl':'clorofila_a_ug_L','biomass':'fitoplancton_mg_C_L','temp':'temperatura_fim_C','fraction':'nh3_fracao_pct','aer':'aeradores_ligados'}
END_EXTREMES={'od':('od_min_intervalo_mg_L','od_max_intervalo_mg_L'),'ph':('ph_inicio','ph_inicio')}
def run(args):
    key,label,p,cfg,thermal_path,out,check=args
    thermal=load_thermal(thermal_path)
    df,d=simulate(thermal,cfg,nitrogen=QualityBalance(p,cfg.volume_m3),coupled=True)
    # Export all finite model diagnostics, including mass fluxes and residuals.
    flags={'nh3':df.nh3_mg_L>p.alert_nh3_mg_L,'tan':df.tan_mg_N_L>df.tan_ref_nh3_mg_N_L,
           'no2':df.no2_mg_L>p.alert_no2_mg_L,'no3':df.no3_mg_N_L>p.alert_no3_mg_N_L,
           'ph':(df.ph_fim<p.ph_screen_low)|(df.ph_fim>p.ph_screen_high),
           'od':df.od_min_intervalo_mg_L<cfg.warning_do_mg_L}
    assert (flags['nh3']==flags['tan']).all()
    np.testing.assert_allclose(df.nh3_mg_N_L+df.nh4_mg_N_L,df.tan_mg_N_L,atol=1e-10,rtol=1e-10)
    np.testing.assert_allclose(df.no2_mg_L,df.no2_mg_N_L*46/14,atol=1e-10)
    np.testing.assert_allclose(df.no3_mg_L,df.no3_mg_N_L*62/14,atol=1e-10)
    for k,v in flags.items():df['triagem_'+k]=v
    regression=None
    if check:
        old=pd.read_csv(check/f'serie_{key}.csv.gz',sep=';',decimal=',')
        assert len(old)==len(df)
        for c in old:
            if c in df and pd.api.types.is_numeric_dtype(old[c]):
                np.testing.assert_allclose(old[c],df[c],rtol=2e-8,atol=2e-8,err_msg=key+'/'+c)
            elif c in ['data_inicio','data_fim']:
                assert (pd.to_datetime(old[c]).to_numpy()==pd.to_datetime(df[c]).to_numpy()).all()
        regression=len(old.columns)
    g=df.groupby('dia_cultivo')
    daily=pd.DataFrame({'dia_cultivo':g.size().index,'data':g.data_inicio.first().dt.strftime('%Y-%m-%d').values})
    summary={'cenario':key,'descricao':label,'dias':len(d),'pontos':len(df),'colunas_regressao':regression,
             'peso_final_g':float(d.peso_fim_g.iloc[-1]),'metricas':{},'residuos_maxabs':{}}
    for k,c in METRICS.items():
        low=g[c].min();high=g[c].max()
        if k in END_EXTREMES:
            lo,hi=END_EXTREMES[k]
            low=pd.concat([low,g[lo].min()],axis=1).min(axis=1)
            high=pd.concat([high,g[hi].max()],axis=1).max(axis=1)
        for a,s in [('min',low),('mean',g[c].mean()),('max',high)]:
            daily[k+'_'+a]=s.values
        item=dict(min=float(low.min()),mean=float(df[c].mean()),max=float(high.max()))
        if k in flags:
            daily[k+'_alert_h']=g['triagem_'+k].sum().values*cfg.step_minutes/60
            item['horas_alerta']=float(flags[k].sum()*cfg.step_minutes/60)
        summary['metricas'][k]=item
    for c in df:
        if c.startswith('residuo_'):summary['residuos_maxabs'][c]=float(df[c].abs().max())
    daily.insert(0,'cenario',key)
    df.to_csv(out/f'serie_{key}.csv.gz',sep=';',decimal=',',index=False,float_format='%.10g',compression={'method':'gzip','mtime':0})
    daily.to_csv(out/f'diario_{key}.csv',sep=';',decimal=',',index=False,float_format='%.10g')
    print(key,len(d),summary['metricas']['nh3'],flush=True)
    return summary,asdict(p)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--termico',type=Path,default=ROOT/'resultados_digital_twin.csv')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--aeradores',type=int,choices=(26,28),default=26)
    parser.add_argument('--regressao',type=Path)
    parser.add_argument('--dias',type=int)
    parser.add_argument('--workers',type=int,default=1)
    a=parser.parse_args()
    a.output=a.output or (OUT if a.aeradores==26 else OUT/'aeradores_28')
    if a.aeradores==28 and a.output.resolve()==OUT.resolve():raise ValueError('Preserve a pasta original de 26 aeradores.')
    a.output.mkdir(exist_ok=True,parents=True)
    src=json.loads((ROOT/'fitoplancton_v1/config/ph_v1_eco_tampao_origem.json').read_text())
    sha=hashlib.sha256(a.termico.read_bytes()).hexdigest()
    if sha!=src['sha256_termico']:raise ValueError('Térmico diferente da referência.')
    cfg=Config(**{**src['oxigenio'],'feeding_hours':tuple(src['oxigenio']['feeding_hours'])})
    cfg=replace(cfg,aerators=a.aeradores)
    if a.dias is not None:cfg=replace(cfg,max_days=a.dias)
    scenarios=make_scenarios(src,cfg)
    inputs=[(k,label,p,cfg,a.termico,a.output,a.regressao) for k,(label,p) in scenarios.items()]
    if a.workers>1:
        with ProcessPoolExecutor(max_workers=a.workers) as pool: results=list(pool.map(run,inputs))
    else:results=list(map(run,inputs))
    summaries=[x[0] for x in results]
    (a.output/'resumo.json').write_text(json.dumps(summaries,ensure_ascii=False,indent=2,allow_nan=False))
    (a.output/'config_executada.json').write_text(json.dumps(dict(status='SIMULAÇÃO NÃO VALIDADA',sha256_termico=sha,oxigenio=asdict(cfg),cenarios={s['cenario']:{'descricao':s['descricao'],'biologia':p} for s,p in results}),ensure_ascii=False,indent=2,allow_nan=False))
    pd.concat([pd.read_csv(a.output/f'diario_{k}.csv',sep=';',decimal=',') for k in scenarios],ignore_index=True).to_csv(a.output/'resumo_diario.csv',sep=';',decimal=',',index=False,float_format='%.10g')
if __name__=='__main__':main()
