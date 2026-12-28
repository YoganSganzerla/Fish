"""Revisão dos 30 dias iniciais — hipóteses de maturação e comunidade algal.

Estende o balanço conservativo V1 sem duplicar O2, alimentação ou temperatura.
Atividade bacteriana é um fator adimensional, não biomassa bacteriana medida.
Não modela controle físico, inoculação, adubação nem equipamentos adicionais.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from nitrogen_balance import NitrogenConfig, NitrogenBalance


@dataclass(frozen=True)
class StartupConfig(NitrogenConfig):
    # Estado de capacidade relativa de AOB e NOB, não quantificação de células.
    aob_initial_activity: float = .10
    nob_initial_activity: float = .05
    # μ máxima de maturação (dia^-1 a 25 °C): hipóteses ajustáveis.
    aob_maturation_day_25: float = .30
    nob_maturation_day_25: float = .22
    aob_growth_half_mg_N_L: float = .5
    nob_growth_half_mg_N_L: float = .25
    # Algas: μ máxima de literatura de outro viveiro; zero desativa crescimento.
    algae_growth_day_25: float = 0.
    algae_n_half_mg_N_L: float = .05
    # Capacidade efetiva em kg N e limitação P/luz adicional desconhecida.
    algae_capacity_kg_N: float = 6.24
    algae_other_limitation: float = .7
    algae_n_to_chla: float = 13.
    # Desnitrificação efetiva depende de sedimento orgânico disponível.
    sediment_denit_half_kg_N: float = 2.4

    def validate(self):
        super().validate()
        for k in ("aob_initial_activity","nob_initial_activity","algae_other_limitation"):
            if not 0 <= getattr(self,k) <= 1:
                raise ValueError(f"{k} fora de [0,1]")
        for k in ("aob_growth_half_mg_N_L","nob_growth_half_mg_N_L","algae_n_half_mg_N_L",
                  "algae_capacity_kg_N","algae_n_to_chla","sediment_denit_half_kg_N"):
            if getattr(self,k) <= 0:
                raise ValueError(f"{k} deve ser positivo")
        if self.algae_uptake_day_25!=0:
            raise ValueError("Não combinar assimilação empírica V1 com crescimento algal V1.1")
        if self.initial_algae_kg_N>self.algae_capacity_kg_N:
            raise ValueError("Estoque algal inicial acima da capacidade hipotética")


def logistic_step(a, rate_h, h):
    """Solução estável de da/dt=rate*a*(1-a); 0 e 1 são invariantes."""
    if a<=0 or a>=1 or rate_h==0:
        return a
    return a/(a+(1-a)*math.exp(-rate_h*h))


class StartupBalance(NitrogenBalance):
    def __init__(self,cfg,volume_m3):
        super().__init__(cfg,volume_m3)
        self.aob=cfg.aob_initial_activity
        self.nob=cfg.nob_initial_activity
        self._growth_rates=(0.,0.)
        self._sediment_factor=0.

    def _algal_uptake(self,s,qt,light,h):
        p=self.cfg
        # N inorgânico assimilável = TAN + NO3. Nitrito não é consumido aqui.
        # Fluxo depende da biomassa algal inicial (não gera algas do nada).
        available=s["tan"]+s["no3"]
        c=available/self.scale
        if not available or s["algas"]<=0 or light<=0 or not p.algae_growth_day_25:
            return dict(tan=0.,no3=0.)
        # Curva saturante/lógica de capacidade: proxy de autossombreamento e
        # fatores ainda não modelados; não equivale a medida de clorofila.
        free=max(0.,p.algae_capacity_kg_N-s["algas"])
        specific=(p.algae_growth_day_25*qt*light*c/(p.algae_n_half_mg_N_L+c)
                  *p.algae_other_limitation*(free/p.algae_capacity_kg_N)/24)
        # Passos de 15 min; crescimento exponencial local, limitado ao N livre
        # e espaço algal. Atribuição proporcional aos solutos disponíveis.
        cap=min(available,free)
        total=cap if specific*h>=math.log1p(cap/s["algas"]) else min(cap,s["algas"]*math.expm1(specific*h))
        a=total*s["tan"]/available
        return dict(tan=a,no3=total-a)

    def _denit_factor(self,s):
        # N lábil sedimentar é proxy de carbono/redox, não modelo de poros.
        x=s["sedimento"]
        self._sediment_factor=x/(self.cfg.sediment_denit_half_kg_N+x)
        return self._sediment_factor

    def _nitrifier_activity(self,s,temp,oxygen,pf,tf,h):
        p=self.cfg
        a,i=s["tan"]/self.scale,s["no2"]/self.scale
        # Saturações separadas de crescimento/atividade e conversão de N.
        # Crescimento NOB recebe apenas nitrito já existente no passo.
        self._growth_rates=(
            p.aob_maturation_day_25*tf*pf*a/(a+p.aob_growth_half_mg_N_L)
              *oxygen/(oxygen+p.aob_oxygen_half_mg_L)/24,
            p.nob_maturation_day_25*tf*pf*i/(i+p.nob_growth_half_mg_N_L)
              *oxygen/(oxygen+p.nob_oxygen_half_mg_L)/24)
        return self.aob,self.nob

    def finish(self,actual_o2,coupled):
        if self.pending is None:
            raise RuntimeError("Prepare o passo antes")
        h=self.pending[3]
        demand=self.pending[6]
        fraction=min(1.,max(0.,actual_o2/demand)) if demand else 1.
        a0,b0=self.aob,self.nob
        f=super().finish(actual_o2,coupled)
        # Se falta O2, limita também a maturação. Fator adimensional,
        # nenhuma síntese bacteriana é subtraída artificialmente do estoque N.
        self.aob=logistic_step(a0,self._growth_rates[0]*fraction,h)
        self.nob=logistic_step(b0,self._growth_rates[1]*fraction,h)
        # clorofila proxy: N algal (kg)/4.8 (kg/mg N/L)/13*1000 µg/mg
        f.update(atividade_aob_inicio=a0,atividade_nob_inicio=b0,
                 atividade_aob_fim=self.aob,atividade_nob_fim=self.nob,
                 fator_sedimento_desnitrificacao=self._sediment_factor,
                 clorofila_proxy_ug_L=(self.stock["algas"]/self.scale
                                       /self.cfg.algae_n_to_chla*1000))
        return f
