"""Executa o digital twin N, isolado ou acoplado ao OD. NÃO VALIDADO."""
from __future__ import annotations
import argparse
import json
from dataclasses import asdict, replace
from pathlib import Path
import numpy as np
import pandas as pd
from dissolved_oxygen_model import Config, ROOT, load_thermal, simulate, summarize, schedule
from nitrogen_balance import NitrogenBalance, NitrogenConfig, VALIDATION

CONCS=["tan_mg_N_L","nh3_mg_L","nh3_mg_N_L","nh4_mg_N_L","no2_mg_N_L","no3_mg_N_L","no2_mg_L","no3_mg_L"]
FLUXES=["n_racao_kg","n_retido_peixes_kg","n_nao_ingerido_kg","n_fezes_kg",
        "n_excretado_tan_kg","n_mineral_organico_kg","n_mineral_sedimento_kg",
        "n_sedimentado_kg","n_assimilado_tan_kg","n_assimilado_no3_kg","n_desnitrificado_kg",
        "n_volatilizado_kg","n_entrada_agua_kg","n_efluente_kg",
        "n_nitrificado_etapa1_kg","n_nitrificado_etapa2_kg","nitrificacao_o2_kg",
        "nitrificacao_potencial_o2_kg","nitrificacao_deficit_o2_kg","alcalinidade_demanda_kg_CaCO3"]
ALERTS=["alerta_nh3","alerta_no2","alerta_no3"]


def read_config(path, cls):
    d=json.loads(path.read_text(encoding="utf-8")) if path else {}
    if "feeding_hours" in d:
        d["feeding_hours"]=tuple(d["feeding_hours"])
    return cls(**d)


def daily_nitrogen(df,daily,cfg):
    grouped=df.groupby("dia_cultivo")
    series={}
    for col in CONCS:
        series[col.removesuffix("_mg_N_L").removesuffix("_mg_L")+"_"+("N" if "_mg_N_L" in col else "ion")+"_media"]=grouped[col].mean()
        series[col+"_max"]=grouped[col].max()
    for col in FLUXES:
        series[col]=grouped[col].sum()
    for col in [c for c in df.columns if c.startswith("estoque_")]:
        series[col]=grouped[col].last()
    for col in ALERTS:
        series["horas_"+col]=grouped[col].sum()*cfg.step_minutes/60
    series["residuo_balanco_n_max_kg"]=grouped.residuo_balanco_n_kg.apply(lambda s:s.abs().max())
    series["residuo_acumulado_n_kg"]=grouped.residuo_acumulado_n_kg.last()
    series["ph_cenario"]=grouped.ph_cenario.first()
    series["proteina_bruta_fracao"]=grouped.proteina_bruta_fracao.first()
    return daily.merge(pd.DataFrame(series),left_on="dia_cultivo",right_index=True,validate="one_to_one")


def nitrogen_summary(df,daily,cfg,ncfg,mode,balance):
    out=summarize(df,daily,cfg)
    out.update(status=VALIDATION,modo=mode,ph_cenario=ncfg.ph,renovacao_N_frac_dia=ncfg.exchange_fraction_day,
               renovacao_OD_frac_dia=cfg.daily_exchange_fraction,
               n_inicial_kg=balance.initial_total,n_final_kg=float(df.estoque_n_kg.iloc[-1]),
               n_retencao_fracao=float(df.n_retido_peixes_kg.sum()/df.n_racao_kg.sum()) if df.n_racao_kg.sum() else None,
               residuo_balanco_n_max_kg=float(df.residuo_balanco_n_kg.abs().max()),
               residuo_balanco_n_acumulado_kg=float(df.residuo_acumulado_n_kg.iloc[-1]),
               residuo_balanco_n_acumulado_max_kg=float(df.residuo_acumulado_n_kg.abs().max()))
    for col in CONCS:
        i=df[col].idxmax()
        out[col+"_max"]=float(df.loc[i,col])
        out[col+"_dia_pico"]=int(df.loc[i,"dia_cultivo"])
    for col in FLUXES:
        out[col+"_total"]=float(df[col].sum())
    for col in ALERTS:
        hits=df.loc[df[col],"dia_cultivo"]
        out["horas_"+col]=float(df[col].sum()*cfg.step_minutes/60)
        out["primeiro_dia_"+col]=int(hits.iloc[0]) if len(hits) else None
    out["estoques_finais_kg_N"]={k:float(v) for k,v in balance.stock.items()}
    return out


def run(thermal,cfg,ncfg,mode="acoplado",*,balance_cls=NitrogenBalance):
    if mode not in ("acoplado","isolado"):
        raise ValueError("Modo inválido")
    balance=balance_cls(ncfg,cfg.volume_m3)
    df,daily=simulate(thermal,cfg,nitrogen=balance,coupled=(mode=="acoplado"))
    daily=daily_nitrogen(df,daily,cfg)
    return df,daily,nitrogen_summary(df,daily,cfg,ncfg,mode,balance)


