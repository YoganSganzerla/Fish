"""Gráficos do módulo pH com referências, replotagem sem recalcular a simulação."""
from pathlib import Path
import argparse,json
import pandas as pd
from plot_thresholds import PlotThresholds,mark

def plot_all(results,profiles,labels,out,prior_path,thresholds):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.style.use('seaborn-v0_8-whitegrid')
    colors=dict(zip(results,['#60758b','#df942c','#1d70ac','#c54448','#8b5fbf','#16866d']))
    primary='eco_tampao' if 'eco_tampao' in results else next(iter(results))
    ref=results[primary];x=ref.dia_cultivo
    def base(title,n):
        fig,ax=plt.subplots(n,1,figsize=(13,2.65*n),sharex=True,layout='constrained')
        fig.suptitle(title+' — SIMULAÇÃO NÃO VALIDADA',fontweight='bold')
        ax[0].plot(x,ref.temperatura_media_C,color='#7749a5',label='Temperatura da água')
        ax[0].set_ylabel('Água (°C)');mark(ax[0],'temperature',thresholds);ax[0].legend(loc='lower left',fontsize=8)
        ax[-1].set_xlabel('Dia de cultivo');ax[-1].set_xlim(1,max(2,len(ref)))
        return fig,ax
    def save(fig,name):
        fig.get_layout_engine().set(rect=(0,.09,1,.91) if name=='01_ph_ciclo.png' else (0,.035,1,.965))
        fig.text(.01,.006,'Tracejado vermelho: referência de literatura/triagem · traço-ponto âmbar: meta operacional ou alerta do modelo · verde: faixa de referência. Embrapa (2024); FAO (2021).',fontsize=7.5,color='#555555',ha='left',va='bottom')
        fig.savefig(out/name,dpi=150,bbox_inches='tight',pad_inches=.14);plt.close(fig)
    fig,ax=base('pH e química da água | ciclo completo',5)
    for k,d in results.items():
        ax[1].plot(d.dia_cultivo,d.ph_fim_mean,color=colors[k],label=labels[k],lw=1.65)
        ax[1].fill_between(d.dia_cultivo,d.ph_min_dia,d.ph_max_dia,color=colors[k],alpha=.10)
        for a,col in zip(ax[2:],['alcalinidade_mg_CaCO3_L_min','co2_livre_mg_L_max','nh3_mg_L_max']):a.plot(d.dia_cultivo,d[col],color=colors[k],lw=1.5)
    for a,key in zip(ax[1:],('ph','alkalinity','co2','nh3')):mark(a,key,thresholds)
    handles,legend_labels=ax[1].get_legend_handles_labels()
    fig.legend(handles,legend_labels,loc='lower center',bbox_to_anchor=(.5,.026),fontsize=9,ncol=3,frameon=False)
    for a,l in zip(ax[1:],['pH (média e faixa diária)','Alcalinidade mín.\n(mg CaCO₃/L)','CO₂ máximo (mg/L)','NH₃ máxima (mg/L)']):a.set_ylabel(l)
    save(fig,'01_ph_ciclo.png')
    # Um cenário com curvas sincronizadas, pH 06h e 17h e amplitude diária.
    fig,ax=base('Variação diurna e noturna | '+labels[primary],5)
    ax[1].fill_between(x,ref.ph_min_dia,ref.ph_max_dia,color='#75a5ca',alpha=.30,label='Mínimo–máximo')
    ax[1].plot(x,ref.ph_06h,color='#224d7c',label='06h',lw=1.5);ax[1].plot(x,ref.ph_17h,color='#bd5b26',label='17h',lw=1.5)
    mark(ax[1],'ph',thresholds);ax[1].set_ylabel('pH');ax[1].legend(ncol=3,fontsize=8)
    ax[2].plot(x,ref.amplitude_ph_dia,color='#146f83');ax[2].set_ylabel('ΔpH diário');mark(ax[2],'delta_ph',thresholds)
    ax[3].plot(x,ref.od_min_mg_L,color='#2166ac');mark(ax[3],'od',thresholds);ax[3].set_ylabel('OD mínimo (mg/L)')
    ax[4].plot(x,ref.racao_fornecida_kg,color='#d47b22');ax[4].set_ylabel('Ração (kg/d)');mark(ax[4],'feed',thresholds)
    save(fig,'02_ph_variacao_diaria.png')
    # Dias representativos; eixos de pH iguais para preservar comparação.
    prof=profiles[primary];days=sorted(prof.dia_cultivo.unique());fig,ax=plt.subplots(5,len(days),figsize=(4*len(days)+2,12.5),sharex='col',sharey='row',squeeze=False,layout='constrained')
    for j,day in enumerate(days):
        z=prof[prof.dia_cultivo==day];t=(z.data_fim-z.data_inicio.iloc[0]).dt.total_seconds()/3600
        for i,(col,label,color) in enumerate(zip(['temperatura_fim_C','ph_fim','co2_livre_mg_L','od_mg_L','aeradores_ligados'],['Água (°C)','pH','CO₂ (mg/L)','OD (mg/L)','Aeradores'],['#7749a5','#1d70ac','#d4772a','#16866d','#60758b'])):
            a=ax[i,j];a.plot(t,z[col],color=color,lw=1.5)
            mark(a,('temperature','ph','co2','od','aerators')[i],thresholds,labels=(j==len(days)-1))
            # Sombrear luminosidade nula: passo inteiro com radiação nula no início.
            for left,right in zip(t[z.radiacao_W_m2==0]-(t.iloc[0]),t[z.radiacao_W_m2==0]):a.axvspan(left,right,color='#8a93a0',alpha=.07,lw=0)
            if j==0:a.set_ylabel(label)
        ax[0,j].set_title(f'Dia {day}');ax[-1,j].set_xlim(0,24);ax[-1,j].set_xticks([0,6,12,18,24]);ax[-1,j].set_xlabel('Hora do ciclo')
    fig.suptitle('Perfis de 24 h | '+labels[primary]+' — NÃO VALIDADO',fontweight='bold');save(fig,'03_ph_perfis_24h.png')
    fig,ax=base('Fluxos que determinam pH | '+labels[primary],4)
    for k,label,color in [('carbono_peixes_kg','Respiração dos peixes','#aa5538'),('carbono_algas_resp_kg','Respiração algal','#b78d42'),('carbono_sedimento_kg','Sedimento','#7b6e96'),('carbono_desnitrificacao_kg','Desnitrificação','#6b7b82'),('carbono_assimilado_kg','Assimilação algal','#287349'),('carbono_troca_gas_kg','Troca com atmosfera','#347ab7'),('carbono_troca_agua_kg','Renovação','#00a1a0')]:
        y=ref[k+'_dia'];ax[1].plot(x,-y if k=='carbono_assimilado_kg' else y,label=label,color=color,lw=1.2)
    ax[1].set_ylabel('Fluxo C (kg C/d)');mark(ax[1],'flux',thresholds);ax[1].legend(fontsize=8,ncol=2)
    for k,label,color in [('alcalinidade_nitrificacao_kg_CaCO3','Nitrificação','#b74343'),('alcalinidade_desnitrificacao_kg_CaCO3','Desnitrificação','#497d5a'),('alcalinidade_mineralizacao_kg_CaCO3','Mineralização','#aa8545'),('alcalinidade_troca_agua_kg','Renovação','#2166ac')]:ax[2].plot(x,ref[k+'_dia'],label=label,color=color)
    ax[2].set_ylabel('Fluxo alcalinidade\n(kg CaCO₃/d)');mark(ax[2],'flux',thresholds);ax[2].legend(fontsize=8,ncol=2)
    ax[3].plot(x,ref.ph_fim_mean,color='#2166ac');ax[3].set_ylabel('pH médio');mark(ax[3],'ph',thresholds);save(fig,'04_ph_balanco.png')
    if prior_path.is_file() and primary=='eco_tampao':
        old=pd.read_csv(prior_path,sep=';',decimal=',');old=old[old.cenario=='eco_tampao'];old=old[old.dia_cultivo<=len(ref)]
        fig,ax=base('Comparação química anterior vs. pH V1 | mesma hipótese de viveiro',3)
        ax[1].plot(old.dia_cultivo,old.ph_fim_mean,label='V2 · constantes a 25 °C',color='#777',ls='--');ax[1].plot(x,ref.ph_fim_mean,label='pH V1 · T + Henry + transferência implícita',color='#2166ac');ax[1].legend(fontsize=8);ax[1].set_ylabel('pH médio');mark(ax[1],'ph',thresholds)
        ax[2].plot(old.dia_cultivo,old.co2_livre_mg_L_max,color='#777',ls='--');ax[2].plot(x,ref.co2_livre_mg_L_max,color='#2166ac');ax[2].set_ylabel('CO₂ máximo (mg/L)');mark(ax[2],'co2',thresholds);save(fig,'05_ph_comparacao_v2.png')


