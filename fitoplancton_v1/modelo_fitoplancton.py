"""Fitoplâncton V1: estado conservativo N, clorofila-a observável, luz e OD/pH.

Extensão isolada da referência PH V1; NÃO VALIDADO.
Não cria uma segunda biomassa nem soma a fotossíntese empírica anterior.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import sys

# Cópia versionada necessária à reprodução, independente das versões do OD raiz.
sys.path.insert(0,str(Path(__file__).resolve().parent/'base'))
from ph_model import PHConfig, PHBalance
from nitrogen_ecosystem import C_PER_N_ALGAE
from nitrogen_balance import loss

@dataclass(frozen=True)
class PhytoConfig(PHConfig):
    # Hipóteses ópticas exploratórias; medir k com PAR em múltiplas profundidades.
    water_extinction_m_inv: float = .5
    chl_extinction_m2_mg: float = .01
    # Chl-a em água de entrada, a partir de N algal, mg N/L.
    inlet_algas_mg_N_L: float = 0.
    # Fração de carbono na matéria seca, estimativa não medida.
    algae_carbon_dry_fraction: float = .45
    # P é uma forçante de sensibilidade, não um balanço de P.
    phosphorus_limit_enabled: int = 0
    reactive_phosphorus_mg_P_L: float = .02
    phosphorus_half_mg_P_L: float = .01

    def validate(self):
        super().validate()
        if not 0 < self.algae_carbon_dry_fraction <= 1:
            raise ValueError('Fração de C na matéria seca deve estar em (0,1]')
        if self.phosphorus_limit_enabled not in (0,1) or self.phosphorus_half_mg_P_L <= 0:
            raise ValueError('Configuração de P inválida')

def observations(stock_N,scale,cfg):
    """scale = volume_m3/1000; saída mg/L ou µg/L; não contagem de células."""
    n=stock_N/scale
    c=n*C_PER_N_ALGAE
    return dict(fitoplancton_mg_N_L=n,fitoplancton_mg_C_L=c,
                fitoplancton_seco_estimado_mg_L=c/cfg.algae_carbon_dry_fraction,
                clorofila_a_ug_L=n/cfg.algae_n_to_chla*1000)

def average_light_limitation(solar,half,k,depth):
    """Média do fator local I/(I+K) em 0..depth; I(z)=I0 exp(-kz)."""
    if solar<0 or half<=0 or k<0 or depth<=0:
        raise ValueError('Parâmetros ópticos inválidos')
    if solar==0:
        return 0.
    a=k*depth
    if a<1e-8:
        return solar/(solar+half)
    # log1p evita cancelamento; forma analítica da integral em profundidade.
    return (math.log1p(solar/half)-math.log1p(solar*math.exp(-a)/half))/a

class PhytoBalance(PHBalance):
    def check_oxygen_config(self,cfg,coupled):
        super().check_oxygen_config(cfg,coupled)
        self.depth=cfg.depth_m

    def prepare(self,feed,gain,weight,temp,oxygen,solar,h):
        self._phyto_initial=self.stock['algas']
        self._solar=solar
        return super().prepare(feed,gain,weight,temp,oxygen,solar,h)

    def _algal_uptake(self,s,qt,light,h):
        p=self.cfg
        # Estoque após perdas no passo, antes da assimilação.
        chl=observations(s['algas'],self.scale,p)['clorofila_a_ug_L']
        k=p.water_extinction_m_inv+p.chl_extinction_m2_mg*chl
        average=average_light_limitation(self._solar,p.algae_light_half_w_m2,k,self.depth)
        fp=p.reactive_phosphorus_mg_P_L/(p.reactive_phosphorus_mg_P_L+p.phosphorus_half_mg_P_L) if p.phosphorus_limit_enabled else 1.
        self._optics=dict(k_luz_m_inv=k,fator_luz_medio=average,
                          fator_P_prescrito=fp,radiacao_fundo_proxy_W_m2=self._solar*math.exp(-k*self.depth))
        # A classe pai conserva N e limita pelo estoque de DIC. A antiga
        # capacidade efetiva e limitação residual mantêm-se hipóteses.
        return super()._algal_uptake(s,qt,average*fp,h)

    def finish(self,actual_o2,coupled):
        h=self.pending[3];temp=self.pending[2];p=self.cfg
        qt=p.mineral_q10**((temp-25)/10)
        alg_loss=loss(self._phyto_initial,(p.algae_return_day_25*qt+p.algae_settling_day)/24,h)
        f=super().finish(actual_o2,coupled)
        deposited=alg_loss-f['n_retorno_algas_kg']
        growth=f['n_assimilado_tan_kg']+f['n_assimilado_no3_kg']
        residual=(self.stock['algas']-self._phyto_initial-growth+f['n_retorno_algas_kg']+deposited
                  -f['n_entrada_algas_kg']+f['n_efluente_algas_kg'])
        if abs(residual)>1e-9 or deposited < -1e-10:
            raise ArithmeticError('Balanço de biomassa algal inválido')
        f.update(observations(self.stock['algas'],self.scale,p),**self._optics,
                 clorofila_inicio_ug_L=observations(self._phyto_initial,self.scale,p)['clorofila_a_ug_L'],
                 estoque_algas_inicio_kg_N=self._phyto_initial,
                 n_crescimento_algas_kg=growth,n_deposicao_algas_kg=deposited,
                 residuo_fitoplancton_kg_N=residual)
        return f
