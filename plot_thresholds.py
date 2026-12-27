"""Padrão de referências gráficas do Fish (somente visualização, não validação).

Referências para viveiro escavado: Embrapa, Manual de piscicultura familiar
em viveiros escavados, 2ª ed., 2024, pp. 57, 64.
NH3 não ionizada: FAO, 8/9/2021, Nile tilapia growth conditions, p. 4.
Metas operacionais/provisórias vêm da configuração do modelo.
"""
from dataclasses import dataclass
import math

REF = '#b12b36'
OP = '#a26717'
BAND = '#388365'


@dataclass(frozen=True)
class PlotThresholds:
    ph_low: float = 6.5
    ph_high: float = 8.0
    temperature_low: float = 26.
    temperature_high: float = 32.
    alkalinity_low: float = 20.
    co2_high: float = 10.
    nh3_high: float = .1
    nh3_alert: float = .05
    od_reference: float = 4.
    od_target: float = 5.
    od_critical: float = 3.
    daily_ph_change: float = 2.
    aerators: int = 26

    @classmethod
    def from_model(cls, od, ph):
        return cls(ph_low=ph['ph_screen_low'], ph_high=ph['ph_screen_high'],
                   nh3_alert=ph['alert_nh3_mg_L'], od_target=od['target_do_mg_L'],
                   od_critical=od['critical_do_mg_L'], aerators=od['aerators'])

    def __post_init__(self):
        if not (0 < self.ph_low < self.ph_high < 14 and
                self.temperature_low < self.temperature_high and
                self.aerators >= 0 and
                all(math.isfinite(x) for x in vars(self).values())):
            raise ValueError('Referências gráficas inválidas')


def line(ax, y, label, *, operational=False, show_label=True):
    """Linha horizontal com unidade no rótulo; não muda série simulada."""
    color=OP if operational else REF
    ax.axhline(y, color=color, linestyle='-.' if operational else '--',
               linewidth=1.05, alpha=.94, zorder=2)
    if show_label:
        ax.annotate(label, xy=(1, y), xycoords=('axes fraction','data'),
                    xytext=(5,0), textcoords='offset points', ha='left', va='center',
                    fontsize=8, color=color, annotation_clip=False)


def band(ax, low, high, low_label, high_label, *, show_label=True):
    ax.axhspan(low, high, facecolor=BAND, alpha=.095, zorder=0)
    line(ax,low,low_label,show_label=show_label)
    line(ax,high,high_label,show_label=show_label)


def mark(ax, key, th, *, labels=True):
    """Aplica faixa ou limite conhecido; nenhum valor universal é inventado."""
    def n(v):return f'{v:g}'.replace('.',',')
    def limit(v, label, operational=False):
        line(ax,v,label,operational=operational,show_label=labels)
    if key=='temperature':
        band(ax,th.temperature_low,th.temperature_high,f'{n(th.temperature_low)} °C mín. ref.',f'{n(th.temperature_high)} °C máx. ref.',show_label=labels)
    elif key=='ph':
        band(ax,th.ph_low,th.ph_high,f'pH {n(th.ph_low)} mín. ref.',f'pH {n(th.ph_high)} máx. ref.',show_label=labels)
    elif key=='alkalinity':
        limit(th.alkalinity_low,f'{n(th.alkalinity_low)} mg CaCO₃/L mín. ref.')
    elif key=='co2':
        limit(th.co2_high,f'{n(th.co2_high)} mg CO₂/L máx. ref.')
    elif key=='nh3':
        limit(th.nh3_high,f'{n(th.nh3_high)} mg NH₃/L ref.')
        if th.nh3_alert!=th.nh3_high:
            limit(th.nh3_alert,f'{n(th.nh3_alert)} mg NH₃/L alerta',True)
    elif key=='od':
        limit(th.od_reference,f'{n(th.od_reference)} mg O₂/L mín. ref.')
        if th.od_target!=th.od_reference:limit(th.od_target,f'{n(th.od_target)} mg O₂/L meta',True)
        if th.od_critical!=th.od_reference and th.od_critical!=th.od_target:limit(th.od_critical,f'{n(th.od_critical)} mg O₂/L crítico (modelo)',True)
    elif key=='delta_ph':
        limit(th.daily_ph_change,f'ΔpH {n(th.daily_ph_change)} ref.')
    elif key=='aerators':
        limit(th.aerators,f'{th.aerators} un. capacidade',True)
    elif key=='flux':
        ax.axhline(0,color='#707070',lw=0.85,ls=':')
        if labels:ax.annotate('0 · balanço',xy=(1,0),xycoords=('axes fraction','data'),xytext=(5,0),textcoords='offset points',ha='left',va='center',fontsize=8,color='#707070',annotation_clip=False)
    elif key=='feed':
        if labels:ax.annotate('Sem limite fixo:\ncurva de alimentação',xy=(1,.5),xycoords='axes fraction',xytext=(5,0),textcoords='offset points',va='center',fontsize=8,color='#707070',annotation_clip=False)
    else:
        raise KeyError(key)