def existing_csv(path):
    return path if path.is_file() else Path(str(path)+'.gz')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=Path('outputs/ph/v1'))
    parser.add_argument('--output',type=Path,default=None)
    parser.add_argument('--prior',type=Path,default=Path('outputs/nitrogenio/ecossistema_v2/resumo_diario_cenarios.csv'))
    a=parser.parse_args();out=a.output or a.input;out.mkdir(parents=True,exist_ok=True)
    daily=pd.read_csv(existing_csv(a.input/'resumo_diario_ph.csv'),sep=';',decimal=',')
    prof=pd.read_csv(existing_csv(a.input/'perfis_24h.csv'),sep=';',decimal=',',parse_dates=['data_inicio','data_fim'])
    c=json.loads((a.input/'config_cenarios.json').read_text())
    labels={k:v['descricao'] for k,v in c['cenarios'].items()}
    primary='eco_tampao' if 'eco_tampao' in labels else next(iter(labels))
    th=PlotThresholds.from_model(c['oxigenio'],c['cenarios'][primary]['ph'])
    results={k:daily.loc[daily.cenario==k].copy() for k in labels}
    profiles={k:prof.loc[prof.cenario==k].copy() for k in labels}
    plot_all(results,profiles,labels,out,existing_csv(a.prior),th)


if __name__=='__main__':main()