def compare_measurements(df,path):
    """Importa medições de fim do passo. Períodos separados, NÃO ajusta modelo.
    CSV ; decimal vírgula; data, periodo=calibracao|validacao + qualquer coluna
    explicitamente identificada em CONCS. Não combina períodos nem completa lacunas.
    """
    m=pd.read_csv(path,sep=";",decimal=",")
    if not {"data","periodo"}<=set(m):
        raise ValueError("CSV precisa data e periodo (calibracao/validacao)")
    m["data"]=pd.to_datetime(m.data,errors="raise")
    if m.data.duplicated().any() or not set(m.periodo)<= {"calibracao","validacao"}:
        raise ValueError("Datas duplicadas ou períodos inválidos")
    if {"calibracao","validacao"}<=set(m.periodo):
        if m.loc[m.periodo=="calibracao","data"].max()>=m.loc[m.periodo=="validacao","data"].min():
            raise ValueError("Validação deve ocorrer depois da calibração")
    cols=[c for c in CONCS if c in m]
    if not cols:
        raise ValueError(f"Nenhuma variável com unidade reconhecida: {CONCS}")
    model=df[["data_fim",*cols]].rename(columns={"data_fim":"data"})
    pairs=m.merge(model,on="data",suffixes=("_medido","_modelo"),how="left",validate="one_to_one")
    metrics={}
    for col in cols:
        observed=pd.to_numeric(pairs[col+"_medido"],errors="raise")
        if (observed.dropna()<0).any() or not np.isfinite(observed.dropna()).all():
            raise ValueError(f"Medição inválida: {col}")
        for period,g in pairs.groupby("periodo"):
            x=g[[col+"_medido",col+"_modelo"]].dropna()
            if x.empty:
                metrics[f"{col}:{period}"]={"n":0,"sem_par":int(len(g))}
                continue
            r=x[col+"_modelo"]-x[col+"_medido"]
            metrics[f"{col}:{period}"]={"n":len(x),"sem_par":len(g)-len(x),"RMSE":float(np.sqrt((r*r).mean())),"vies":float(r.mean()),"unidade":"mg N/L" if "_mg_N_L" in col else "mg/L"}
    return {"status":"COMPARACAO — SEM CALIBRACAO OU VALIDACAO FORMAL","metricas":metrics}


