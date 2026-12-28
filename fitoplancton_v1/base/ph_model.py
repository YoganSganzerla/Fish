"""Fish pH V1: carbonato–NH3, T variável, CO2 e OD acoplados à V2 de N.
Não validado. Água doce ideal, sem precipitação, fosfato ou força iônica.
Estados de DIC (kg C) e alcalinidade (kg CaCO3 equivalente) herdados da V2.
"""
from dataclasses import dataclass
import math
from nitrogen_balance import ALK, nh3_fraction
from nitrogen_ecosystem import EcosystemBalance, EcosystemConfig, ALK_PER_N, O2_PER_C


@dataclass(frozen=True)
class PHConfig(EcosystemConfig):
    atmospheric_co2_ppm: float = 420.  # hipótese, não dado do local
    co2_mechanical_multiplier: float = 1. # calibração futura; k OD como proxy
    ph_screen_low: float = 6.5  # referência Embrapa, não controle
    ph_screen_high: float = 8.0

    def validate(self):
        super().validate()
        if self.atmospheric_co2_ppm<=0 or self.atmospheric_co2_ppm>=1e6:
            raise ValueError('CO2 atmosférico inválido')
        if not 0 < self.ph_screen_low < self.ph_screen_high < 14:
            raise ValueError('Faixa de triagem inválida')
        if self.volatilization_nh3_day:
            raise ValueError('Fluxo NH3 gasoso ainda não acoplado à alcalinidade: mantenha 0')


def constants(temp):
    """Harned/Davis, Harned/Scholes, Dickson/Riley (IAEA 2000, eq. 9.23–25).
    T em °C, solução ideal de água doce; domínio 0–40 °C.
    """
    if not math.isfinite(temp) or not 0 <= temp <= 40:
        raise ValueError('Equilíbrio carbonato fora do domínio 0–40 °C')
    t=temp+273.15
    k1=10**(-(3404.71/t + .032786*t -14.8435))
    k2=10**(-(2902.39/t + .02379*t -6.4980))
    kw=math.exp(148.9802-13847.26/t-23.6521*math.log(t))
    # K de dissolução CO2* em mol/L/atm, Plummer & Busenberg 1982.
    kh=10**(108.3865+.01985076*t-6919.53/t-40.4515*math.log10(t)+669365/t**2)
    return k1,k2,kw,kh


def fractions(ph,k1,k2):
    h=10**(-ph);den=h*h+k1*h+k1*k2
    return h*h/den,k1*h/den,k1*k2/den


def _alk_meq(ph,dic,temp,tan,k1,k2,kw):
    h=10**(-ph);_,a1,a2=fractions(ph,k1,k2)
    return dic/12*(a1+2*a2)+tan/14*nh3_fraction(temp,ph)+1000*(kw/h-h)


def dic_from_ph(alk,ph,temp,tan):
    """Alk mg CaCO3/L, TAN mg N/L, saída mg C/L."""
    if not all(map(math.isfinite,(alk,ph,temp,tan))) or tan<0:
        raise ValueError('Estado inicial/entrada inválido')
    k1,k2,kw,_=constants(temp)
    _,a1,a2=fractions(ph,k1,k2)
    c=12*(alk/50-_alk_meq(ph,0,temp,tan,k1,k2,kw))/(a1+2*a2)
    if c<0:raise ValueError('Alcalinidade, pH e TAN incompatíveis')
    return c


def _root(fn):
    lo,hi=-2.,16.
    if not fn(lo)<=0<=fn(hi):raise ArithmeticError('Raiz de pH fora do domínio numérico')
    for _ in range(38):
        mid=(lo+hi)/2
        if fn(mid)<0:lo=mid
        else:hi=mid
    return (lo+hi)/2


def solve_ph(alk,dic,temp,tan):
    if not all(map(math.isfinite,(alk,dic,temp,tan))) or dic<0 or tan<0:
        raise ValueError('Estado químico inválido')
    k1,k2,kw,_=constants(temp)
    return _root(lambda ph:_alk_meq(ph,dic,temp,tan,k1,k2,kw)-alk/50)


def co2_saturation_mg_C_L(temp,altitude,ppm):
    """Henry com pressão atmosférica padrão e pressão de vapor (proxy local)."""
    _,_,_,kh=constants(temp)
    pressure=(1-2.25577e-5*altitude)**5.25588
    vapor=10**(8.10765-1750.286/(235+temp))/760
    return kh*(pressure-vapor)*ppm*1e-6*12*1000


def schmidt_ratio(temp):
    """kCO2/kO2 aproximado para transferência pela interface, n=1/2.
    CO2: Wanninkhof 2014 água doce; O2: polinômio usado no modelo OD.
    """
    s_co2=1923.6-125.06*temp+4.3773*temp**2-.085681*temp**3+.00070284*temp**4
    s_o2=1800.6-120.1*temp+3.7818*temp**2-.047608*temp**3
    if min(s_co2,s_o2)<=0:raise ValueError('Schmidt inválido')
    return math.sqrt(s_o2/s_co2)


def gas_step(alk,dic,temp,tan,k,h,eq):
    """Euler implícito para DIC, sem congelar fração de CO2.
    A alcalinidade e TAN não mudam com transferência de CO2; resolvemos pH
    e DIC final juntos: DIC'=(DIC+k*h*Ceq)/(1+k*h*alpha0(pH')).
    Unidades de concentração mg C/L, k 1/h. Positivo = absorção atmosférica.
    """
    if min(dic,tan,k,h,eq)<0 or not all(map(math.isfinite,(alk,dic,temp,tan,k,h,eq))):
        raise ValueError('Entradas de troca gasosa inválidas')
    if k*h==0:return dic
    k1,k2,kw,_=constants(temp);dt=k*h
    def dc(ph):return (dic+dt*eq)/(1+dt*fractions(ph,k1,k2)[0])
    ph=_root(lambda ph:_alk_meq(ph,dc(ph),temp,tan,k1,k2,kw)-alk/50)
    return dc(ph)


