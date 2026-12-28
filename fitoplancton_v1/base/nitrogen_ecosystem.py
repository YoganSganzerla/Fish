"""Acoplamento N–OD–carbonato/sedimento de viveiro. Cenários NÃO VALIDADOS.
Sem intervenções ou mudanças na temperatura, ração, biomassa e vazão.
Unidades: kg N, kg COD (equivalente O2), kg C inorgânico, kg CaCO3 eq., h.
"""
from dataclasses import dataclass, replace
import math
from nitrogen_balance import ALK, loss, nh3_fraction
from nitrogen_startup import StartupBalance, StartupConfig

# Redfield (106 C : 16 N) e EFDC EPA, eq. 2.88–2.90.
C_PER_N_ALGAE = 106*12/(16*14)
O2_PER_C = 32/12
O2_PER_N_TAN = C_PER_N_ALGAE*O2_PER_C
O2_PER_N_NO3 = 138*32/(16*14)
ALK_PER_N = 50/14  # 1 eq/mol N, aproximação sem contribuição do fosfato
COD_PER_N_DENIT = 2.86  # eq. O2 por kg NO3-N reduzido a N2 (sem síntese)


@dataclass(frozen=True)
class EcosystemConfig(StartupConfig):
    # Água de entrada e condição inicial: hipóteses, nunca medições.
    alkalinity_initial_mg_CaCO3_L: float = 100.
    alkalinity_inlet_mg_CaCO3_L: float = 100.
    inlet_ph: float = 7.5
    # Fração de respiração de fundo não atribuída às algas:
    # substituímos (em vez de somar) a parte algal da V1.
    water_background_fraction: float = .5
    sediment_background_fraction: float = .25
    algae_maintenance_day_25: float = .05
    fish_respiration_rq: float = .85
    co2_exchange_relative: float = 1.0
    atmospheric_co2_mg_C_L: float = .17
    sediment_organic_c_to_n: float = 8.
    sediment_burial_day: float = .01
    sediment_aerobic_day_25: float = .025
    sediment_oxygen_half_mg_L: float = .5
    sediment_anoxic_fraction: float = .7

    def validate(self):
        super().validate()
        for k in ('water_background_fraction','sediment_background_fraction','sediment_anoxic_fraction'):
            if getattr(self,k)>1:
                raise ValueError(f'{k} deve estar em [0,1]')
        if not 6 <= self.inlet_ph <= 9:
            raise ValueError('pH de entrada fora de 6–9')
        for k in ('alkalinity_initial_mg_CaCO3_L','alkalinity_inlet_mg_CaCO3_L',
                  'sediment_organic_c_to_n','sediment_oxygen_half_mg_L'):
            if getattr(self,k)<=0:
                raise ValueError(f'{k} deve ser positivo')
        if not 0 < self.fish_respiration_rq <= 1.5:
            raise ValueError('RQ inválido')


def carbonate_fractions(ph):
    """Equilíbrio carbonato em água doce, constantes aproximadas a 25°C.
    O equilíbrio NH3 usa T real separadamente; não há íons/precipitação.
    """
    h=10**(-ph); k1=10**(-6.35); k2=10**(-10.33)
    den=h*h+k1*h+k1*k2
    return h*h/den,k1*h/den,k1*k2/den


def water_alk(ph,temp,tan):
    # meq/L; contribuição de água e amônia livre, além do carbonato.
    return 1000*(10**(ph-14)-10**(-ph)) + tan/14*nh3_fraction(temp,ph)


def dic_from_ph(alk,ph,temp=25.,tan=0.):
    """mg C/L a partir de mg CaCO3/L, pH e TAN mg N/L."""
    _,a1,a2=carbonate_fractions(ph)
    dic=12*(alk/50-water_alk(ph,temp,tan))/(a1+2*a2)
    if dic<0:
        raise ValueError('Condição inicial alcalinidade/pH/TAN incompatível')
    return dic


def solve_ph(alk,dic,temp,tan):
    """Raiz de alcalinidade total simplificada (não recorta o pH)."""
    target=alk/50
    def calc(ph):
        _,a1,a2=carbonate_fractions(ph)
        return dic/12*(a1+2*a2)+water_alk(ph,temp,tan)
    lo,hi=-2.,16.
    if not calc(lo)<=target<=calc(hi):
        raise ArithmeticError('Equilíbrio ácido-base fora do domínio numérico')
    for _ in range(42):
        mid=(lo+hi)/2
        if calc(mid)<target:lo=mid
        else:hi=mid
    return (lo+hi)/2