def save_data(df,daily,stats,cfg,ncfg,out):
    out.mkdir(parents=True,exist_ok=True)
    for name,data in (("serie_nitrogenio.csv",df),("resumo_diario.csv",daily),("operacao_aeradores.csv",schedule(df))):
        data.to_csv(out/name,index=False,sep=";",decimal=",",float_format="%.8g")
    (out/"resumo.json").write_text(json.dumps(stats,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    (out/"config_executada.json").write_text(json.dumps({"oxigenio":asdict(cfg),"nitrogenio":asdict(ncfg),"modo":stats["modo"]},ensure_ascii=False,indent=2),encoding="utf-8")


def export_plots(df,d,cfg,ncfg,out,baseline=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.style.use("seaborn-v0_8-whitegrid")
    plt.rcParams.update({"font.size":10,"axes.titlesize":12})
    x=d.dia_cultivo
    purple="#8549a6"; blue="#1864ab"; orange="#db7c21"; green="#2d8a53"; red="#c9343f"
    def base(title,n=3,ratios=None):
        fig,ax=plt.subplots(n,1,figsize=(11,3.0*n),sharex=True,
                            layout="constrained",gridspec_kw={"height_ratios":ratios or [1]*n})
        ax[0].plot(x,d.temperatura_media_C,color=purple,label="Temperatura média diária da água")
        ax[0].set_ylabel("Água (°C)");ax[0].legend(loc="upper center",framealpha=1)
        ax[-1].set_xlabel("Dia de cultivo")
        fig.suptitle(title+" — NÃO VALIDADO",fontweight="bold")
        return fig,ax
    def save(fig,name):
        fig.savefig(out/name,dpi=145);plt.close(fig)
    fig,ax=base(f"Compostos nitrogenados | pH fixo {ncfg.ph:g}",4,[.8,1,1,1])
    ax[1].plot(x,d.tan_N_media,color=blue,label="TAN")
    ax[1].plot(x,d.nh4_N_media,color=green,label="NH₄-N")
    ax[1].fill_between(x,d.tan_N_media,d.tan_mg_N_L_max,color=blue,alpha=.12,label="Média a máximo")
    ax[1].set_ylabel("mg N/L");ax[1].legend()
    ax[2].plot(x,d.nh3_ion_media,color=orange,label="NH₃, média")
    ax[2].plot(x,d.nh3_mg_L_max,color=red,lw=1,label="NH₃, máximo")
    ax[2].axhline(ncfg.alert_nh3_mg_L,color=red,ls=":",label="Triagem NH₃")
    ax[2].set_ylabel("mg NH₃/L");ax[2].legend()
    ax[3].plot(x,d.no2_N_media,color=orange,label="NO₂-N");ax[3].plot(x,d.no3_N_media,color=green,label="NO₃-N")
    ax[3].axhline(ncfg.alert_no2_mg_L*14/46,color=orange,ls=":",label="Triagem NO₂-N")
    ax[3].axhline(ncfg.alert_no3_mg_N_L,color=green,ls=":",label="Triagem NO₃-N")
    ax[3].set_ylabel("mg N/L");ax[3].legend(ncol=2)
    save(fig,"01_compostos_nitrogenados.png")
    fig,ax=base("Alimentação, biomassa e destino do nitrogênio",4,[.8,1,1,1.15])
    ax[1].plot(x,d.biomassa_fim_kg/1000,color=green,label="Biomassa")
    ax[1].set_ylabel("Biomassa (t)");r=ax[1].twinx()
    r.plot(x,d.racao_referencia_kg_dia,color=orange,label="Ração referência")
    restricted=d.racao_prevista_kg-d.racao_fornecida_kg>1e-8
    if restricted.any():
        r.plot(x,d.racao_fornecida_kg,color=orange,ls=":",alpha=.7,label="Ração fornecida")
    if d.ajuste_abate_kg.iloc[-1]>1e-8:
        r.plot(x.iloc[-1],d.racao_fornecida_kg.iloc[-1],marker="o",ls="none",color=red,label="Fornecida no abate")
    r.set_ylabel("kg ração/dia")
    lines=ax[1].lines+r.lines;ax[1].legend(lines,[l.get_label() for l in lines],loc="upper left")
    ax[2].plot(x,d.n_racao_kg,label="N da ração",color=blue)
    ax[2].plot(x,d.n_retido_peixes_kg,label="N retido",color=green)
    ax[2].plot(x,d.n_excretado_tan_kg,label="Excreção",color=orange)
    ax[2].plot(x,d.n_efluente_kg,label="Efluente",color=red)
    ax[2].set_ylabel("kg N/dia");ax[2].legend(ncol=2)
    if d.ajuste_abate_kg.iloc[-1]>1e-8:
        ax[2].annotate("Abate: oferta parcial",xy=(x.iloc[-1],d.n_racao_kg.iloc[-1]),
                       xytext=(-100,20),textcoords="offset points",arrowprops=dict(arrowstyle="->",color=red),
                       color=red,ha="right",fontsize=9)
    ax[3].stackplot(x,*[d[f"estoque_{c}_kg_N"] for c in ("tan","no2","no3","organico","sedimento","algas")],
                     d.estoque_metabolico_kg_N+d.estoque_metabolico2_kg_N,
                     labels=["TAN","Nitrito","Nitrato","Orgânico","Sedimento","Algas","Metabólico"],alpha=.85)
    ax[3].set_ylabel("Estoque (kg N)");ax[3].legend(ncol=3,fontsize=8)
    save(fig,"02_balanco_nitrogenio.png")
    fig,ax=base("Demanda da nitrificação e aeração",4,[.8,1,1,1])
    ax[1].plot(x,d.nitrificacao_o2_kg,color=blue,label="O₂ da nitrificação")
    ax[1].plot(x,d.nitrificacao_potencial_o2_kg,color=red,ls=":",label="Demanda potencial")
    ax[1].set_ylabel("kg O₂/dia");ax[1].legend()
    ax[2].plot(x,d.od_min_mg_L,color=blue,label="OD mínimo, acoplado" if baseline is not None else "OD mínimo")
    if baseline is not None:
        ax[2].plot(baseline.dia_cultivo,baseline.od_min_mg_L,color=green,ls="--",label="OD sem nitrificação explícita")
    ax[2].axhline(cfg.target_do_mg_L,color=orange,ls=":",label="Meta")
    ax[2].set_ylabel("OD (mg/L)");ax[2].legend()
    ax[3].plot(x,d.aeradores_max,color=blue,label="Máximo no dia")
    if baseline is not None:
        ax[3].plot(baseline.dia_cultivo,baseline.aeradores_max,color=green,ls="--",label="Sem nitrificação explícita")
    ax[3].axhline(cfg.aerators,color=orange,ls=":",label="Instalados")
    ax[3].set_ylabel("Aeradores");ax[3].legend()
    save(fig,"03_nitrificacao_aeracao.png")
    fig,ax=base("Energia e demanda estequiométrica de alcalinidade",3,[.8,1,1])
    ax[1].plot(x,d.energia_estimada_kWh,color=blue,label="Energia estimada")
    if baseline is not None:
        ax[1].plot(baseline.dia_cultivo,baseline.energia_estimada_kWh,color=green,ls="--",label="Sem nitrificação explícita")
    ax[1].set_ylabel("kWh/dia");ax[1].legend()
    ax[2].plot(x,d.alcalinidade_demanda_kg_CaCO3,color=orange,label="Consumo teórico da etapa 1")
    ax[2].set_ylabel("kg CaCO₃ eq./dia");ax[2].legend()
    ax[2].set_title("Não é previsão de pH nem de alcalinidade residual",loc="left",fontsize=10)
    save(fig,"04_energia_alcalinidade.png")
    # Perfis do dia inicial, meio do cultivo e pico de NH3.
    days=sorted(set([1,int(d.dia_cultivo.iloc[len(d)//2]),int(df.loc[df.nh3_mg_L.idxmax(),"dia_cultivo"])]))
    fig,axes=plt.subplots(len(days)*3,1,figsize=(11,5.2*len(days)),layout="constrained",squeeze=False)
    for i,day in enumerate(days):
        a,b,c=axes[i*3:i*3+3,0]
        sub=df[df.dia_cultivo==day]
        t=np.arange(len(sub)+1)*cfg.step_minutes/60
        a.step(t,np.r_[sub.temperatura_C,sub.temperatura_C.iloc[-1]],where="post",color=purple,label="Temperatura da água")
        a.set_ylabel("°C");a.legend(loc="upper center")
        a.set_title(f"Dia {day} | biomassa {sub.biomassa_kg.iloc[0]/1000:.1f} t | {sub.racao_kg.sum():.0f} kg ração",loc="left")
        b.plot(t[1:],sub.nh3_mg_N_L,color=orange,label="NH₃-N")
        b.plot(t[1:],sub.no2_mg_N_L,color=green,label="NO₂-N")
        b.set_ylabel("mg N/L");b.legend(loc="upper center",ncol=2,framealpha=1)
        c.plot(t[1:],sub.od_mg_L,color=blue,label="OD")
        c.axhline(cfg.target_do_mg_L,color=orange,ls=":")
        c.set_ylabel("OD (mg/L)")
        rr=c.twinx()
        rr.step(t,np.r_[sub.aeradores_ligados,sub.aeradores_ligados.iloc[-1]],where="post",color=green,label="Aeradores")
        rr.set_ylabel("Aeradores");rr.set_ylim(-.5,cfg.aerators+.5)
        for aa in (a,b,c):
            aa.set_xlim(0,24);aa.set_xticks(np.arange(0,25,3))
        c.set_xlabel("Hora do dia")
        c.legend(loc="upper left");rr.legend(loc="upper right")
    fig.suptitle("Perfis intradiários de temperatura, N e OD — NÃO VALIDADO",fontweight="bold")
    save(fig,"05_perfis_diarios.png")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--termico",type=Path,default=ROOT/"resultados_digital_twin.csv")
    parser.add_argument("--config",type=Path,default=ROOT/"config/nitrogenio_exemplo.json")
    parser.add_argument("--config-od",type=Path)
    parser.add_argument("--output",type=Path,default=ROOT/"outputs/nitrogenio/execucao")
    parser.add_argument("--modo",choices=["isolado","acoplado"],default="acoplado")
    parser.add_argument("--ph",type=float)
    parser.add_argument("--renovacao",type=float,help="fração/dia; diferente de 0,10 apenas no modo isolado")
    parser.add_argument("--dias",type=int)
    parser.add_argument("--medicoes",type=Path)
    parser.add_argument("--sem-graficos",action="store_true")
    args=parser.parse_args()
    cfg=read_config(args.config_od,Config)
    nc=read_config(args.config,NitrogenConfig)
    nc=replace(nc,**{k:v for k,v in {"ph":args.ph,"exchange_fraction_day":args.renovacao}.items() if v is not None})
    if args.dias is not None: cfg=replace(cfg,max_days=args.dias)
    thermal=load_thermal(args.termico)
    df,d,stats=run(thermal,cfg,nc,args.modo)
    if args.medicoes: stats["comparacao_medicoes"]=compare_measurements(df,args.medicoes)
    save_data(df,d,stats,cfg,nc,args.output)
    if not args.sem_graficos:
        baseline=simulate(thermal,cfg)[1] if args.modo=="acoplado" else None
        export_plots(df,d,cfg,nc,args.output,baseline)
    print(json.dumps(stats,ensure_ascii=False,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
