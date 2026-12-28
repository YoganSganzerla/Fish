"""Compara observações reais com a série sintética por instante no ciclo.
Nunca inventa observações, ajusta parâmetros, interpola ou mistura calibração e validação.
"""
import argparse
from pathlib import Path
import pandas as pd
import numpy as np
import json

FIELDS={'clorofila_a_ug_L':'clorofila_a_ug_L','fitoplancton_mg_C_L':'fitoplancton_mg_C_L',
        'fitoplancton_seco_estimado_mg_L':'fitoplancton_seco_estimado_mg_L','od_mg_L':'od_mg_L',
        'ph':'ph_fim','nh3_mg_L':'nh3_mg_L'}

def compare(measurements,series):
    for c in ('data_real','dia_cultivo','hora_local','periodo'):
        if c not in measurements:raise ValueError(f'Coluna ausente: {c}')
    m=measurements.copy()
    if m.empty:raise ValueError('Template vazio; inserir medições reais antes de comparar.')
    m['data_real']=pd.to_datetime(m.data_real,errors='raise')
    if m.data_real.duplicated().any() or not set(m.periodo)<= {'calibracao','validacao'}:
        raise ValueError('Datas duplicadas ou períodos inválidos.')
    if {'calibracao','validacao'}<=set(m.periodo) and m.loc[m.periodo=='calibracao','data_real'].max()>=m.loc[m.periodo=='validacao','data_real'].min():
        raise ValueError('Validação deve ser posterior à calibração.')
    if not m.hora_local.astype(str).str.fullmatch(r'(?:[01]\d|2[0-3]):(?:00|15|30|45)').all():
        raise ValueError('Hora local deve ser HH:MM, alinhada a 15 min.')
    day=pd.to_numeric(m.dia_cultivo,errors='raise')
    if (day<1).any() or (day%1!=0).any():raise ValueError('Dia de cultivo inteiro >=1.')
    hours=m.hora_local.str.split(':',expand=True).astype(int)
    m['minuto_ciclo']=(day-1)*1440+hours[0]*60+hours[1]
    if m.minuto_ciclo.duplicated().any():raise ValueError('Instantes do ciclo duplicados.')
    s=series.copy()
    end=pd.to_datetime(s.data_fim,errors='raise')
    begin=pd.to_datetime(s.data_inicio,errors='raise').iloc[0]
    s['minuto_ciclo']=(end-begin).dt.total_seconds()/60
    cols=[k for k in FIELDS if k in m and m[k].notna().any()]
    if not cols:raise ValueError('Nenhuma observação numérica disponível.')
    lookup=s[['minuto_ciclo',*[FIELDS[k] for k in cols]]].rename(columns={FIELDS[k]:k+'_simulado' for k in cols})
    pairs=m.merge(lookup,on='minuto_ciclo',how='left',validate='one_to_one')
    metrics={}
    for k in cols:
        pairs[k]=pd.to_numeric(pairs[k],errors='raise')
        metrics[k]={}
        for period,z in pairs.groupby('periodo'):
            observed=z[k].notna();matched=observed&z[k+'_simulado'].notna()
            residual=z.loc[matched,k+'_simulado']-z.loc[matched,k]
            metrics[k][period]=dict(n_medicoes=int(observed.sum()),n_pares=int(matched.sum()),
               RMSE=float(np.sqrt((residual**2).mean())) if len(residual) else None,
               MAE=float(residual.abs().mean()) if len(residual) else None,
               vies_simulado_menos_real=float(residual.mean()) if len(residual) else None)
    return pairs,metrics

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--medicoes',type=Path,required=True);p.add_argument('--serie',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path('comparacao_campo_fitoplancton'))
    a=p.parse_args()
    pairs,metrics=compare(pd.read_csv(a.medicoes,sep=';',decimal=','),pd.read_csv(a.serie,sep=';',decimal=','))
    a.output.mkdir(exist_ok=True,parents=True)
    pairs.to_csv(a.output/'pares.csv',sep=';',decimal=',',index=False)
    (a.output/'metricas.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=='__main__':main()
