"""Executa comparação reprodutível de cenários do módulo OD (não validado)."""
from dataclasses import replace
from pathlib import Path
import argparse
import pandas as pd
from dissolved_oxygen_model import Config, ROOT, load_thermal, simulate, summarize

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--termico",type=Path,default=ROOT/"resultados_digital_twin.csv")
    parser.add_argument("--output",type=Path,default=ROOT/"outputs/oxigenio/cenarios")
    args=parser.parse_args()
    thermal=load_thermal(args.termico)
    base=Config()
    df,daily=simulate(thermal,base)
    base_stats=summarize(df,daily,base)
    # Falha na noite do primeiro dia de pico do cenário de referência.
    peak_day=int(daily.loc[daily.aeradores_max.idxmax(),"dia_cultivo"])
    hot_day=int(thermal.T_media_C.to_numpy().reshape(365,24).mean(axis=1).argmax())
    hot_start=(hot_day-7)%365
    cases={
        "referencia":(base,base_stats),
        "insolacao_25pct":(replace(base,solar_multiplier=.25),None),
        "sae_1_1":(replace(base,sae_kg_o2_kwh=1.1),None),
        "sae_1_1_luz_25pct":(replace(base,sae_kg_o2_kwh=1.1,solar_multiplier=.25),None),
        "72t_periodo_quente":(replace(base,initial_weight_g=1000,fixed_biomass=True,
                                     start_day=hot_start,max_days=21),None),
        "falha_6_aeradores_12h":(replace(base,outage_start_day=peak_day-1+18/24,
                                          outage_duration_hours=12,outage_units=6),None),
    }
    output=[]
    for name,(cfg,stats) in cases.items():
        if stats is None:
            series,days=simulate(thermal,cfg)
            stats=summarize(series,days,cfg)
        output.append(dict(cenario=name,sae_proxy_kg_o2_kWh=cfg.sae_kg_o2_kwh,
                           multiplicador_radiacao=cfg.solar_multiplier, inicio_dia_termico=cfg.start_day,
                           biomassa_fixa=cfg.fixed_biomass,
                           inicio_falha_dia_base_zero=cfg.outage_start_day,
                           horas_falha=cfg.outage_duration_hours,unidades_indisponiveis=cfg.outage_units,
                           **{k:v for k,v in stats.items() if not isinstance(v,dict)}))
    table=pd.DataFrame(output)
    args.output.mkdir(parents=True,exist_ok=True)
    table.to_csv(args.output/"comparacao_cenarios.csv",sep=";",decimal=",",index=False,float_format="%.8g")
    print(table[["cenario","od_min_mg_L","aeradores_max","horas_od_alerta","horas_od_critico",
                 "energia_estimada_kWh","horas_capacidade_insuficiente"]].to_string(index=False))

if __name__=="__main__":
    main()