class EcosystemBalance(StartupBalance):
    def __init__(self,cfg,volume_m3):
        super().__init__(cfg,volume_m3)
        self.stock['sedimento_estavel']=0.
        self.cod=cfg.initial_sediment_kg_N*cfg.sediment_organic_c_to_n*O2_PER_C
        self.alk=cfg.alkalinity_initial_mg_CaCO3_L*self.scale
        self.dic=dic_from_ph(cfg.alkalinity_initial_mg_CaCO3_L,cfg.ph,25.,cfg.initial_tan_mg_N_L)*self.scale
        self.inlet_dic=dic_from_ph(cfg.alkalinity_inlet_mg_CaCO3_L,cfg.inlet_ph,25.,cfg.inlet_tan_mg_N_L)*self.scale
        self.ph=cfg.ph
        self._temp=25.

    def check_oxygen_config(self,cfg,coupled):
        super().check_oxygen_config(cfg,coupled)
        if not coupled:
            raise ValueError('Ecossistema exige OD acoplado')

    def _effective_ph(self):
        return self.ph

    def _solve_ph(self, alk, dic, temp, tan):
        return solve_ph(alk,dic,temp,tan)

    def _carbonate_fractions(self, ph, temp):
        return carbonate_fractions(ph)

    def _inlet_dic_kg(self):
        return self.inlet_dic

    def _end_temperature(self):
        return self._temp

    def _gas_exchange(self, rates, aerators, h, tan):
        # Exatamente a V2 anterior: α0 congelada, constantes a 25 °C.
        p=self.cfg;temp=self._temp
        ph_mid=self._solve_ph(self.alk/self.scale,self.dic/self.scale,temp,tan)
        a0=self._carbonate_fractions(ph_mid,temp)[0]
        k=p.co2_exchange_relative*(rates.natural_k+aerators*rates.mechanical_k_unit)
        return (p.atmospheric_co2_mg_C_L*self.scale/a0-self.dic)*(-math.expm1(-k*a0*h))

    def prepare(self,feed,gain,weight,temp,oxygen,solar,h):
        self._temp=temp
        self.ph=self._solve_ph(self.alk/self.scale,self.dic/self.scale,temp,self.stock['tan']/self.scale)
        self._cod_old=self.cod
        self._alg_old=self.stock['algas']
        return super().prepare(feed,gain,weight,temp,oxygen,solar,h)

    def _sediment_exchange(self,s,h,qt,oxygen,new_sediment,mineral):
        p=self.cfg
        # N enterrado continua no tanque, não é uma remoção artificial.
        # COD reativo estimado dos particulados recém-depositados; hidrólise
        # de N e oxidação do C não são obrigadas a ter a mesma cinética.
        self._cod_input=new_sediment*p.sediment_organic_c_to_n*O2_PER_C
        self.cod+=self._cod_input
        frac=-math.expm1(-p.sediment_burial_day*h/24)
        buried=s['sedimento']*frac
        s['sedimento']-=buried
        s['sedimento_estavel']+=buried
        self._cod_buried=self.cod*frac
        self.cod-=self._cod_buried
        self._sed_aerobic_rate=p.sediment_aerobic_day_25*qt*oxygen/(oxygen+p.sediment_oxygen_half_mg_L)/24
        return {'n_enterrado_kg':buried,'cod_sedimento_entrada_kg':self._cod_input,
                'cod_sedimento_enterrado_kg':self._cod_buried}

    def _algal_uptake(self,s,qt,light,h):
        uptake=super()._algal_uptake(s,qt,light,h)
        # Formação de biomassa nova não pode consumir mais C que o DIC presente.
        needed=sum(uptake.values())*C_PER_N_ALGAE
        mult=min(1.,self.dic/needed) if needed else 1.
        return {k:x*mult for k,x in uptake.items()}

    def _denit_transfer(self,s,qt,h):
        p=self.cfg
        # Zonas anóxicas do sedimento coexistem com OD alto na coluna.
        potential=loss(s['no3'],p.denitrification_day_25*qt*self._denit_factor(s)*p.sediment_anoxic_fraction/24,h)
        n=min(potential,self.cod/COD_PER_N_DENIT)
        self._cod_denit=n*COD_PER_N_DENIT
        self.cod-=self._cod_denit
        return n

    def _alk_before_nit(self,f):
        # NH4 assimilado consome 1 eq/mol N, NO3 assimilado recupera 1;
        # amonificação orgânica e desnitrificação recuperam 1 eq/mol N.
        # Excreção metabólica: contraíon desconhecido, sem crédito de alcalinidade.
        return ALK_PER_N*(f['n_mineral_organico_kg']+f['n_mineral_sedimento_kg']
                         +f['n_assimilado_no3_kg']-f['n_assimilado_tan_kg']+f['n_desnitrificado_kg'])

    def _limit_aob(self,r1,flux):
        # AOB não oxida mais N do que o tampão disponível permite neste passo.
        return min(r1,max(0.,self.alk+self._alk_before_nit(flux))/ALK)

    def _oxygen_rates(self,rates,h):
        p=self.cfg
        f=self.pending[7]
        # Não somar fotossíntese calculada com a fotossíntese empírica da V1.
        photo=(O2_PER_N_TAN*f['n_assimilado_tan_kg']+O2_PER_N_NO3*f['n_assimilado_no3_kg'])/h
        qt=p.mineral_q10**((self._temp-25)/10)
        alg_resp=self._alg_old*C_PER_N_ALGAE*O2_PER_C*p.algae_maintenance_day_25*qt/24
        # Capacidade por estoque COD após desnitrificação; não duplica o
        # consumo anterior de sedimento (só permanece a fração de fundo).
        sed_resp=loss(self.cod,self._sed_aerobic_rate,h)/h
        return replace(rates,production_kg_h=photo,
                       water_demand_kg_h=rates.water_demand_kg_h*p.water_background_fraction,
                       sediment_demand_kg_h=rates.sediment_demand_kg_h*p.sediment_background_fraction,
                       algal_respiration_kg_h=alg_resp,sediment_reactive_kg_h=sed_resp)

    def _finish_environment(self,f,rates,aerators,h):
        p=self.cfg;temp=self._temp
        aerobic=f.get('oxidacao_sedimento_reativo_kg',0.)
        algresp=f.get('respiracao_algas_kg',0.)
        self.cod-=aerobic
        cod_res=self.cod-self._cod_old-self._cod_input+self._cod_buried+self._cod_denit+aerobic
        if self.cod < -1e-8 or abs(cod_res)>1e-8:
            raise ArithmeticError('Balanço COD sedimentar inválido')
        # Balanço de alcalinidade e DIC, antes da renovação.
        old_alk,old_dic=self.alk,self.dic
        dalk=self._alk_before_nit(f)-f['alcalinidade_demanda_kg_CaCO3']
        # Assimilação de C estrutural pela alga, CO2 da respiração efetiva e
        # da desnitrificação. DIC não pretende fechar o C total do ecossistema.
        c_assim=C_PER_N_ALGAE*(f['n_assimilado_tan_kg']+f['n_assimilado_no3_kg'])
        aerobic_total=(p.fish_respiration_rq*f['respiracao_peixes_kg']+f['respiracao_agua_kg']+
                       f['demanda_sedimento_kg']+f['oxidacao_residuos_kg']+aerobic+algresp)
        c_resp=(aerobic_total+self._cod_denit)/O2_PER_C
        self.alk+=dalk
        self.dic+=c_resp-c_assim
        if self.dic < -1e-9:
            raise ArithmeticError('DIC negativo')
        # Renovação homogênea. Troca gasosa CO2 usa k de O2 como proxy,
        # concentração de CO2 atmosférico e fração livre congelada no passo.
        mix=-math.expm1(-rates.flow_k*h)
        alk_mix=(p.alkalinity_inlet_mg_CaCO3_L*self.scale-self.alk)*mix
        dic_mix=(self._inlet_dic_kg()-self.dic)*mix
        self.alk+=alk_mix;self.dic+=dic_mix
        tan=f['tan_mg_N_L']
        dic_gas=self._gas_exchange(rates,aerators,h,tan)
        self.dic+=dic_gas
        end_temp=self._end_temperature()
        self.ph=self._solve_ph(self.alk/self.scale,self.dic/self.scale,end_temp,tan)
        nh3n=tan*nh3_fraction(end_temp,self.ph)
        return dict(ph_fim=self.ph,alcalinidade_mg_CaCO3_L=self.alk/self.scale,
                    dic_mg_C_L=self.dic/self.scale,co2_livre_mg_L=self.dic/self.scale*self._carbonate_fractions(self.ph,end_temp)[0]*44/12,
                    nh3_mg_N_L=nh3n,nh4_mg_N_L=tan-nh3n,nh3_mg_L=nh3n*17/14,nh4_mg_L=(tan-nh3n)*18/14,
                    alerta_nh3=nh3n*17/14>p.alert_nh3_mg_L,
                    respiracao_algas_kg=algresp,oxidacao_sedimento_reativo_kg=aerobic,
                    cod_sedimento_kg=self.cod,cod_sedimento_denit_kg=self._cod_denit,
                    carbono_assimilado_kg=c_assim,carbono_respirado_kg=c_resp,carbono_troca_agua_kg=dic_mix,
                    carbono_troca_gas_kg=dic_gas,alcalinidade_reacao_kg=dalk,alcalinidade_troca_agua_kg=alk_mix,
                    residuo_cod_sedimento_kg=cod_res,
                    residuo_dic_kg=self.dic-old_dic-c_resp+c_assim-dic_mix-dic_gas,
                    residuo_alcalinidade_kg=self.alk-old_alk-dalk-alk_mix)
