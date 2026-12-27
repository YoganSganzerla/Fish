"""Testes offline: unidades, balanço, controle, calendário e integração térmica."""
import unittest
from dataclasses import replace
from pathlib import Path
import math
import numpy as np
from dissolved_oxygen_model import (
    Config, Rates, affine_step, coefficients, choose_aerators,
    fish_respiration_mg_kg_h, integrate_oxygen, load_thermal,
    mechanical_k_h, natural_k_h, saturation_mg_L, schedule, simulate,
    summarize, thermal_at,
)

from tilapia_growth_model_v2 import ModelConfig, feed_rate, fcr_value

ROOT=Path(__file__).resolve().parents[1]
CFG=Config()

class TestOxygen(unittest.TestCase):
    def setUp(self):
        self.r=Rates(8.,6.,0.015,0.08,CFG.flow_m3_h/CFG.volume_m3,0.,1.,.2,.1,.3)

    def test_geometry_and_units(self):
        self.assertEqual(CFG.area_m2,2400)
        self.assertEqual(CFG.volume_m3,4800)
        self.assertEqual(CFG.flow_m3_h,20)
        self.assertEqual(CFG.fish_count*CFG.initial_weight_g/1000,2160)
        self.assertAlmostEqual(CFG.shaft_kw*26,38.245935,places=5)
        self.assertAlmostEqual(CFG.volume_m3/1000,4.8)

    def test_saturation(self):
        self.assertAlmostEqual(saturation_mg_L(20,0),9.09,places=1)
        self.assertGreater(saturation_mg_L(20,0),saturation_mg_L(30,0))
        self.assertLess(saturation_mg_L(20,333),saturation_mg_L(20,0))

    def test_respiration_reference(self):
        self.assertAlmostEqual(fish_respiration_mg_kg_h(40,25),345.9)
        self.assertAlmostEqual(fish_respiration_mg_kg_h(400,30),236.0)
        self.assertGreater(fish_respiration_mg_kg_h(40,30),fish_respiration_mg_kg_h(400,30))
        self.assertGreater(fish_respiration_mg_kg_h(400,30),fish_respiration_mg_kg_h(400,20))

    def test_natural_k(self):
        self.assertGreater(natural_k_h(4,2,25),natural_k_h(1,2,25))
        self.assertGreater(natural_k_h(2,2,30),natural_k_h(2,2,20))

    def test_boyd(self):
        self.assertAlmostEqual(mechanical_k_h(CFG,20)*9.09*CFG.volume_m3/1000,
                               CFG.nominal_sotr_kg_h*CFG.aeration_alpha)

    def test_mass_conservation_and_aeration(self):
        for c in (0,0.01,2,5,8,12):
            for n in (0,1,26):
                res=integrate_oxygen(c,self.r,n,4800,.25)
                self.assertGreaterEqual(res["od_mg_L"],0)
                self.assertAlmostEqual(res["residuo_balanco_kg"],0,places=10)
        self.assertGreater(integrate_oxygen(4,self.r,26,4800,.25)["od_mg_L"],
                           integrate_oxygen(4,self.r,0,4800,.25)["od_mg_L"])
        self.assertLess(integrate_oxygen(12,self.r,1,4800,.25)["aeracao_mecanica_kg"],0)

    def test_anoxia_explicit_deficit(self):
        r=Rates(8,6,0,0,0,0,100,0,0,0)
        result=integrate_oxygen(.1,r,0,4800,.25)
        self.assertEqual(result["od_mg_L"],0)
        self.assertAlmostEqual(result["respiracao_peixes_kg"],.48)
        self.assertAlmostEqual(result["deficit_oxigenio_kg"],25-.48)
        self.assertAlmostEqual(result["residuo_balanco_kg"],0)

    def test_control_hysteresis_and_limit(self):
        high=replace(self.r,fish_demand_kg_h=30)
        low=replace(self.r,fish_demand_kg_h=0,production_kg_h=20)
        self.assertEqual(choose_aerators(CFG,high,2,0,4),4)
        self.assertEqual(choose_aerators(CFG,low,7,10,26),0)
        self.assertGreaterEqual(choose_aerators(CFG,high,5,0,26),
                                choose_aerators(CFG,self.r,5,0,26))

    def test_affine_solution(self):
        c,integral=affine_step(0,8,1,1)
        self.assertAlmostEqual(c,8*(1-math.exp(-1)))
        self.assertAlmostEqual(integral,8/math.e)

    def test_thermal_and_operational_simulation(self):
        thermal=load_thermal(ROOT/"resultados_digital_twin.csv")
        before=thermal.copy(deep=True)
        config=replace(CFG,max_days=2)
        df,daily=simulate(thermal,config)
        self.assertTrue(before.equals(thermal))
        np.testing.assert_array_equal(df.temperatura_C.iloc[::4],thermal.T_media_C.iloc[:48])
        self.assertTrue((df.aeradores_ligados<=df.aeradores_disponiveis).all())
        self.assertTrue((df.od_mg_L>=0).all())
        self.assertTrue((df.loc[df.radiacao_W_m2==0,"fotossintese_kg"]==0).all())
        self.assertLess(df.residuo_balanco_kg.abs().max(),1e-10)
        self.assertAlmostEqual(schedule(df).duracao_h.sum(),48)
        self.assertAlmostEqual(schedule(df).aerador_horas.sum(),df.aerador_horas.sum())
        self.assertGreater(daily.peso_fim_g.iloc[-1],30)
        self.assertAlmostEqual(df.racao_kg.sum(),daily.racao_fornecida_kg.sum())
        no_aeration,_=simulate(thermal,replace(config,aerators=0))
        self.assertGreaterEqual(df.od_mg_L.min(),no_aeration.od_mg_L.min())
        out,_=simulate(thermal,replace(config,outage_start_day=0,outage_duration_hours=24,outage_units=26))
        self.assertTrue((out.aeradores_disponiveis.iloc[:96]==0).all())
        self.assertTrue((out.aeradores_ligados.iloc[:96]==0).all())
        self.assertAlmostEqual(float(schedule(df).energia_estimada_kWh.sum()),
                               df.energia_estimada_kWh.sum())
        fixed, fixed_daily=simulate(thermal,replace(CFG,max_days=1,initial_weight_g=1000,fixed_biomass=True))
        self.assertEqual(fixed_daily.biomassa_fim_kg.iloc[-1],72_000)
        self.assertGreater(fixed.racao_kg.sum(),0)
        wrap=thermal_at(thermal[["T_media_C"]].to_numpy(),8760)[0]
        self.assertEqual(wrap,thermal.T_media_C.iloc[0])

    def test_continuous_feed_and_fcr(self):
        gc=ModelConfig()
        anchors=np.array([30.,180.,450.,1000.])
        np.testing.assert_allclose(feed_rate(anchors,gc),[.035,.025,.018,.012])
        np.testing.assert_allclose(fcr_value(anchors,gc),[1.20,1.35,1.55,1.70])
        midpoints=np.array([100.,300.,700.])
        np.testing.assert_allclose(feed_rate(midpoints,gc),
                                   np.sqrt(np.array([.035,.025,.018])*np.array([.025,.018,.012])))
        transition_edges=np.r_[midpoints/np.sqrt(2),midpoints*np.sqrt(2)]
        for w in np.r_[midpoints,transition_edges]:
            for fn in (feed_rate,fcr_value):
                self.assertLess(abs(fn(w-1e-5,gc)-fn(w+1e-5,gc)),1e-6)
                self.assertAlmostEqual((fn(w,gc)-fn(w-0.01,gc))/.01,
                                       (fn(w+0.01,gc)-fn(w,gc))/.01,places=5)
        weights=np.linspace(30,1000,9701)
        rates=feed_rate(weights,gc)
        self.assertTrue((np.diff(rates)<=1e-12).all())
        self.assertTrue((np.diff(fcr_value(weights,gc))>=-1e-12).all())
        # Com 72.000 peixes e temperatura constante, ração absoluta não cai.
        self.assertTrue((np.diff(weights*rates)>=0).all())
        self.assertAlmostEqual(feed_rate(250,gc),feed_rate(np.array([250.]),gc)[0])

    def test_final_day_feed_cap_is_explicit(self):
        thermal=load_thermal(ROOT/"resultados_digital_twin.csv")
        cfg=replace(CFG,initial_weight_g=999.,max_days=2)
        df,daily=simulate(thermal,cfg)
        self.assertEqual(len(daily),1)
        last=daily.iloc[-1]
        self.assertEqual(last.peso_fim_g,1000)
        self.assertGreater(last.racao_referencia_kg_dia,last.racao_fornecida_kg)
        self.assertAlmostEqual(last.racao_referencia_kg_dia-last.racao_prevista_kg,last.ajuste_abate_kg)
        self.assertAlmostEqual(df.racao_kg.sum(),last.racao_fornecida_kg)
        self.assertLess(df.residuo_balanco_kg.abs().max(),1e-10)

    def test_guardrails(self):
        with self.assertRaises(ValueError): replace(CFG,depth_m=3).validate()
        with self.assertRaises(ValueError): replace(CFG,aerators=27).validate()
        with self.assertRaises(ValueError): replace(CFG,step_minutes=7).validate()

if __name__=="__main__":
    unittest.main()