class PHBalance(EcosystemBalance):
    def __init__(self,cfg,volume_m3):
        super().__init__(cfg,volume_m3)
        self._inlet_temp=25.;self._end_temp=None;self._altitude=333.
        self._first=True

    def set_water_context(self,inlet_temp,end_temp,altitude):
        self._inlet_temp=inlet_temp;self._end_temp=end_temp;self._altitude=altitude

    def _end_temperature(self):return self._temp if self._end_temp is None else self._end_temp
    def _solve_ph(self, alk, dic, temp, tan):return solve_ph(alk,dic,temp,tan)
    def _carbonate_fractions(self, ph, temp):
        k1,k2,_,_=constants(temp)
        return fractions(ph,k1,k2)

    def _inlet_dic_kg(self):
        # Hipótese pH e alcalinidade de entrada constantes, T do córrego varia.
        return dic_from_ph(self.cfg.alkalinity_inlet_mg_CaCO3_L,self.cfg.inlet_ph,
                           self._inlet_temp,self.cfg.inlet_tan_mg_N_L)*self.scale

    def prepare(self,feed,gain,weight,temp,oxygen,solar,h):
        if self._first:
            self.dic=dic_from_ph(self.cfg.alkalinity_initial_mg_CaCO3_L,self.cfg.ph,temp,
                                 self.cfg.initial_tan_mg_N_L)*self.scale
            self._first=False
        self._dic_start=self.dic;self._alk_start=self.alk
        return super().prepare(feed,gain,weight,temp,oxygen,solar,h)

    def _gas_exchange(self,rates,aerators,h,tan):
        p=self.cfg;temp=self._temp
        ratio=schmidt_ratio(temp)
        self._k_co2_natural=p.co2_exchange_relative*rates.natural_k*ratio
        self._k_co2_mech=p.co2_exchange_relative*p.co2_mechanical_multiplier*aerators*rates.mechanical_k_unit*ratio
        self._eq_co2=co2_saturation_mg_C_L(temp,self._altitude,p.atmospheric_co2_ppm)
        after=gas_step(self.alk/self.scale,self.dic/self.scale,temp,tan,self._k_co2_natural+self._k_co2_mech,h,self._eq_co2)
        return after*self.scale-self.dic

    def _finish_environment(self,f,rates,aerators,h):
        extra=super()._finish_environment(f,rates,aerators,h)
        p=self.cfg;t=self._end_temperature();a0,a1,a2=self._carbonate_fractions(self.ph,t)
        dic=self.dic/self.scale;tan=f['tan_mg_N_L'];k1,k2,kw,kh=constants(t)
        # Diagnósticos independentes de fluxo: não alteram a massa.
        alk_components=dict(alcalinidade_mineralizacao_kg_CaCO3=ALK_PER_N*(f['n_mineral_organico_kg']+f['n_mineral_sedimento_kg']),
          alcalinidade_assimilacao_tan_kg_CaCO3=-ALK_PER_N*f['n_assimilado_tan_kg'],
          alcalinidade_assimilacao_no3_kg_CaCO3=ALK_PER_N*f['n_assimilado_no3_kg'],
          alcalinidade_desnitrificacao_kg_CaCO3=ALK_PER_N*f['n_desnitrificado_kg'],
          alcalinidade_nitrificacao_kg_CaCO3=-f['alcalinidade_demanda_kg_CaCO3'])
        c_components=dict(carbono_peixes_kg=p.fish_respiration_rq*f['respiracao_peixes_kg']/O2_PER_C,
          carbono_algas_resp_kg=extra['respiracao_algas_kg']/O2_PER_C,
          carbono_agua_kg=f['respiracao_agua_kg']/O2_PER_C,
          carbono_residuos_kg=f['oxidacao_residuos_kg']/O2_PER_C,
          carbono_sedimento_kg=(f['demanda_sedimento_kg']+extra['oxidacao_sedimento_reativo_kg'])/O2_PER_C,
          carbono_desnitrificacao_kg=extra['cod_sedimento_denit_kg']/O2_PER_C)
        extra.update(temperatura_fim_C=t,ph_inicio=f['ph_cenario'],
                     dic_inicio_mg_C_L=self._dic_start/self.scale,
                     alcalinidade_inicio_mg_CaCO3_L=self._alk_start/self.scale,
                     dic_entrada_mg_C_L=self._inlet_dic_kg()/self.scale,
                     ph_entrada_hipotese=p.inlet_ph,alcalinidade_entrada_hipotese_mg_CaCO3_L=p.alkalinity_inlet_mg_CaCO3_L,
                     bicarbonato_mg_L=dic*a1*61/12,carbonato_mg_L=dic*a2*60/12,
                     pK1=-math.log10(k1),pK2=-math.log10(k2),pKw=-math.log10(kw),
                     co2_equilibrio_atmosferico_mg_L=self._eq_co2*44/12,
                     k_co2_natural_h=self._k_co2_natural,k_co2_mecanico_h=self._k_co2_mech,
                     ph_fora_faixa_triagem=self.ph<p.ph_screen_low or self.ph>p.ph_screen_high,
                     residuo_equilibrio_meq_L=_alk_meq(self.ph,dic,t,tan,k1,k2,kw)-self.alk/self.scale/50,
                     residuo_componentes_alk_kg=sum(alk_components.values())-extra['alcalinidade_reacao_kg'],
                     residuo_componentes_carbono_kg=sum(c_components.values())-extra['carbono_respirado_kg'],
                     **alk_components,**c_components)
        return extra
