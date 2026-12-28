"""Balanço de N conservativo por compartimentos. NÃO VALIDADO.
Unidades internas kg N, h, m³. Todas as taxas não medidas são cenários;
ver docs/nitrogenio.md. Sem dispositivos de remoção forçada.
"""
from __future__ import annotations
from dataclasses import dataclass, fields
import math

STOICH1, STOICH2, ALK = 3.43, 1.14, 7.14  # EPA 2010 kg O2 ou CaCO3/kg N
VALIDATION = "NAO VALIDADO — SIMULACAO"
SPECIES = ("tan", "no2", "no3")
NAMES = ("tan", "no2", "no3", "organico", "sedimento", "algas", "metabolico", "metabolico2")


@dataclass(frozen=True)
class NitrogenConfig:
    ph: float = 7.5
    protein_juvenile: float = .38
    protein_growout: float = .32
    protein_switch_g: float = 60.
    body_protein: float = .16
    digestibility: float = .85
    uneaten_fraction: float = 0.  # usuário: consumo integral da ração
    excretion_peak_h_25: float = 6.
    initial_tan_mg_N_L: float = 0.
    initial_no2_mg_N_L: float = 0.
    initial_no3_mg_N_L: float = 0.
    initial_organic_kg_N: float = 0.
    initial_sediment_kg_N: float = 0.
    initial_algae_kg_N: float = 0.
    inlet_tan_mg_N_L: float = 0.
    inlet_no2_mg_N_L: float = 0.
    inlet_no3_mg_N_L: float = 0.
    exchange_fraction_day: float = .10
    # Burford & Lorenzen 2004: n=.15/d; referência de outro viveiro/espécie.
    # Extensão de Monod com capacidade efetiva hipotética, NÃO taxa local.
    aob_k_day_25: float = .15
    nob_k_day_25: float = .30
    aob_substrate_half_mg_N_L: float = 10.
    nob_substrate_half_mg_N_L: float = 10.
    aob_oxygen_half_mg_L: float = .79
    nob_oxygen_half_mg_L: float = .47
    nitrification_q10: float = 1.8
    organic_mineral_day_25: float = .35
    sedimentation_day: float = .8
    sediment_mineral_day_25: float = .06
    mineral_q10: float = 1.8
    # Capacidade natural desconhecida: ZERO no cenário de referência;
    # alternativas explícitas, não equipamento. Estoque algal conserva N.
    algae_uptake_day_25: float = 0.
    algae_light_half_w_m2: float = 100.
    algae_return_day_25: float = .10
    algae_settling_day: float = .8
    denitrification_day_25: float = 0.
    volatilization_nh3_day: float = 0.
    # Indicadores conservadores exploratórios (não limites certificados).
    alert_nh3_mg_L: float = .05
    alert_no2_mg_L: float = .50
    alert_no3_mg_N_L: float = 10.

    def validate(self):
        for f in fields(self):
            x = getattr(self, f.name)
            if not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0:
                raise ValueError(f"{f.name} deve ser número finito não negativo")
        if not 6 <= self.ph <= 9:
            raise ValueError("pH dos cenários: 6–9 (não pH simulado)")
        for k in ("protein_juvenile", "protein_growout", "body_protein", "digestibility", "uneaten_fraction"):
            if not 0 <= getattr(self,k) <= 1:
                raise ValueError(f"{k} fora de [0,1]")
        if self.exchange_fraction_day > 1:
            raise ValueError("Renovação N isolada entre 0 e 100% do volume/dia")
        for k in ("protein_switch_g","excretion_peak_h_25","aob_substrate_half_mg_N_L",
                  "nob_substrate_half_mg_N_L","aob_oxygen_half_mg_L","nob_oxygen_half_mg_L",
                  "nitrification_q10","mineral_q10","algae_light_half_w_m2",
                  "alert_nh3_mg_L","alert_no2_mg_L","alert_no3_mg_N_L"):
            if getattr(self,k) <= 0:
                raise ValueError(f"{k} deve ser positivo")


