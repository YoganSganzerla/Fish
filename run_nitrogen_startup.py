"""Executa comparação dos primeiros 30 dias, exclusivamente cenários não validados."""
from __future__ import annotations
import argparse
from dataclasses import asdict,replace
import json
from pathlib import Path
import numpy as np
import pandas as pd
from dissolved_oxygen_model import Config, ROOT, load_thermal, schedule
from nitrogen_balance import NitrogenConfig, NitrogenBalance
from nitrogen_startup import StartupConfig, StartupBalance
from nitrogen_model import run

# Todas as concentrações de N dissolvido são zero no povoamento e na entrada.
# Conversão de clorofila inicial hipotética para N algal: 4,8 kg/(mg/L) × 13.
def algal_seed(chla_ug_L):
    return chla_ug_L/1000*13*4.8


def make_scenarios():
    p=StartupConfig()
    # Condição de água limpa não equivale a esterilidade.
    alg=replace(p,algae_growth_day_25=1.45,initial_algae_kg_N=algal_seed(5),
                algae_settling_day=.15)
    sed=replace(alg,denitrification_day_25=.05)
    return [
        ("v1_historico","V1 histórico, 2% sobras",replace(NitrogenConfig(),uneaten_fraction=.02),NitrogenBalance),
        ("consumo_integral","Consumo integral, capacidade madura",NitrogenConfig(),NitrogenBalance),
        ("maturacao","Maturação bacteriana",p,StartupBalance),
        ("maturacao_algas","Maturação + algas",alg,StartupBalance),
        ("maturacao_algas_sedimento","Maturação + algas + sedimento",sed,StartupBalance),
        ("viveiro_ativo","Viveiro biologicamente ativo",replace(sed,
            aob_initial_activity=.50,nob_initial_activity=.35,
            initial_algae_kg_N=algal_seed(20),initial_sediment_kg_N=2.4),StartupBalance),
        # Sensibilidade superior de assimilação: não é objetivo / adubação.
        ("algas_potencial","Maior potencial algal",replace(sed,algae_other_limitation=1.,
            algae_capacity_kg_N=12.48,initial_algae_kg_N=algal_seed(10),
            algae_settling_day=.10),StartupBalance),
    ]


def diagnostic_columns(df,daily,config):
    d=daily.copy()
    if "atividade_aob_fim" in df:
        g=df.groupby("dia_cultivo")
        for col in ("atividade_aob_fim","atividade_nob_fim","clorofila_proxy_ug_L"):
            d[col]=d.dia_cultivo.map(g[col].last())
        d["fator_sedimento_desnitrificacao"]=d.dia_cultivo.map(g.fator_sedimento_desnitrificacao.mean())
    else:
        d["atividade_aob_fim"]=1.
        d["atividade_nob_fim"]=1.
        d["clorofila_proxy_ug_L"]=0.
        d["fator_sedimento_desnitrificacao"]=0.
    return d


