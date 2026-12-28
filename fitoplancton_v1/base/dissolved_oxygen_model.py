"""Modelo de OD homogêneo do tanque Fish; simulação, NÃO controlador de campo.

Usa somente CSV térmico de referência. Crescimento/ração provisórios utilizam
funções já existentes em tilapia_growth_model_v2.py. Equações e proveniência:
docs/oxigenio.md. Todos os fluxos internos de O2 em kg/h.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

import numpy as np
import pandas as pd

from tilapia_growth_model_v2 import (
    ModelConfig, feed_rate, fcr_value, temperature_feed_factor,
    temperature_corrected_fcr, density_factor,
)

ROOT = Path(__file__).resolve().parent
VALIDATION = "NAO VALIDADO — SIMULACAO"


@dataclass(frozen=True)
class Config:
    # Geometria e lote confirmados pelo usuário.
    length_m: float = 150.0
    width_m: float = 16.0
    depth_m: float = 2.0
    daily_exchange_fraction: float = 0.10
    fish_count: int = 72_000
    initial_weight_g: float = 30.0
    target_weight_g: float = 1000.0
    aerators: int = 26
    aerator_cv: float = 2.0
    # Literatura / aproximações explícitas, NÃO especificação Trevisan.
    sae_kg_o2_kwh: float = 2.2
    motor_efficiency: float = 0.85
    aeration_alpha: float = 0.94
    altitude_m: float = 333.0
    inlet_saturation_fraction: float = 0.8
    initial_do_mg_L: float = 6.0
    # Hipóteses calibráveis: produção e respiração de fundo.
    photo_max_mg_L_h: float = 0.65
    light_half_saturation_w_m2: float = 100.0
    solar_multiplier: float = 1.0
    respiration_water_mg_L_h_25: float = 0.06
    sediment_g_m2_day_25: float = 1.5
    respiration_q10: float = 1.8
    feed_waste_o2_kg_per_kg: float = 0.20
    waste_decay_per_day_25: float = 0.35
    initial_waste_kg_o2: float = 0.0
    fish_respiration_multiplier: float = 1.0
    wind_multiplier: float = 1.0
    # Estratégia experimental; não é recomendação de automação real.
    target_do_mg_L: float = 5.0
    warning_do_mg_L: float = 5.0
    critical_do_mg_L: float = 3.0
    hysteresis_mg_L: float = 0.15
    forecast_hours: float = 0.5
    step_minutes: int = 15
    feeding_hours: tuple[int, ...] = (8, 13, 18)
    limit_feed_low_do: bool = False
    fixed_biomass: bool = False  # cenário de estresse, não projeção de crescimento
    # Calendário sintético: posição no ciclo térmico de 365 dias.
    start_day: int = 0
    max_days: int = 730
    outage_start_day: float = -1.0
    outage_duration_hours: float = 0.0
    outage_units: int = 0

    @property
    def area_m2(self) -> float:
        return self.length_m * self.width_m

    @property
    def volume_m3(self) -> float:
        return self.area_m2 * self.depth_m

    @property
    def flow_m3_h(self) -> float:
        return self.volume_m3 * self.daily_exchange_fraction / 24

    @property
    def shaft_kw(self) -> float:
        return self.aerator_cv * 0.73549875

    @property
    def estimated_input_kw(self) -> float:
        return self.shaft_kw / self.motor_efficiency

    @property
    def nominal_sotr_kg_h(self) -> float:
        # Provisório: SAE de literatura aplicado à potência nominal de eixo,
        # proxy conservador; substituir por ensaio/ficha do equipamento.
        return self.sae_kg_o2_kwh * self.shaft_kw

    def validate(self) -> None:
        for f in fields(self):
            v = getattr(self, f.name)
            if isinstance(v, (int, float)) and not math.isfinite(v):
                raise ValueError(f"{f.name} deve ser finito")
        if (self.length_m, self.width_m, self.depth_m, self.daily_exchange_fraction) != (150.0, 16.0, 2.0, 0.10):
            raise ValueError("Geometria/renovação fixas para manter coerência com o modelo térmico validado.")
        if self.step_minutes not in (5, 10, 15, 20, 30, 60):
            raise ValueError("Passo deve dividir uma hora: 5, 10, 15, 20, 30 ou 60 min.")
        for k in ("fish_count", "aerators", "outage_units", "max_days", "start_day", "step_minutes"):
            if not isinstance(getattr(self, k), int) or isinstance(getattr(self, k), bool):
                raise ValueError(f"{k} deve ser inteiro")
        if not (0 <= self.aerators <= 28 and 0 <= self.outage_units <= self.aerators):
            raise ValueError("Disponibilidade de equipamentos deve estar entre 0 e 28 (cenário autorizado).")
        if not (0 < self.fish_count <= 72_000 and 0 < self.initial_weight_g <= self.target_weight_g <= 1000 and (self.fixed_biomass or self.initial_weight_g < self.target_weight_g)):
            raise ValueError("Lote/pesos fora do intervalo de cenário aprovado.")
        if not (0 <= self.start_day < 365 and 1 <= self.max_days <= 1500):
            raise ValueError("start_day deve ser 0–364; max_days entre 1 e 1500.")
        if not (0 < self.motor_efficiency <= 1 and 0 < self.sae_kg_o2_kwh and 0 < self.aeration_alpha <= 2):
            raise ValueError("Parâmetros de transferência/potência inválidos.")
        if not (0 <= self.altitude_m <= 4500 and 0 <= self.inlet_saturation_fraction <= 2):
            raise ValueError("Altitude ou saturação de entrada inválida.")
        if not (0 < self.critical_do_mg_L <= self.warning_do_mg_L <= self.target_do_mg_L and self.forecast_hours > 0):
            raise ValueError("Limites de OD ou horizonte inválidos.")
        if not self.feeding_hours or sorted(set(self.feeding_hours)) != list(self.feeding_hours) or any(
            not isinstance(h, int) or not 0 <= h < 24 for h in self.feeding_hours
        ):
            raise ValueError("Horários de alimentação: inteiros únicos, crescentes, 0–23.")
        for k in ("aerator_cv", "initial_do_mg_L", "photo_max_mg_L_h", "solar_multiplier",
                  "respiration_water_mg_L_h_25", "sediment_g_m2_day_25",
                  "feed_waste_o2_kg_per_kg", "waste_decay_per_day_25",
                  "initial_waste_kg_o2", "fish_respiration_multiplier", "wind_multiplier",
                  "hysteresis_mg_L", "outage_duration_hours"):
            if getattr(self, k) < 0:
                raise ValueError(f"{k} não pode ser negativo.")
        if self.aerator_cv <= 0 or self.light_half_saturation_w_m2 <= 0 or self.respiration_q10 <= 0:
            raise ValueError("Potência, meia-saturação luminosa e Q10 devem ser positivos.")


def saturation_mg_L(temp_C: float, altitude_m: float) -> float:
    """Benson & Krause: água doce; correção de pressão de vapor e atmosfera padrão."""
    if not 0 <= temp_C <= 40:
        raise ValueError(f"Temperatura fora do domínio 0–40°C: {temp_C}")
    t = temp_C + 273.15
    c0 = math.exp(-139.34411 + 1.575701e5/t - 6.642308e7/t**2
                  + 1.243800e10/t**3 - 8.621949e11/t**4)
    pressure_atm = (1 - 2.25577e-5 * altitude_m)**5.25588
    # Aproximação USGS para vapor de água (mmHg); termo não ideal omitido.
    vapor_atm = 10**(8.10765 - 1750.286/(235 + temp_C)) / 760
    return c0 * (pressure_atm - vapor_atm) / (1 - vapor_atm)


# Kim & Cho (1999): mg O2/(kg peixe h), normoxia, 4/40/120/400 g e 20/25/30°C.
# Interpolação log-log em massa e log-linear em temperatura; extrapolação
# explícita até 1000 g e Tmax do CSV, não medição de peixes adultos locais.
_RESP_W = np.log(np.array([4., 40., 120., 400.]))
_RESP_T = np.array([20., 25., 30.])
_RESP_LOG = np.log(np.array([
    [318.8, 214.9, 84.1, 69.4],
    [435.2, 345.9, 151.5, 115.9],
    [611.1, 538.4, 320.8, 236.0],
]))


def linear_extrap(x: float, xs: np.ndarray, ys: np.ndarray) -> float:
    i = max(0, min(len(xs)-2, int(np.searchsorted(xs, x, side="right")-1)))
    return float(ys[i] + (x-xs[i])*(ys[i+1]-ys[i])/(xs[i+1]-xs[i]))


def fish_respiration_mg_kg_h(weight_g: float, temp_C: float) -> float:
    if weight_g <= 0:
        raise ValueError("Peso precisa ser positivo.")
    logs = np.array([linear_extrap(math.log(weight_g), _RESP_W, row) for row in _RESP_LOG])
    return math.exp(linear_extrap(temp_C, _RESP_T, logs))


def natural_k_h(wind_m_s: float, depth_m: float, temp_C: float) -> float:
    """Cole & Caraco (1998) k600 cm/h; Sc O2 água doce (EPA WQEM, 2023)."""
    sc = 1800.6 - 120.1*temp_C + 3.7818*temp_C**2 - 0.047608*temp_C**3
    velocity_m_h = (2.07 + 0.215*max(0., wind_m_s)**1.7) / 100
    return velocity_m_h * (sc/600)**(-0.5) / depth_m


def mechanical_k_h(config: Config, temperature_C: float) -> float:
    # Boyd (1998): OTR = SOTR * alpha * 1.024^(T-20) * (Cs-C)/9.09.
    return (config.nominal_sotr_kg_h * config.aeration_alpha
            * 1.024**(temperature_C-20) / 9.09 * 1000/config.volume_m3)


@dataclass(frozen=True)
class Rates:
    saturation: float
    inlet_do: float
    natural_k: float
    mechanical_k_unit: float
    flow_k: float
    production_kg_h: float
    fish_demand_kg_h: float
    water_demand_kg_h: float
    sediment_demand_kg_h: float
    waste_demand_kg_h: float
    nitrification_kg_h: float = 0.0  # extensão opcional; V1.1 intacta sem N
    algal_respiration_kg_h: float = 0.0
    sediment_reactive_kg_h: float = 0.0


def affine_step(c0: float, a: float, k: float, h: float) -> tuple[float, float]:
    """Solução exata de dC/dt=a-k*C; retorna C final e integral C*hora."""
    if k < 1e-12:
        return c0 + a*h, c0*h + 0.5*a*h*h
    d = -math.expm1(-k*h)
    equilibrium = a/k
    return c0+(equilibrium-c0)*d, equilibrium*h+(c0-equilibrium)*d/k


def coefficients(r: Rates, n: int, v: float) -> tuple[float, float, float]:
    demand = r.fish_demand_kg_h + r.water_demand_kg_h + r.sediment_demand_kg_h + r.waste_demand_kg_h
    if r.nitrification_kg_h:
        demand += r.nitrification_kg_h
    if r.algal_respiration_kg_h or r.sediment_reactive_kg_h:
        demand += r.algal_respiration_kg_h + r.sediment_reactive_kg_h
    kg_to_conc = 1000/v
    k = r.natural_k + n*r.mechanical_k_unit + r.flow_k
    a = ((r.production_kg_h-demand)*kg_to_conc
         + (r.natural_k+n*r.mechanical_k_unit)*r.saturation + r.flow_k*r.inlet_do)
    return a, k, demand


def choose_aerators(config: Config, r: Rates, c: float, prev: int, available: int) -> int:
    """Menor número inteiro com projeção de OD >= meta; histerese ao desligar."""
    h = max(config.step_minutes/60, config.forecast_hours)
    def predicted(n: int) -> float:
        a, k, _ = coefficients(r, n, config.volume_m3)
        return affine_step(c, a, k, h)[0]
    prev = min(prev, available)
    target = config.target_do_mg_L
    needed = next((n for n in range(available+1) if predicted(n) >= target), available)
    if needed >= prev:
        return needed
    # Só reduzir quando o número menor também sustentar a margem.
    return next((n for n in range(needed, prev) if predicted(n) >= target+config.hysteresis_mg_L), prev)


def integrate_oxygen(c0: float, r: Rates, n: int, v: float, h: float) -> dict[str, float]:
    """Balanço exato em cada passo com limitação física em OD=0.

    Não há corte artificial em saturação. Na anóxia, demanda não atendida
    é registrada, e sumidouros são proporcionalmente reduzidos. O balanço
    conserva massa; o déficit NÃO significa mortalidade ou segurança.
    """
    a, k, demand = coefficients(r, n, v)
    c1, c_integral = affine_step(c0, a, k, h)
    if c1 < 0:
        # Instante em que solução não limitada alcança zero.
        if c0 <= 0:
            hit = 0.
        elif k < 1e-12:
            hit = min(h, -c0/a)
        else:
            eq = a/k
            hit = min(h, max(0., -math.log((-eq)/(c0-eq))/k))
        _, c_integral = affine_step(c0, a, k, hit)
        c1 = 0.
    c_integral = max(0., c_integral)
    kg_per_mg_L = v/1000
    natural = r.natural_k * (r.saturation*h-c_integral) * kg_per_mg_L
    mechanical = n*r.mechanical_k_unit * (r.saturation*h-c_integral) * kg_per_mg_L
    water = r.flow_k * (r.inlet_do*h-c_integral) * kg_per_mg_L
    production = r.production_kg_h*h
    delta = (c1-c0)*kg_per_mg_L
    total_consumed = min(demand*h, max(0., production+natural+mechanical+water-delta))
    frac = total_consumed/(demand*h) if demand > 0 else 1.
    sinks = {
        "respiracao_peixes_kg": r.fish_demand_kg_h*h*frac,
        "respiracao_agua_kg": r.water_demand_kg_h*h*frac,
        "demanda_sedimento_kg": r.sediment_demand_kg_h*h*frac,
        "oxidacao_residuos_kg": r.waste_demand_kg_h*h*frac,
    }
    if r.nitrification_kg_h:
        sinks['nitrificacao_o2_kg'] = r.nitrification_kg_h*h*frac
    if r.algal_respiration_kg_h:
        sinks['respiracao_algas_kg'] = r.algal_respiration_kg_h*h*frac
    if r.sediment_reactive_kg_h:
        sinks['oxidacao_sedimento_reativo_kg'] = r.sediment_reactive_kg_h*h*frac
    residual = delta - (production+natural+mechanical+water-sum(sinks.values()))
    return dict(od_mg_L=c1, od_min_intervalo_mg_L=min(c0,c1),
                od_max_intervalo_mg_L=max(c0,c1),
                reaeracao_kg=natural, aeracao_mecanica_kg=mechanical,
                troca_agua_kg=water, fotossintese_kg=production, **sinks,
                demanda_potencial_kg=demand*h,
                deficit_oxigenio_kg=(max(0., demand*h-total_consumed) if c1 == 0. else 0.),
                residuo_balanco_kg=residual)


def load_thermal(path: Path) -> pd.DataFrame:
    """Lê a saída horária existente. Sem recalcular ou alterar o modelo térmico."""
    df = pd.read_csv(path, sep=";", decimal=",")
    cols = ["data", "T_media_C", "T_corrego_C", "radiacao_W_m2", "vento_m_s"]
    if not set(cols).issubset(df.columns):
        raise ValueError(f"CSV térmico deve conter {cols}.")
    df = df[cols].copy()
    df["data"] = pd.to_datetime(df["data"], errors="raise")
    if len(df) != 8760 or not df.data.diff().dropna().eq(pd.Timedelta(hours=1)).all():
        raise ValueError("Esperado um ciclo estabilizado com 8760 horas consecutivas.")
    if not np.isfinite(df[cols[1:]].to_numpy(dtype=float)).all():
        raise ValueError("Entradas térmicas não finitas.")
    if (df[["radiacao_W_m2","vento_m_s"]] < 0).any().any():
        raise ValueError("Radiação/vento negativos.")
    return df


def thermal_at(values: np.ndarray, hour: float) -> np.ndarray:
    """Interpolação temporal linear, ciclo fixo de 365 dias, sem alterar CSV."""
    base = int(math.floor(hour)) % len(values)
    f = hour-math.floor(hour)
    return values[base]*(1-f)+values[(base+1)%len(values)]*f


def simulate(thermal: pd.DataFrame, config: Config, *, nitrogen=None, coupled=True) -> tuple[pd.DataFrame, pd.DataFrame]:
    config.validate()
    if nitrogen is not None:
        nitrogen.check_oxygen_config(config, coupled)
    h = config.step_minutes/60
    n_step_day = 1440//config.step_minutes
    v = config.volume_m3
    thermal_values = thermal[["T_media_C","T_corrego_C","radiacao_W_m2","vento_m_s"]].to_numpy(dtype=float)
    start = thermal.data.iloc[0] + pd.Timedelta(days=config.start_day)
    weight = config.initial_weight_g
    c = config.initial_do_mg_L
    pool = config.initial_waste_kg_o2
    prev = 0
    rows = []
    day_rows = []
    growth_cfg = ModelConfig(initial_fish=config.fish_count, initial_weight_g=config.initial_weight_g,
                             target_weight_g=config.target_weight_g, tank_volume_m3=v)
    for day in range(config.max_days):
        cycle_day = (config.start_day+day)%365
        daily_temp = float(thermal_values[cycle_day*24:(cycle_day+1)*24, 0].mean())
        biomass = config.fish_count*weight/1000
        # Projeção homogênea: funções da V2.1 existentes e FCR térmico.
        # Sem mortalidade ou estresse de outras variáveis nesta etapa.
        feed_fraction_base = feed_rate(weight,growth_cfg)
        temp_factor = temperature_feed_factor(daily_temp)
        daily_feed_reference = biomass*feed_fraction_base*temp_factor
        daily_feed = daily_feed_reference
        fcr = float(temperature_corrected_fcr(fcr_value(weight,growth_cfg), daily_temp))
        # Não oferecer ração além da necessária para atingir o peso alvo nesta
        # projeção idealizada; crescimento diário limitado ao alvo.
        density = density_factor(biomass, growth_cfg)
        if not config.fixed_biomass:
            daily_feed = min(daily_feed, (config.target_weight_g-weight)*config.fish_count/1000*fcr/density)
        feed_event = daily_feed/len(config.feeding_hours)
        feed_given = 0.
        for j in range(n_step_day):
            elapsed_h = day*24+j*h
            timestamp = start + pd.Timedelta(minutes=(day*n_step_day+j)*config.step_minutes)
            # CSV representa valores horários; entradas interpoladas no começo
            # do passo, de forma que os instantes horários coincidam com CSV.
            temp, inlet_t, solar_raw, wind = thermal_at(thermal_values, config.start_day*24+elapsed_h)
            solar = solar_raw*config.solar_multiplier
            wind *= config.wind_multiplier
            q10_factor = config.respiration_q10**((temp-25)/10)
            cs = saturation_mg_L(temp, config.altitude_m)
            cin = saturation_mg_L(inlet_t, config.altitude_m)*config.inlet_saturation_fraction
            # Ração prevista em pulsos (horários do simulador existente).
            planned = feed_event if j*config.step_minutes in [x*60 for x in config.feeding_hours] else 0.
            supplied = planned if not config.limit_feed_low_do or c >= config.warning_do_mg_L else 0.
            feed_given += supplied
            pool += supplied*config.feed_waste_o2_kg_per_kg
            decay = config.waste_decay_per_day_25*q10_factor/24
            waste_potential = pool*(-math.expm1(-decay*h))/h
            photo = config.photo_max_mg_L_h * solar/(solar+config.light_half_saturation_w_m2)
            fish = biomass*fish_respiration_mg_kg_h(weight,temp)*config.fish_respiration_multiplier/1e6
            r = Rates(cs, cin, natural_k_h(wind,config.depth_m,temp),
                      mechanical_k_h(config,temp), config.flow_m3_h/v,
                      photo*v/1000, fish, config.respiration_water_mg_L_h_25*q10_factor*v/1000,
                      config.sediment_g_m2_day_25*q10_factor*config.area_m2/24000, waste_potential)
            if nitrogen is not None:
                # A retenção de N é distribuída por evento da ração. A soma
                # coincide com o ganho diário V1.1 (sem mortalidade).
                gain = 0. if config.fixed_biomass else supplied/fcr*density
                # Somente os módulos novos utilizam T do córrego/fim do passo.
                end_temp = thermal_at(thermal_values, config.start_day*24+elapsed_h+h)[0]
                nitrogen.set_water_context(inlet_t, end_temp, config.altitude_m)
                potential = nitrogen.prepare(supplied, gain, weight, temp, c, solar, h)
                if coupled:
                    r = nitrogen._oxygen_rates(replace(r, nitrification_kg_h=potential/h),h)
            outage = (config.outage_start_day >= 0 and
                      config.outage_start_day*24 <= elapsed_h <
                      config.outage_start_day*24+config.outage_duration_hours)
            available = config.aerators-config.outage_units if outage else config.aerators
            n = choose_aerators(config,r,c,prev,available)
            result = integrate_oxygen(c,r,n,v,h)
            if nitrogen is not None:
                # O N oxidado é limitado pela fração efetivamente atendida de
                # O2, não somente pela demanda potencial. Diagnóstico isolado
                # não altera OD nem escolhe aeradores adicionais.
                actual = result.get("nitrificacao_o2_kg", 0.) if coupled else potential
                result.update(nitrogen.finish(actual, coupled))
                if coupled:
                    result.update(nitrogen._finish_environment(result,r,n,h))
            c_before = c
            c = result["od_mg_L"]
            pool = max(0.,pool-result["oxidacao_residuos_kg"])
            a,k,_ = coefficients(r,available,v)
            all_available_forecast = affine_step(c_before,a,k,config.forecast_hours)[0]
            prev = n
            rows.append(dict(data_inicio=timestamp, data_fim=timestamp+pd.Timedelta(hours=h),
                             dia_cultivo=day+1, dia_termico=cycle_day,
                             temperatura_C=temp, temperatura_corrego_C=inlet_t,
                             radiacao_W_m2=solar, vento_m_s=wind, peso_g=weight,
                             biomassa_kg=biomass, racao_prevista_kg=planned, racao_kg=supplied,
                             od_inicio_mg_L=c_before, od_saturacao_mg_L=cs, od_entrada_mg_L=cin,
                             aeradores_ligados=n, aeradores_disponiveis=available,
                             aerador_horas=n*h, energia_estimada_kWh=n*config.estimated_input_kw*h,
                             carga_residual_kg_o2=pool,
                             alerta_od=result["od_min_intervalo_mg_L"]<config.warning_do_mg_L,
                             critico_od=result["od_min_intervalo_mg_L"]<config.critical_do_mg_L,
                             capacidade_insuficiente=all_available_forecast<config.target_do_mg_L,
                             extrapolacao_respiracao=(weight<4 or weight>400 or temp<20 or temp>30),
                             **result))
        # Crescimento diário provisório: consumo fornecido/FCR, sem mortalidade.
        new_weight = weight if config.fixed_biomass else min(config.target_weight_g, weight+feed_given/fcr*density*1000/config.fish_count)
        day_rows.append(dict(dia_cultivo=day+1, data=start+pd.Timedelta(days=day),
                             temperatura_media_C=daily_temp, peso_inicio_g=weight, peso_fim_g=new_weight,
                             biomassa_inicio_kg=biomass, biomassa_fim_kg=new_weight*config.fish_count/1000,
                             taxa_racao_base_pct=100*feed_fraction_base,
                             fator_termico_racao=temp_factor,
                             racao_referencia_kg_dia=daily_feed_reference,
                             racao_prevista_kg=daily_feed, racao_fornecida_kg=feed_given,
                             ajuste_abate_kg=max(0.,daily_feed_reference-daily_feed),
                             FCR_provisorio=fcr))
        weight = new_weight
        if not config.fixed_biomass and weight >= config.target_weight_g-1e-8:
            break
    df = pd.DataFrame(rows)
    daily = pd.DataFrame(day_rows)
    agg = df.groupby("dia_cultivo").agg(
        od_min_mg_L=("od_min_intervalo_mg_L","min"), od_max_mg_L=("od_max_intervalo_mg_L","max"),
        od_media_mg_L=("od_mg_L","mean"), aeradores_max=("aeradores_ligados","max"),
        aerador_horas=("aerador_horas","sum"), energia_estimada_kWh=("energia_estimada_kWh","sum"),
        deficit_oxigenio_kg=("deficit_oxigenio_kg","sum"),
        horas_alerta=("alerta_od","sum"), horas_criticas=("critico_od","sum"),
        horas_capacidade_insuficiente=("capacidade_insuficiente","sum"),
    ).reset_index()
    for col in ("horas_alerta","horas_criticas","horas_capacidade_insuficiente"):
        agg[col] *= h
    df["periodo"] = np.where(df.radiacao_W_m2 > 0, "luz", "sem_luz")
    daily = daily.merge(agg,on="dia_cultivo")
    split = df.groupby(["dia_cultivo","periodo"]).aerador_horas.sum().unstack(fill_value=0)
    daily["aerador_horas_luz"] = daily.dia_cultivo.map(split.get("luz",pd.Series(dtype=float))).fillna(0)
    daily["aerador_horas_sem_luz"] = daily.dia_cultivo.map(split.get("sem_luz",pd.Series(dtype=float))).fillna(0)
    return df, daily


def schedule(df: pd.DataFrame) -> pd.DataFrame:
    """Agrupa passos consecutivos com o mesmo número de aeradores."""
    change = (df.aeradores_ligados.ne(df.aeradores_ligados.shift()) |
              df.aeradores_disponiveis.ne(df.aeradores_disponiveis.shift())).cumsum()
    res = df.groupby(change).agg(inicio=("data_inicio","first"), fim=("data_fim","last"),
        aeradores_ligados=("aeradores_ligados","first"),
        aeradores_disponiveis=("aeradores_disponiveis","first"),
        aerador_horas=("aerador_horas","sum"), energia_estimada_kWh=("energia_estimada_kWh","sum"),
        od_min_mg_L=("od_min_intervalo_mg_L","min"), deficit_oxigenio_kg=("deficit_oxigenio_kg","sum"))
    res["duracao_h"] = (res.fim-res.inicio).dt.total_seconds()/3600
    return res.reset_index(drop=True)


def summarize(df: pd.DataFrame, daily: pd.DataFrame, cfg: Config) -> dict:
    by_light = df.groupby("periodo").agg(aerador_horas=("aerador_horas","sum"),
                                         intervalos=("aeradores_ligados","size"))
    return dict(status=VALIDATION, dias=len(daily), peso_final_g=float(daily.peso_fim_g.iloc[-1]),
                biomassa_final_kg=float(daily.biomassa_fim_kg.iloc[-1]),
                alvo_atingido=bool(daily.peso_fim_g.iloc[-1]>=cfg.target_weight_g-1e-8),
                racao_total_kg=float(df.racao_kg.sum()),
                od_min_mg_L=float(df.od_min_intervalo_mg_L.min()),
                od_max_mg_L=float(df.od_max_intervalo_mg_L.max()),
                aeradores_max=int(df.aeradores_ligados.max()),
                aerador_horas=float(df.aerador_horas.sum()),
                energia_estimada_kWh=float(df.energia_estimada_kWh.sum()),
                horas_od_alerta=float(df.alerta_od.sum()*cfg.step_minutes/60),
                horas_od_critico=float(df.critico_od.sum()*cfg.step_minutes/60),
                horas_capacidade_insuficiente=float(df.capacidade_insuficiente.sum()*cfg.step_minutes/60),
                deficit_oxigenio_kg=float(df.deficit_oxigenio_kg.sum()),
                residuo_balanco_max_kg=float(df.residuo_balanco_kg.abs().max()),
                residuo_balanco_acumulado_kg=float(df.residuo_balanco_kg.sum()),
                media_aeradores_por_periodo={str(k):float(x.aerador_horas/(x.intervalos*cfg.step_minutes/60))
                                              for k,x in by_light.iterrows()},
                nominal_sotr_kg_h_por_aerador=cfg.nominal_sotr_kg_h,
                potencia_eixo_total_kW=cfg.shaft_kw*cfg.aerators,
                potencia_eletrica_estimada_total_kW=cfg.estimated_input_kw*cfg.aerators)


def export_plots(df: pd.DataFrame, daily: pd.DataFrame, cfg: Config, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.style.use("seaborn-v0_8-whitegrid")
    plt.rcParams.update({"font.size":10, "axes.spines.top":False, "axes.spines.right":False})
    colors = {"blue":"#1864ab","green":"#2d8a53","orange":"#db7c21","red":"#c9343f",
              "temperature":"#8549a6"}

    def plot_daily_temperature(axis, *, feeding_reference=False):
        """Mesma entrada térmica média diária utilizada no crescimento."""
        axis.plot(d,daily.temperatura_media_C,color=colors["temperature"],lw=1.8,
                  label="Temperatura média diária da água")
        if feeding_reference:
            axis.axhline(29.0,color=colors["temperature"],ls=":",lw=1.2,alpha=.7,
                         label="29 °C (ótimo da equação de ração)")
        axis.set_ylabel("Água (°C)")
        axis.legend(loc="upper center",ncol=2,fontsize=9,framealpha=1)

    d = daily.dia_cultivo
    fig,ax = plt.subplots(4,1,figsize=(11,11),sharex=True,layout="constrained",
                          gridspec_kw={"height_ratios":[1,1.35,1.1,1.1]})
    plot_daily_temperature(ax[0],feeding_reference=True)
    # Os três painéis de resposta continuam usando os mesmos resultados.
    ax = ax[1:]
    ax[0].plot(d,daily.biomassa_fim_kg/1000,color=colors["green"],label="Biomassa")
    right=ax[0].twinx()
    # A taxa de um dia completo é contínua; o corte de abate não é parte
    # dessa curva. A ração fornecida permanece no CSV e no balanço de OD.
    right.plot(d,daily.racao_referencia_kg_dia,color=colors["orange"],alpha=.9,
               label="Ração de referência (dia completo)")
    if (daily.racao_prevista_kg-daily.racao_fornecida_kg>1e-8).any():
        right.plot(d,daily.racao_fornecida_kg,color=colors["red"],ls="--",
                   alpha=.8,label="Ração fornecida")
    last=daily.iloc[-1]
    if last.ajuste_abate_kg>1e-8:
        right.plot(last.dia_cultivo,last.racao_fornecida_kg,marker="o",ms=6,
                   color=colors["red"],ls="None",label="Fornecida no dia de abate")
    ax[0].set_ylabel("Biomassa (t)");right.set_ylabel("Ração (kg/dia)")
    lines=ax[0].lines+right.lines
    ax[0].legend(lines,[l.get_label() for l in lines],loc="upper left")
    ax[1].fill_between(d,daily.od_min_mg_L,daily.od_max_mg_L,color=colors["blue"],alpha=.14,label="Faixa diária")
    ax[1].plot(d,daily.od_min_mg_L,color=colors["blue"],label="Mínimo diário")
    ax[1].axhline(cfg.target_do_mg_L,color=colors["orange"],ls="--",label="Meta de controle")
    ax[1].axhline(cfg.critical_do_mg_L,color=colors["red"],ls=":",label="Crítico")
    ax[1].set_ylabel("OD (mg/L)");ax[1].legend(loc="upper left",ncol=2)
    ax[2].plot(d,daily.aeradores_max,color=colors["blue"],label="Máximo no dia")
    ax[2].plot(d,daily.aerador_horas/24,color=colors["green"],label="Média no dia")
    ax[2].axhline(cfg.aerators,color=colors["orange"],ls="--",label="Instalados")
    ax[2].set_ylabel("Aeradores (un.)");ax[2].set_xlabel("Dia de cultivo");ax[2].set_ylim(bottom=0)
    ax[2].legend(loc="upper left",ncol=3)
    fig.suptitle("Ciclo de cultivo | OD, biomassa e aeração — NÃO VALIDADO",fontweight="bold")
    fig.savefig(out/"01_ciclo_oxigenio.png",dpi=150);plt.close(fig)

    # Três dias completos: inicial, meio do lote e último.
    days=sorted(set([1, int(daily.dia_cultivo.iloc[len(daily)//2]), int(daily.dia_cultivo.iloc[-1])]))
    fig,axes=plt.subplots(2*len(days),1,figsize=(11,4.7*len(days)),
                          layout="constrained",sharex=True,squeeze=False,
                          gridspec_kw={"height_ratios":[2.3,1]*len(days)})
    for idx_day,day in enumerate(days):
        ax,ax_temp=axes[2*idx_day:2*idx_day+2,0]
        sub=df[df.dia_cultivo==day]
        t=np.arange(len(sub)+1)*cfg.step_minutes/60
        ax.plot(t,np.r_[sub.od_inicio_mg_L.iloc[0],sub.od_mg_L],color=colors["blue"],label="OD")
        ax.plot(t,np.r_[sub.od_saturacao_mg_L,sub.od_saturacao_mg_L.iloc[-1]],color="#768899",ls=":",label="Saturação")
        ax.axhline(cfg.target_do_mg_L,color=colors["orange"],ls="--",label="Meta")
        ax2=ax.twinx()
        ax2.step(t,np.r_[sub.aeradores_ligados,sub.aeradores_ligados.iloc[-1]],where="post",color=colors["green"],label="Aeradores")
        ax2.set_ylim(0,max(1,cfg.aerators)*1.05);ax2.set_ylabel("Aeradores (un.)")
        for idx, row in enumerate(sub.itertuples()):
            if row.radiacao_W_m2<=0:
                for panel in (ax,ax_temp):
                    panel.axvspan(t[idx],t[idx+1],color="#26364a",alpha=.035,lw=0)
        ax.set_xlim(0,24);ax.set_xticks(np.arange(0,25,3));ax.set_ylabel("OD (mg/L)")
        ax.set_title(f"Dia {day} | biomassa {sub.biomassa_kg.iloc[0]/1000:.1f} t | {sub.racao_kg.sum():.0f} kg ração",loc="left")
        handles=ax.lines+ax2.lines;ax.legend(handles,[l.get_label() for l in handles],ncol=4,loc="upper left",fontsize=8)
        # Temperatura em cada início de passo, o mesmo instante usado por OD.
        ax_temp.step(t,np.r_[sub.temperatura_C,sub.temperatura_C.iloc[-1]],
                     where="post",color=colors["temperature"],lw=1.6,
                     label="Temperatura da água")
        ax_temp.set_ylabel("Água (°C)")
        ax_temp.set_xlim(0,24)
        ax_temp.set_xticks(np.arange(0,25,3))
        ax_temp.legend(loc="upper left",fontsize=8)
        ax_temp.tick_params(axis="x",labelbottom=True)
    axes[-1,0].set_xlabel("Hora do dia (ciclo térmico sintético)")
    fig.suptitle("Operação diurna e noturna — simulação não validada",fontweight="bold")
    fig.savefig(out/"02_perfis_diarios.png",dpi=150);plt.close(fig)

    fig,ax=plt.subplots(3,1,figsize=(11,9),sharex=True,layout="constrained")
    plot_daily_temperature(ax[0])
    ax=ax[1:]
    ax[0].stackplot(d,daily.aerador_horas_luz,daily.aerador_horas_sem_luz,
                   labels=["Com radiação solar","Sem radiação solar"],colors=["#f7bd61","#345b87"],alpha=.9)
    ax[0].set_ylabel("Aerador-horas/dia");ax[0].legend(loc="upper left")
    ax[1].plot(d,daily.energia_estimada_kWh,color=colors["blue"])
    ax[1].set_ylabel("Energia estimada (kWh/dia)");ax[1].set_xlabel("Dia de cultivo")
    fig.suptitle("Tempo de funcionamento e energia — simulação não validada",fontweight="bold")
    fig.savefig(out/"03_aeracao_energia.png",dpi=150);plt.close(fig)

    # Fluxos assinados por dia; troca atmosférica pode remover O2.
    fluxes=["fotossintese_kg","reaeracao_kg","aeracao_mecanica_kg","troca_agua_kg",
            "respiracao_peixes_kg","respiracao_agua_kg","demanda_sedimento_kg","oxidacao_residuos_kg"]
    f=df.groupby("dia_cultivo")[fluxes].sum()
    fig,ax=plt.subplots(3,1,figsize=(11,10),sharex=True,layout="constrained")
    plot_daily_temperature(ax[0])
    ax=ax[1:]
    labels=["Fotossíntese","Reaeração natural","Aeradores","Troca d'água","Peixes","Coluna d'água","Sedimento","Resíduos de ração"]
    for i,(col,label) in enumerate(zip(fluxes,labels)):
        axis=ax[0 if i<4 else 1];axis.plot(f.index,f[col],label=label)
    ax[0].axhline(0,color="gray",lw=.8);ax[0].set_ylabel("Entradas líquidas (kg O₂/dia)")
    ax[1].set_ylabel("Consumos (kg O₂/dia)");ax[1].set_xlabel("Dia de cultivo")
    for axis in ax: axis.legend(ncol=2,loc="upper left")
    fig.suptitle("Balanço de oxigênio por processo — simulação não validada",fontweight="bold")
    fig.savefig(out/"04_balanco_oxigenio.png",dpi=150);plt.close(fig)

    # Comparação da parametrização anterior em degraus com a nova lei
    # contínua, SEM alterar ou alisar os resultados gráficos a posteriori.
    gc=ModelConfig()
    weights=np.linspace(30,1000,971)
    old_feed=np.select([weights<100,weights<300,weights<700],
                       [gc.feed_rate_small,gc.feed_rate_medium,gc.feed_rate_large],
                       default=gc.feed_rate_harvest)
    old_fcr=np.select([weights<100,weights<300,weights<700],
                      [gc.fcr_small,gc.fcr_medium,gc.fcr_large],default=gc.fcr_harvest)
    new_feed=feed_rate(weights,gc)
    new_fcr=fcr_value(weights,gc)
    fig,ax=plt.subplots(3,1,figsize=(10,8.5),sharex=True,layout="constrained")
    pairs=[(old_feed*100,new_feed*100,"Ração (% biomassa/dia)"),
           (cfg.fish_count*weights/1000*old_feed,cfg.fish_count*weights/1000*new_feed,
            "Ração do lote (kg/dia) — 29 °C"),
           (old_fcr,new_fcr,"FCR base (kg/kg)")]
    for axis,(old,new,lab) in zip(ax,pairs):
        axis.step(weights,old,where="post",color="#8c96a0",ls="--",label="V1: degraus")
        axis.plot(weights,new,color=colors["orange"],lw=2,label="V1.1: contínua")
        for w in (100,300,700): axis.axvline(w,color="#c4cbd0",lw=.8,ls=":")
        axis.set_ylabel(lab)
    ax[0].legend(loc="upper right",ncol=2)
    ax[-1].set_xlabel("Peso individual (g)")
    fig.suptitle("Lei de alimentação e conversão alimentar — NÃO VALIDADO",fontweight="bold")
    fig.savefig(out/"05_curvas_alimentacao.png",dpi=150);plt.close(fig)


def compare_measurements(df: pd.DataFrame, path: Path) -> dict:
    """Avaliação pontual, sem calibração. CSV: data;od_mg_L (decimal vírgula)."""
    measured=pd.read_csv(path,sep=";",decimal=",")
    if not {"data","od_mg_L"}.issubset(measured):
        raise ValueError("Medições: colunas data e od_mg_L obrigatórias.")
    measured=measured[["data","od_mg_L"]].copy()
    measured["data"]=pd.to_datetime(measured.data,errors="raise")
    if measured.data.duplicated().any() or not np.isfinite(measured.od_mg_L).all() or (measured.od_mg_L<0).any():
        raise ValueError("Medições duplicadas, negativas ou inválidas.")
    model=df[["data_fim","od_mg_L"]].rename(columns={"data_fim":"data","od_mg_L":"simulado"})
    first=pd.DataFrame({"data":[df.data_inicio.iloc[0]],"simulado":[df.od_inicio_mg_L.iloc[0]]})
    pairs=measured.merge(pd.concat([first,model]),on="data",how="inner")
    if pairs.empty:
        raise ValueError("Nenhum timestamp de medição coincide com a simulação.")
    residual=pairs.simulado-pairs.od_mg_L
    return dict(status="COMPARACAO, NAO VALIDACAO INDEPENDENTE",n=int(len(pairs)),
                descartados=int(len(measured)-len(pairs)),RMSE_mg_L=float(np.sqrt((residual**2).mean())),
                vies_mg_L=float(residual.mean()))


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--termico",type=Path,default=ROOT/"resultados_digital_twin.csv")
    p.add_argument("--config",type=Path,help="JSON com parâmetros do cenário")
    p.add_argument("--output",type=Path,default=ROOT/"outputs/oxigenio/execucao")
    p.add_argument("--dias",type=int)
    p.add_argument("--inicio-ciclo",type=int)
    p.add_argument("--aeradores",type=int)
    p.add_argument("--sae",type=float)
    p.add_argument("--solar",type=float)
    p.add_argument("--limitar-racao",action="store_true")
    p.add_argument("--medicoes",type=Path)
    p.add_argument("--sem-graficos",action="store_true")
    args=p.parse_args()
    settings=json.loads(args.config.read_text(encoding="utf-8")) if args.config else {}
    if "feeding_hours" in settings: settings["feeding_hours"]=tuple(settings["feeding_hours"])
    cfg=Config(**settings)
    overrides={k:v for k,v in dict(max_days=args.dias,start_day=args.inicio_ciclo,aerators=args.aeradores,
                                  sae_kg_o2_kwh=args.sae,solar_multiplier=args.solar).items() if v is not None}
    if args.limitar_racao: overrides["limit_feed_low_do"]=True
    cfg=replace(cfg,**overrides)
    df,daily=simulate(load_thermal(args.termico),cfg)
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    stats=summarize(df,daily,cfg)
    if args.medicoes: stats["comparacao_medicoes"]=compare_measurements(df,args.medicoes)
    for name,data in (("serie_od_15min.csv" if cfg.step_minutes==15 else "serie_od.csv",df),
                      ("resumo_diario.csv",daily),("operacao_aeradores.csv",schedule(df))):
        data.to_csv(out/name,index=False,sep=";",decimal=",",float_format="%.8g")
    (out/"resumo.json").write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"config_executada.json").write_text(json.dumps(asdict(cfg),ensure_ascii=False,indent=2),encoding="utf-8")
    if not args.sem_graficos: export_plots(df,daily,cfg,out)
    print(json.dumps(stats,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
