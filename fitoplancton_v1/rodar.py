"""Executa o ciclo Fish de fitoplâncton. Sem alterar OD, crescimento ou térmico raiz."""
import argparse, hashlib, json
from pathlib import Path
from dataclasses import asdict,replace
import pandas as pd
from modelo_fitoplancton import PhytoConfig,PhytoBalance,observations
from dissolved_oxygen_model import Config,load_thermal,simulate,summarize

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUT=ROOT/'outputs/fitoplancton/v1'

STATES=['clorofila_a_ug_L','fitoplancton_mg_N_L','fitoplancton_mg_C_L','fitoplancton_seco_estimado_mg_L',
        'estoque_algas_kg_N','k_luz_m_inv','fator_luz_medio','fator_P_prescrito','radiacao_fundo_proxy_W_m2',
        'temperatura_C','radiacao_W_m2','od_mg_L','ph_fim','co2_livre_mg_L','tan_mg_N_L','nh3_mg_L',
        'no2_mg_L','no3_mg_N_L','aeradores_ligados','atividade_aob_fim','atividade_nob_fim']
FLUXES=['n_crescimento_algas_kg','n_retorno_algas_kg','n_deposicao_algas_kg','n_entrada_algas_kg','n_efluente_algas_kg',
        'fotossintese_kg','respiracao_algas_kg','nitrificacao_o2_kg','respiracao_peixes_kg','respiracao_agua_kg',
        'energia_estimada_kWh','aerador_horas','racao_kg']
RESIDS=['residuo_fitoplancton_kg_N','residuo_balanco_n_kg','residuo_balanco_kg','residuo_dic_kg','residuo_alcalinidade_kg']
def make_scenarios(src,cfg):
    # Comparador conserva exatamente a cinética PH V1 eco_tampao.
    p=PhytoConfig(**src['ph'],water_extinction_m_inv=0.,chl_extinction_m2_mg=0.)
    main=replace(p,water_extinction_m_inv=.5,chl_extinction_m2_mg=.01)
    return {
        'referencia_ph':('pH V1 · luz superficial',p),
        'luz_media':('V1 · atenuação na coluna',main),
        'entrada_algas':('V1 · atenuação + entrada 20 µg/L',replace(main,inlet_algas_mg_N_L=20*p.algae_n_to_chla/1000)),
        'luz_reduzida':('V1 · maior atenuação',replace(main,water_extinction_m_inv=1.5,chl_extinction_m2_mg=.02)),
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--termico',type=Path,default=ROOT/'resultados_digital_twin.csv')
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--dias',type=int)
    parser.add_argument('--cenario',choices=['referencia_ph','luz_media','entrada_algas','luz_reduzida'])
    a=parser.parse_args();a.output.mkdir(exist_ok=True,parents=True)
    src=json.loads((HERE/'config/ph_v1_eco_tampao_origem.json').read_text())
    sha=hashlib.sha256(a.termico.read_bytes()).hexdigest()
    if sha!=src['sha256_termico']:
        raise ValueError('CSV térmico diferente da referência; registrar nova configuração primeiro.')
    cfg=Config(**{**src['oxigenio'],'feeding_hours':tuple(src['oxigenio']['feeding_hours'])})
    if a.dias is not None:cfg=replace(cfg,max_days=a.dias)
    thermal=load_thermal(a.termico)
    sc=make_scenarios(src,cfg)
    if a.cenario:sc={a.cenario:sc[a.cenario]}
    summary=[];daily_frames=[];plots={}
    params=dict(status='SIMULAÇÃO NÃO VALIDADA',sha256_termico=sha,oxigenio=asdict(cfg),cenarios={})
    for key,(label,p) in sc.items():
        balance=PhytoBalance(p,cfg.volume_m3)
        df,d=simulate(thermal,cfg,nitrogen=balance,coupled=True)
        g=df.groupby('dia_cultivo')
        ag={}
        for c in STATES:
            for op in ('min','mean','max','last'):ag[c+'_'+op]=getattr(g[c],op)()
        for c in FLUXES:ag[c+'_dia']=g[c].sum()
        # Extremos incluem início do primeiro intervalo.
        ag['clorofila_a_ug_L_min']=pd.concat([g.clorofila_inicio_ug_L.first(),g.clorofila_a_ug_L.min()],axis=1).min(axis=1)
        ag['clorofila_a_ug_L_max']=pd.concat([g.clorofila_inicio_ug_L.first(),g.clorofila_a_ug_L.max()],axis=1).max(axis=1)
        daily=d[['dia_cultivo','data','peso_fim_g','biomassa_fim_kg','temperatura_media_C','od_min_mg_L','od_max_mg_L','aeradores_max']].merge(pd.DataFrame(ag),left_on='dia_cultivo',right_index=True,validate='one_to_one')
        daily.insert(0,'cenario',key);daily_frames.append(daily)
        s=summarize(df,d,cfg);s.update(cenario=key,descricao=label,clorofila_inicial=observations(p.initial_algae_kg_N,balance.scale,p)['clorofila_a_ug_L'],
          clorofila_min=float(daily.clorofila_a_ug_L_min.min()),clorofila_max=float(daily.clorofila_a_ug_L_max.max()),
          clorofila_media=float(df.clorofila_a_ug_L.mean()),clorofila_final=float(df.clorofila_a_ug_L.iloc[-1]),
          biomassa_C_media=float(df.fitoplancton_mg_C_L.mean()),biomassa_seca_media=float(df.fitoplancton_seco_estimado_mg_L.mean()),
          ph_min=float(min(df.ph_inicio.min(),df.ph_fim.min())),ph_max=float(max(df.ph_inicio.max(),df.ph_fim.max())),
          nh3_max=float(df.nh3_mg_L.max()),no2_max=float(df.no2_mg_L.max()),no3_N_max=float(df.no3_mg_N_L.max()))
        for c in FLUXES:s[c+'_total']=float(df[c].sum())
        for c in RESIDS:s[c+'_maxabs']=float(df[c].abs().max())
        s['residuo_n_acumulado_maxabs']=float(df.residuo_acumulado_n_kg.abs().max())
        s['n_pontos']=len(df);summary.append(s)
        params['cenarios'][key]={'descricao':label,'biologia':asdict(p)}
        cols=['data_inicio','data_fim','dia_cultivo','clorofila_inicio_ug_L',*STATES,
              'od_inicio_mg_L','od_min_intervalo_mg_L','od_max_intervalo_mg_L','ph_inicio',
              'estoque_algas_inicio_kg_N',*FLUXES,*RESIDS]
        df[cols].to_csv(a.output/f'serie_{key}.csv.gz',sep=';',decimal=',',index=False,float_format='%.10g',compression={'method':'gzip','mtime':0})
        print(key,'dias',len(d),'Cl-a',round(s['clorofila_min'],3),round(s['clorofila_max'],3),'média',round(s['clorofila_media'],3),'OD mín',round(s['od_min_mg_L'],3),'pH',round(s['ph_min'],3),round(s['ph_max'],3),'resíduo',s['residuo_fitoplancton_kg_N_maxabs'],flush=True)
    pd.concat(daily_frames,ignore_index=True).to_csv(a.output/'resumo_diario.csv',sep=';',decimal=',',index=False,float_format='%.10g')
    pd.DataFrame(summary).drop(columns=['media_aeradores_por_periodo']).to_csv(a.output/'comparacao_cenarios.csv',sep=';',decimal=',',index=False,float_format='%.10g')
    (a.output/'resumo.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False))
    (a.output/'config_executada.json').write_text(json.dumps(params,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=='__main__':main()
