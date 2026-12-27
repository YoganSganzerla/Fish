"""Referência + sensibilidades isoladas (sem alterar a temperatura/OD)."""
from dataclasses import replace
from pathlib import Path
import numpy as np
import pandas as pd
from dissolved_oxygen_model import Config, ROOT, load_thermal, simulate
from nitrogen_balance import NitrogenBalance, NitrogenConfig
from nitrogen_model import daily_nitrogen, nitrogen_summary, run, save_data, export_plots

def replay_isolated(df,daily,cfg,ncfg):
    """Compartilha a trajetória do OD de referência para todos os testes.
    FCR bruto efetivo: ganho diário conhecido / ração realmente fornecida.
    Distribui o N retido por evento; mesma soma do crescimento original.
    """
    balance=NitrogenBalance(ncfg,cfg.volume_m3)
    balance.check_oxygen_config(cfg,False)
    gains=((daily.biomassa_fim_kg-daily.biomassa_inicio_kg)/
           daily.racao_fornecida_kg.replace(0,np.nan)).fillna(0)
    by_day=dict(zip(daily.dia_cultivo,gains))
    rows=[]
    for r in df.itertuples(index=False):
        demand=balance.prepare(r.racao_kg,r.racao_kg*by_day[r.dia_cultivo],
                r.peso_g,r.temperatura_C,r.od_inicio_mg_L,r.radiacao_W_m2,cfg.step_minutes/60)
        rows.append(balance.finish(demand,False))
    series=pd.concat([df.reset_index(drop=True),pd.DataFrame(rows)],axis=1)
    summary=daily_nitrogen(series,daily,cfg)
    return series,summary,nitrogen_summary(series,summary,cfg,ncfg,"isolado",balance)