def export_plots(results,params,cfg,out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.style.use("seaborn-v0_8-whitegrid")
    plt.rcParams.update({"font.size":10})
    ref=results["v1_historico"]
    colors=dict(v1_historico="#626b73",consumo_integral="#1864ab",maturacao="#db7c21",
                maturacao_algas="#2d8a53",maturacao_algas_sedimento="#005d62",
                viveiro_ativo="#c9343f",algas_potencial="#85693d")
    labels={k:v["descricao"] for k,v in params.items()}
    select=["v1_historico","consumo_integral","maturacao","maturacao_algas_sedimento","viveiro_ativo"]
    def base(title,n,ratios=None):
        fig,ax=plt.subplots(n,1,figsize=(11,2.7*n),sharex=True,layout="constrained",
                            gridspec_kw={"height_ratios":ratios or [1]*n})
        ax[0].plot(ref.dia_cultivo,ref.temperatura_media_C,color="#8549a6",label="Temperatura média diária da água")
        ax[0].set_ylabel("Água (°C)");ax[0].legend(loc="upper left",framealpha=1,fontsize=9)
        ax[-1].set_xlabel("Dia de cultivo");ax[-1].set_xlim(0,30)
        ax[-1].set_xticks(range(0,31,5))
        fig.suptitle(title+" — NÃO VALIDADO",fontweight="bold")
        return fig,ax
    def plot(a,col,keys,unit,zero=False,threshold=None):
        for k in keys:
            d=results[k];x=d.dia_cultivo.to_numpy(); y=d[col].to_numpy()
            if zero:
                x=np.r_[0,x];y=np.r_[0,y]
            a.plot(x,y,color=colors[k],lw=1.7,ls="--" if k=="v1_historico" else "-",label=labels[k])
        if threshold is not None:
            a.axhline(threshold,color="#c9343f",ls=":",lw=1,label="Triagem")
        a.set_ylabel(unit)
        a.legend(ncol=2,fontsize=8,framealpha=.9)
    def save(fig,name):
        fig.savefig(out/name,dpi=145);plt.close(fig)
    fig,ax=base("Primeiros 30 dias | compostos nitrogenados (picos diários)",5,[.8,1,1,1,1])
    plot(ax[1],"tan_mg_N_L_max",select,"TAN (mg N/L)",True,2.)
    plot(ax[2],"nh3_mg_L_max",select,"NH₃ (mg/L)",True,.05)
    plot(ax[3],"no2_mg_L_max",select,"NO$_2^-$ (mg/L)",True,.5)
    plot(ax[4],"no3_mg_N_L_max",select,"NO₃-N (mg N/L)",True,10.)
    save(fig,"01_primeiros_30_dias.png")
    # Diferenciar atividade relative e clorofila proxy do pH/temperatura real.
    keys=["maturacao","maturacao_algas","maturacao_algas_sedimento","viveiro_ativo","algas_potencial"]
    fig,ax=base("Maturação biológica | fatores de atividade e estoque algal",5,[.8,1,1,1,1])
    for k in keys:
        d=results[k];p=params[k]["nitrogenio"]
        ax[1].plot(np.r_[0,d.dia_cultivo],np.r_[p["aob_initial_activity"],d.atividade_aob_fim]*100,color=colors[k],label=labels[k])
        ax[2].plot(np.r_[0,d.dia_cultivo],np.r_[p["nob_initial_activity"],d.atividade_nob_fim]*100,color=colors[k],label=labels[k])
        chla=p["initial_algae_kg_N"]/4.8/p["algae_n_to_chla"]*1000
        ax[3].plot(np.r_[0,d.dia_cultivo],np.r_[chla,d.clorofila_proxy_ug_L],color=colors[k],label=labels[k])
        ax[4].plot(np.r_[0,d.dia_cultivo],np.r_[p["initial_sediment_kg_N"],d.estoque_sedimento_kg_N],color=colors[k],label=labels[k])
    for a,l in zip(ax[1:],["AOB (% capacidade)","NOB (% capacidade)","Clorofila proxy (µg/L)","Sedimento (kg N)"]):
        a.set_ylabel(l);a.legend(ncol=2,fontsize=8,framealpha=.9)
    ax[1].set_ylim(0,103);ax[2].set_ylim(0,103)
    save(fig,"02_maturacao_fitoplancton_sedimento.png")
    # Isolar as contribuições de processos naturais: fluxos, não apenas concentrações.
    keys=["maturacao","maturacao_algas","maturacao_algas_sedimento","algas_potencial"]
    fig,ax=base("Efeitos naturais sobre N dissolvido | comparação de hipóteses",5,[.8,1,1,1,1])
    plot(ax[1],"tan_mg_N_L_max",keys,"TAN (mg N/L)",True,2.)
    plot(ax[2],"no2_mg_L_max",keys,"NO$_2^-$ (mg/L)",True,.5)
    for k in keys:
        d=results[k];a=d.n_assimilado_tan_kg+d.n_assimilado_no3_kg
        ax[3].plot(np.r_[0,d.dia_cultivo],np.r_[0,a.cumsum()],color=colors[k],label=labels[k])
        ax[4].plot(np.r_[0,d.dia_cultivo],np.r_[0,d.n_desnitrificado_kg.cumsum()],color=colors[k],label=labels[k])
    ax[3].set_ylabel("N assimilado acum. (kg)");ax[4].set_ylabel("N₂-N acum. (kg)")
    for a in ax[3:]:a.legend(ncol=2,fontsize=8,framealpha=.9)
    save(fig,"03_efeito_processos_naturais.png")
    fig,ax=base("Carga inicial, oxigênio e aeração | nitrificação acoplada",5,[.8,1,1,1,1])
    ax[1].plot(ref.dia_cultivo,ref.racao_fornecida_kg,color="#db7c21",label="Ração fornecida (todos os cenários)")
    ax[1].set_ylabel("Ração (kg/dia)")
    r=ax[1].twinx();r.plot(ref.dia_cultivo,ref.biomassa_fim_kg/1000,color="#2d8a53",label="Biomassa")
    r.set_ylabel("Biomassa (t)");lines=ax[1].lines+r.lines;ax[1].legend(lines,[l.get_label() for l in lines],fontsize=9)
    plot(ax[2],"nitrificacao_o2_kg",select,"kg O₂/dia")
    plot(ax[3],"od_min_mg_L",select,"OD mínimo (mg/L)",threshold=5.)
    plot(ax[4],"aeradores_max",select,"Aeradores máx.")
    ax[4].set_ylim(0,max(results[k].aeradores_max.max() for k in select)+1)
    save(fig,"04_oxigenio_aeracao_30dias.png")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--termico",type=Path,default=ROOT/"resultados_digital_twin.csv")
    parser.add_argument("--output",type=Path,default=ROOT/"outputs/nitrogenio/inicio_30dias")
    parser.add_argument("--sem-graficos",action="store_true")
    args=parser.parse_args()
    cfg=replace(Config(),max_days=30)
    thermal=load_thermal(args.termico)
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    stats=[];results={};params={};frames=[]
    for name,description,ncfg,cls in make_scenarios():
        df,d,summary=run(thermal,cfg,ncfg,balance_cls=cls)
        d=diagnostic_columns(df,d,ncfg)
        results[name]=d
        params[name]={"descricao":description,"modelo":cls.__name__,"nitrogenio":asdict(ncfg)}
        fields=dict(cenario=name,descricao=description,**summary,
                 atividade_aob_dia30=float(d.atividade_aob_fim.iloc[-1]),
                 atividade_nob_dia30=float(d.atividade_nob_fim.iloc[-1]),
                 clorofila_proxy_dia30_ug_L=float(d.clorofila_proxy_ug_L.iloc[-1]),
                 n_assimilado_total_kg=float(df.n_assimilado_tan_kg.sum()+df.n_assimilado_no3_kg.sum()),
                 tan_dia30_pico=float(d.tan_mg_N_L_max.iloc[-1]),
                 nh3_dia30_pico=float(d.nh3_mg_L_max.iloc[-1]),
                 no2_dia30_pico=float(d.no2_mg_L_max.iloc[-1]),
                 no3_dia30_pico=float(d.no3_mg_N_L_max.iloc[-1]))
        stats.append(fields)
        frames.append(d.assign(cenario=name))
        # Série extensa local para replicação e medições; agenda do cenário
        # integrado ilustrativo (não uma recomendação de acionamento real).
        df.to_csv(out/f"serie_30d_{name}.csv",index=False,sep=";",decimal=",",float_format="%.8g")
        if name=="maturacao_algas_sedimento":
            schedule(df).to_csv(out/"operacao_aeradores.csv",index=False,sep=";",decimal=",",float_format="%.8g")
        print(name, "E1",round(fields["atividade_aob_dia30"],3),"E2",round(fields["atividade_nob_dia30"],3),
              "TAN",round(summary["tan_mg_N_L_max"],3),"NH3",round(summary["nh3_mg_L_max"],3),
              "NO2",round(summary["no2_mg_L_max"],3),"NO3-N",round(summary["no3_mg_N_L_max"],3),
              "clorofila",round(fields["clorofila_proxy_dia30_ug_L"],3),"assim",round(fields["n_assimilado_total_kg"],3),
              "denit",round(summary["n_desnitrificado_kg_total"],3),flush=True)
    (out/"config_cenarios.json").write_text(json.dumps({"oxigenio":asdict(cfg),"cenarios":params},ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"resumo.json").write_text(json.dumps(stats,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    cols=["cenario","descricao","status","dias","racao_total_kg","biomassa_final_kg","tan_mg_N_L_max","nh3_mg_L_max","no2_mg_L_max","no3_mg_N_L_max",
          "primeiro_dia_alerta_nh3","primeiro_dia_alerta_no2","primeiro_dia_alerta_no3","horas_alerta_nh3","horas_alerta_no2",
          "tan_dia30_pico","nh3_dia30_pico","no2_dia30_pico","no3_dia30_pico",
          "atividade_aob_dia30","atividade_nob_dia30","clorofila_proxy_dia30_ug_L","n_assimilado_total_kg",
          "n_desnitrificado_kg_total","n_efluente_kg_total","n_racao_kg_total","n_retido_peixes_kg_total","n_final_kg","n_inicial_kg",
          "nitrificacao_o2_kg_total","od_min_mg_L","aeradores_max","energia_estimada_kWh","residuo_balanco_n_max_kg","residuo_balanco_n_acumulado_kg"]
    pd.DataFrame(stats)[cols].to_csv(out/"comparacao_cenarios.csv",index=False,sep=";",decimal=",",float_format="%.8g")
    pd.concat(frames,ignore_index=True).to_csv(out/"resumo_diario_cenarios.csv",index=False,sep=";",decimal=",",float_format="%.8g")
    if not args.sem_graficos:
        export_plots(results,params,cfg,out)

if __name__=="__main__":
    main()