def nh3_fraction(temp, ph):
    if not 0 <= temp <= 50:
        raise ValueError("Emerson: T fora de 0–50 °C")
    return 1/(1+10**(.09018+2729.92/(temp+273.15)-ph))


def protein_fraction(weight, cfg):
    # Suavização de engenharia, 60g ± fator sqrt(2); não dado biológico.
    u=max(0.,min(1.,.5+math.log(weight/cfg.protein_switch_g)/math.log(2)))
    s=u*u*(3-2*u)
    return cfg.protein_juvenile*(1-s)+cfg.protein_growout*s


def loss(stock, rate_h, h):
    return stock*(-math.expm1(-rate_h*h))


def nitrogen_rate(stock, kg_per_mg_L, k_day, half, oxygen, oxygen_half,
                  temp_factor, ph_factor):
    """Monod saturante em N e OD. vmax = k_day*half (mg N/L/d).
    k_day é inclinação de primeira ordem em baixa concentração."""
    c=stock/kg_per_mg_L
    return (kg_per_mg_L*k_day*half*c/(half+c)*oxygen/(oxygen+oxygen_half)
            *temp_factor*ph_factor/24)


class NitrogenBalance:
    def __init__(self, cfg, volume_m3):
        cfg.validate()
        if not math.isfinite(volume_m3) or volume_m3 <= 0:
            raise ValueError("Volume inválido")
        self.cfg=cfg
        self.v=volume_m3
        self.scale=volume_m3/1000  # kg N/mg N/L
        self.stock={k:0. for k in NAMES}
        for k in SPECIES:
            self.stock[k]=getattr(cfg,f"initial_{k}_mg_N_L")*self.scale
        for k, attr in (("organico","initial_organic_kg_N"),("sedimento","initial_sediment_kg_N"),("algas","initial_algae_kg_N")):
            self.stock[k]=getattr(cfg,attr)
        self.initial_total=sum(self.stock.values())
        self.cumulative_net=0.
        self.pending=None

    def check_oxygen_config(self, cfg, coupled):
        if self.v != cfg.volume_m3:
            raise ValueError("Volume N deve coincidir com OD")
        if coupled and not math.isclose(self.cfg.exchange_fraction_day,cfg.daily_exchange_fraction):
            raise ValueError("Renovação diferente é apenas sensibilidade N isolada; térmico e OD fixos")

    def _algal_uptake(self, s, qt, light, h):
        # V1: assimilação empírica opcional, independente de estoque.
        return {k:loss(s[k],self.cfg.algae_uptake_day_25*qt*light/24,h) for k in ("tan","no3")}

    def _denit_factor(self, s):
        return 1.

    def _nitrifier_activity(self, s, temp, oxygen, pf, tf, h):
        # V1: capacidade efetiva constante.
        return 1.,1.

    def set_water_context(self, inlet_temp, end_temp, altitude):
        """Forçantes opcionais para química aquática; V1/V2 não as utilizam."""

    def _effective_ph(self):
        return self.cfg.ph

    def _sediment_exchange(self, s, h, qt, oxygen, new_sediment, mineral):
        return {}

    def _denit_transfer(self, s, qt, h):
        return loss(s["no3"], self.cfg.denitrification_day_25*qt*self._denit_factor(s)/24,h)

    def _limit_aob(self, r1, flux):
        return r1

    def _oxygen_rates(self, rates, h):
        return rates

    def _finish_environment(self, result, rates, aerators, h):
        return {}

    def prepare(self, feed, gain, weight, temp, oxygen, solar, h):
        if self.pending is not None:
            raise RuntimeError("Finalize o passo anterior")
        if min(feed,gain,oxygen,solar)<0 or h<=0:
            raise ValueError("Entradas de processo inválidas")
        p=self.cfg
        s=self.stock.copy()
        old=sum(s.values())
        pb=protein_fraction(weight,p)
        nfeed=feed*pb/6.25
        retained=gain*p.body_protein/6.25
        absorbed=nfeed*(1-p.uneaten_fraction)*p.digestibility
        if retained>absorbed+1e-10:
            raise ValueError("Ganho previsto exige mais N que o digestível; reveja PB/FCR/digestibilidade")
        uneaten=nfeed*p.uneaten_fraction
        feces=nfeed-absorbed-uneaten
        excretion=max(0.,absorbed-retained)
        s["metabolico"]+=excretion
        s["organico"]+=uneaten+feces
        qt=p.mineral_q10**((temp-25)/10)
        # Dois compartimentos metabólicos em série, solução exata.
        # Pulso de ração: curva gama de ordem 2, pico 1/k=6 h a 25 °C
        # (hipótese informada pelo pico pós-prandial de Obirikorang et al.).
        # Massa transitória conservada inclusive no dia de abate.
        z=qt*h/p.excretion_peak_h_25
        e=math.exp(-z)
        m1,m2=s["metabolico"],s["metabolico2"]
        s["metabolico"]=m1*e
        s["metabolico2"]=(m2+m1*z)*e
        direct=max(0.,m1+m2-s["metabolico"]-s["metabolico2"])
        # Competição mineralização/decantação: frações do mesmo estoque.
        kmin=p.organic_mineral_day_25*qt/24
        ksed=p.sedimentation_day/24
        organic_loss=loss(s["organico"],kmin+ksed,h)
        mineral=organic_loss*kmin/(kmin+ksed) if kmin+ksed else 0.
        settling=organic_loss-mineral
        s["organico"]-=organic_loss
        sed_min=loss(s["sedimento"],p.sediment_mineral_day_25*qt/24,h)
        s["sedimento"]+=settling-sed_min
        s["tan"]+=direct+mineral+sed_min
        # Decomposição/decantação do N algal. Não altera P/OD neste V1.
        kr=p.algae_return_day_25*qt/24
        ks=p.algae_settling_day/24
        alg_loss=loss(s["algas"],kr+ks,h)
        alg_return=alg_loss*kr/(kr+ks) if kr+ks else 0.
        s["algas"]-=alg_loss
        s["organico"]+=alg_return
        s["sedimento"]+=alg_loss-alg_return
        additional=self._sediment_exchange(s,h,qt,oxygen,settling+alg_loss-alg_return,sed_min)
        # Assimilação natural opcional: proxy sem modelo dinâmico de luz/P.
        light=solar/(solar+p.algae_light_half_w_m2)
        uptake=self._algal_uptake(s,qt,light,h)
        for k,x in uptake.items():
            s[k]-=x
            s["algas"]+=x
        # Perdas gasosas opcionais naturais, sem remoção forçada.
        denit=self._denit_transfer(s,qt,h)
        vol=loss(s["tan"],p.volatilization_nh3_day*nh3_fraction(temp,self._effective_ph())/24,h)
        s["no3"]-=denit
        s["tan"]-=vol
        # pH: forma empírica contínua (ótimo 7,5–8,0), hipótese.
        ph=self._effective_ph()
        pf=math.exp(-(max(7.5-ph,ph-8.,0.)/.8)**2)
        tf=p.nitrification_q10**((temp-25)/10)
        aob,nob=self._nitrifier_activity(s,temp,oxygen,pf,tf,h)
        r1=min(s["tan"],h*nitrogen_rate(s["tan"],self.scale,p.aob_k_day_25*aob,
                    p.aob_substrate_half_mg_N_L,oxygen,p.aob_oxygen_half_mg_L,tf,pf))
        r2=min(s["no2"],h*nitrogen_rate(s["no2"],self.scale,p.nob_k_day_25*nob,
                    p.nob_substrate_half_mg_N_L,oxygen,p.nob_oxygen_half_mg_L,tf,pf))
        flux=dict(n_racao_kg=nfeed,n_retido_peixes_kg=retained,n_nao_ingerido_kg=uneaten,
                  n_fezes_kg=feces,n_excrecao_potencial_kg=excretion,n_excretado_tan_kg=direct,
                  n_mineral_organico_kg=mineral,n_mineral_sedimento_kg=sed_min,
                  n_sedimentado_kg=settling+alg_loss-alg_return,n_retorno_algas_kg=alg_return,
                  n_assimilado_tan_kg=uptake["tan"],n_assimilado_no3_kg=uptake["no3"],
                  n_desnitrificado_kg=denit,n_volatilizado_kg=vol,
                  proteina_bruta_fracao=pb,ph_cenario=ph,**additional)
        r1=self._limit_aob(r1,flux)
        demand=STOICH1*r1+STOICH2*r2
        flux["nitrificacao_potencial_o2_kg"]=demand
        self.pending=(s,old,temp,h,r1,r2,demand,flux)
        return demand

    def finish(self, actual_o2, coupled):
        if self.pending is None:
            raise RuntimeError("Prepare o passo antes")
        s,old,temp,h,r1,r2,demand,f=self.pending
        if not math.isfinite(actual_o2) or not -1e-10 <= actual_o2 <= demand+1e-10:
            raise ValueError("Oxigênio efetivo de nitrificação inválido")
        frac=min(1.,max(0.,actual_o2/demand)) if demand else 1.
        r1*=frac; r2*=frac
        s["tan"]-=r1;s["no2"]+=r1-r2;s["no3"]+=r2
        # Renovação: solução exata de mistura contínua a coeficientes constantes.
        k=self.cfg.exchange_fraction_day/24
        incoming=outgoing=0.
        for name in (*SPECIES,"organico","algas"):
            cin=getattr(self.cfg,f"inlet_{name}_mg_N_L",0.)*self.scale
            initial=s[name]
            added=k*cin*h
            s[name]=initial+(cin-initial)*(-math.expm1(-k*h))
            removed=initial+added-s[name]
            incoming+=added;outgoing+=removed
            f[f"n_entrada_{name}_kg"]=added
            f[f"n_efluente_{name}_kg"]=removed
        net=f["n_racao_kg"]-f["n_retido_peixes_kg"]+incoming-outgoing-f["n_desnitrificado_kg"]-f["n_volatilizado_kg"]
        total=sum(s.values())
        residual=total-old-net
        self.cumulative_net+=net
        if min(s.values()) < -1e-9 or abs(residual)>1e-8:
            raise ArithmeticError("Balanço N inválido")
        self.stock=s
        self.pending=None
        tan,no2,no3=[s[k]/self.scale for k in SPECIES]
        nh3n=tan*nh3_fraction(temp,self._effective_ph())
        f.update(n_entrada_agua_kg=incoming,n_efluente_kg=outgoing,
                 n_nitrificado_etapa1_kg=r1,n_nitrificado_etapa2_kg=r2,
                 nitrificacao_o2_kg=STOICH1*r1+STOICH2*r2,
                 nitrificacao_deficit_o2_kg=demand*(1-frac),
                 alcalinidade_demanda_kg_CaCO3=ALK*r1,
                 tan_mg_N_L=tan,nh3_mg_N_L=nh3n,nh4_mg_N_L=tan-nh3n,
                 nh3_mg_L=nh3n*17/14,nh4_mg_L=(tan-nh3n)*18/14,
                 no2_mg_N_L=no2,no3_mg_N_L=no3,no2_mg_L=no2*46/14,no3_mg_L=no3*62/14,
                 alerta_nh3=nh3n*17/14>self.cfg.alert_nh3_mg_L,
                 alerta_no2=no2*46/14>self.cfg.alert_no2_mg_L,
                 alerta_no3=no3>self.cfg.alert_no3_mg_N_L,
                 estoque_n_kg=total,residuo_balanco_n_kg=residual,
                 residuo_acumulado_n_kg=total-self.initial_total-self.cumulative_net,
                 nitrificacao_acoplada=bool(coupled))
        f.update({f"estoque_{k}_kg_N":v for k,v in s.items()})
        return f