def export_scenarios(results,out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.style.use("seaborn-v0_8-whitegrid")
    ref=results["isolado_ph7_5"]
    colors=["#1864ab","#2d8a53","#db7c21","#c9343f"]
    def plot(title,cols,keys,labels,filename):
        fig,ax=plt.subplots(len(cols)+1,1,figsize=(11,3.0*(len(cols)+1)),sharex=True,layout="constrained")
        ax[0].plot(ref.dia_cultivo,ref.temperatura_media_C,color="#8549a6",label="Temperatura média diária da água")
        ax[0].legend(loc="upper center",framealpha=1);ax[0].set_ylabel("Água (°C)")
        for i,(col,unit) in enumerate(cols,1):
            for j,(key,label) in enumerate(zip(keys,labels)):
                d=results[key];ax[i].plot(d.dia_cultivo,d[col],color=colors[j],label=label)
            ax[i].set_ylabel(unit);ax[i].legend(ncol=2)
        ax[-1].set_xlabel("Dia de cultivo")
        fig.suptitle(title+" — NÃO VALIDADO",fontweight="bold")
        fig.savefig(out/filename,dpi=145);plt.close(fig)
    plot("Sensibilidade ao pH fixo | OD de referência",[("tan_N_media","TAN (mg N/L)"),("nh3_mg_L_max","NH₃ máx. (mg/L)")],
         ["isolado_ph7","isolado_ph7_5","isolado_ph8","isolado_ph8_5"],["pH 7,0","pH 7,5","pH 8,0","pH 8,5"],"06_cenarios_ph.png")
    plot("Sensibilidade à renovação somente no balanço N | térmico/OD fixos",[("tan_N_media","TAN (mg N/L)"),("no2_N_media","NO₂-N (mg N/L)"),("no3_N_media","NO₃-N (mg N/L)")],
         ["isolado_renovacao5","isolado_ph7_5","isolado_renovacao20"],["5%/dia (hipótese)","10%/dia (projeto)","20%/dia (hipótese)"],"07_cenarios_renovacao.png")
    plot("Sensibilidade a processos naturais | OD de referência",[("tan_N_media","TAN (mg N/L)"),("no2_N_media","NO₂-N (mg N/L)"),("no3_N_media","NO₃-N (mg N/L)")],
         ["isolado_ph7_5","isolado_nitrificacao_3x","isolado_assimilacao","isolado_desnitrificacao"],
         ["Referência conservadora","Nitrificação 3×","Assimilação natural","Desnitrificação natural"],"08_cenarios_biologicos.png")


def main():
    cfg=Config()
    p=replace(NitrogenConfig(),uneaten_fraction=.02)  # reproduzir referência histórica V1
    thermal=load_thermal(ROOT/"resultados_digital_twin.csv")
    out=ROOT/"outputs/nitrogenio"
    reference=out/"referencia"
    sc=out/"cenarios";sc.mkdir(parents=True,exist_ok=True)
    base,base_daily=simulate(thermal,cfg)
    df,d,stats=run(thermal,cfg,p,"acoplado")
    save_data(df,d,stats,cfg,p,reference)
    export_plots(df,d,cfg,p,reference,base_daily)
    print("Acoplado:",stats["od_min_mg_L"],stats["aeradores_max"],stats["nh3_mg_L_max"],flush=True)
    scenarios=[
        ("isolado_ph7_5",p),("isolado_ph7",replace(p,ph=7.)),
        ("isolado_ph8",replace(p,ph=8.)),("isolado_ph8_5",replace(p,ph=8.5)),
        ("isolado_renovacao5",replace(p,exchange_fraction_day=.05)),
        ("isolado_renovacao20",replace(p,exchange_fraction_day=.20)),
        ("isolado_nitrificacao_3x",replace(p,aob_k_day_25=p.aob_k_day_25*3,nob_k_day_25=p.nob_k_day_25*3)),
        ("isolado_assimilacao",replace(p,algae_uptake_day_25=.15)),
        ("isolado_desnitrificacao",replace(p,denitrification_day_25=.05)),
        ("isolado_nitrificacao_lenta",replace(p,aob_k_day_25=p.aob_k_day_25/3,nob_k_day_25=p.nob_k_day_25/3)),
    ]
    rows=[dict(cenario="acoplado_referencia",**stats)]
    results={}
    for name,nc in scenarios:
        _,dd,ss=replay_isolated(base,base_daily,cfg,nc)
        rows.append(dict(cenario=name,**ss))
        results[name]=dd
        print(name,round(ss["tan_mg_N_L_max"],4),round(ss["nh3_mg_L_max"],4),flush=True)
    # CSV compacto: valores e hipóteses para reproduzir cada referência.
    from dataclasses import asdict
    import json
    params={name:asdict(nc) for name,nc in scenarios}
    params["acoplado_referencia"]=asdict(p)
    (sc/"config_cenarios.json").write_text(json.dumps(params,indent=2,ensure_ascii=False),encoding="utf-8")
    keys=["cenario","status","modo","ph_cenario","renovacao_N_frac_dia","renovacao_OD_frac_dia",
          "dias","biomassa_final_kg","racao_total_kg","od_min_mg_L","aeradores_max","energia_estimada_kWh",
          "horas_od_alerta","horas_capacidade_insuficiente","tan_mg_N_L_max","nh3_mg_L_max",
          "no2_mg_N_L_max","no2_mg_L_max","no3_mg_N_L_max","no3_mg_L_max",
          "horas_alerta_nh3","horas_alerta_no2","horas_alerta_no3","nitrificacao_o2_kg_total",
          "n_racao_kg_total","n_retido_peixes_kg_total","n_efluente_kg_total",
          "n_desnitrificado_kg_total","n_volatilizado_kg_total","n_final_kg","residuo_balanco_n_max_kg",
          "residuo_balanco_n_acumulado_kg"]
    pd.DataFrame(rows)[keys].to_csv(sc/"comparacao_cenarios.csv",index=False,sep=";",decimal=",",float_format="%.8g")
    export_scenarios(results,sc)
    print("Cenários concluídos.",flush=True)

if __name__=="__main__":
    main()
