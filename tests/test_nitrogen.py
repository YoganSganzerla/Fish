"""Verificações de conservação, unidades e acoplamento, não validação biológica."""
import unittest
from dataclasses import replace
from pathlib import Path
import tempfile
import math
import pandas as pd
import numpy as np
from dissolved_oxygen_model import Config, Rates, ROOT, load_thermal, simulate, integrate_oxygen
from nitrogen_balance import NitrogenConfig, NitrogenBalance, nh3_fraction, protein_fraction, STOICH1, STOICH2, ALK
from nitrogen_model import run, compare_measurements
from run_nitrogen_scenarios import replay_isolated

P=NitrogenConfig()
V=4800.
class TestNitrogen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.thermal=load_thermal(ROOT/"resultados_digital_twin.csv")

    def test_units_speciation(self):
        self.assertAlmostEqual(nh3_fraction(25,7.5),.0176,places=4)
        self.assertGreater(nh3_fraction(30,8),nh3_fraction(25,8))
        self.assertGreater(nh3_fraction(25,8.5),nh3_fraction(25,7.5))
        self.assertAlmostEqual(NitrogenBalance(P,V).scale,4.8)
        b=NitrogenBalance(replace(P,initial_tan_mg_N_L=1,exchange_fraction_day=0,aob_k_day_25=0),V)
        r=b.finish(b.prepare(0,0,30,25,5,0,.25),True)
        self.assertAlmostEqual(r["nh3_mg_N_L"]+r["nh4_mg_N_L"],r["tan_mg_N_L"])
        self.assertAlmostEqual(r["nh3_mg_L"],r["nh3_mg_N_L"]*17/14)

    def test_protein_continuity(self):
        self.assertAlmostEqual(protein_fraction(30,P),.38)
        self.assertAlmostEqual(protein_fraction(1000,P),.32)
        self.assertAlmostEqual(protein_fraction(60-1e-8,P),protein_fraction(60+1e-8,P),places=8)
        self.assertTrue(np.all(np.diff([protein_fraction(w,P) for w in range(30,1001)])<=1e-12))

    def test_nitrogen_input_and_delay(self):
        p=replace(P,exchange_fraction_day=0,aob_k_day_25=0,nob_k_day_25=0)
        b=NitrogenBalance(p,V)
        r=[]
        for i in range(96):
            r.append(b.finish(b.prepare(100 if i==0 else 0,50 if i==0 else 0,30,25,5,0,.25),True))
        self.assertAlmostEqual(r[0]["n_racao_kg"],100*.38/6.25)
        self.assertAlmostEqual(r[0]["n_retido_peixes_kg"],50*.16/6.25)
        peak=int(np.argmax([x["n_excretado_tan_kg"] for x in r]))
        self.assertTrue(5.5<=peak*.25<=6.5)
        self.assertAlmostEqual(sum(b.stock.values()),r[0]["n_racao_kg"]-r[0]["n_retido_peixes_kg"],places=9)
        self.assertLess(max(abs(x["residuo_balanco_n_kg"]) for x in r),1e-10)

    def test_exchange_exact(self):
        p=replace(P,initial_tan_mg_N_L=7,inlet_tan_mg_N_L=1,
                  aob_k_day_25=0,nob_k_day_25=0)
        b=NitrogenBalance(p,V)
        for i in range(96):
            r=b.finish(b.prepare(0,0,30,25,5,0,.25),False)
        self.assertAlmostEqual(r["tan_mg_N_L"],1+(7-1)*math.exp(-.1),places=9)
        self.assertAlmostEqual(r["residuo_acumulado_n_kg"],0,places=9)

    def test_two_stage_and_o2_limit(self):
        p=replace(P,exchange_fraction_day=0,initial_tan_mg_N_L=10,initial_no2_mg_N_L=2)
        b=NitrogenBalance(p,V)
        demand=b.prepare(0,0,30,25,5,0,.25)
        self.assertGreater(demand,0)
        r=b.finish(demand*.25,True)
        self.assertAlmostEqual(r["nitrificacao_o2_kg"],demand*.25)
        self.assertAlmostEqual(r["nitrificacao_o2_kg"],STOICH1*r["n_nitrificado_etapa1_kg"]+STOICH2*r["n_nitrificado_etapa2_kg"])
        self.assertAlmostEqual(r["alcalinidade_demanda_kg_CaCO3"],ALK*r["n_nitrificado_etapa1_kg"])
        self.assertAlmostEqual(r["estoque_n_kg"],12*4.8)
        self.assertGreater(r["no3_mg_N_L"],0)
        self.assertAlmostEqual(r["no2_mg_L"],r["no2_mg_N_L"]*46/14)
        pot=b.prepare(0,0,30,25,0,0,.25)
        self.assertEqual(pot,0)
        r=b.finish(0,True)
        self.assertEqual(r["nitrificacao_o2_kg"],0)

    def test_optional_natural_losses(self):
        p=replace(P,exchange_fraction_day=.05,initial_no3_mg_N_L=5,initial_tan_mg_N_L=5,
                  initial_sediment_kg_N=20,initial_organic_kg_N=5,algae_uptake_day_25=.15,
                  denitrification_day_25=.05,volatilization_nh3_day=.1)
        b=NitrogenBalance(p,V)
        for i in range(96):
            r=b.finish(b.prepare(0,0,30,28,5,300,.25),False)
        self.assertGreater(r["estoque_algas_kg_N"],0)
        self.assertGreater(r["n_mineral_sedimento_kg"],0)
        self.assertGreater(r["n_volatilizado_kg"],0)
        self.assertGreater(r["n_desnitrificado_kg"],0)
        self.assertAlmostEqual(r["residuo_acumulado_n_kg"],0,places=9)
        self.assertTrue(all(x>=0 for x in b.stock.values()))

    def test_coupled_and_baseline_regression(self):
        c=replace(Config(),max_days=3)
        base,d0=simulate(self.thermal,c)
        iso,di,si=run(self.thermal,c,P,"isolado")
        coupled,dc,sc=run(self.thermal,c,P,"acoplado")
        pd.testing.assert_frame_equal(base,iso[base.columns])
        pd.testing.assert_frame_equal(d0,di[d0.columns])
        pd.testing.assert_series_equal(base.temperatura_C,coupled.temperatura_C)
        pd.testing.assert_series_equal(d0.biomassa_fim_kg,dc.biomassa_fim_kg)
        self.assertGreater(sc["nitrificacao_o2_kg_total"],0)
        self.assertLess(sc["residuo_balanco_max_kg"],1e-9)
        self.assertLess(sc["residuo_balanco_n_max_kg"],1e-9)
        self.assertAlmostEqual(coupled.n_retido_peixes_kg.sum(),(dc.biomassa_fim_kg.iloc[-1]-d0.biomassa_inicio_kg.iloc[0])*.16/6.25,places=9)
        replay,_,sr=replay_isolated(base,d0,c,P)
        np.testing.assert_allclose(replay.tan_mg_N_L,iso.tan_mg_N_L,atol=1e-10)
        self.assertAlmostEqual(sr["n_retido_peixes_kg_total"],si["n_retido_peixes_kg_total"],places=9)
        with self.assertRaises(ValueError):
            run(self.thermal,c,replace(P,exchange_fraction_day=.2),"acoplado")

    def test_oxygen_shortfall_reduces_nitrification(self):
        c=replace(Config(),max_days=1,aerators=0,initial_do_mg_L=.1,fish_respiration_multiplier=100,
                  photo_max_mg_L_h=0.)
        p=replace(P,initial_tan_mg_N_L=20,initial_no2_mg_N_L=2)
        df,_,_=run(self.thermal,c,p,"acoplado")
        self.assertGreater(df.nitrificacao_deficit_o2_kg.sum(),0)
        self.assertLess(df.nitrificacao_o2_kg.sum(),df.nitrificacao_potencial_o2_kg.sum())
        self.assertLess(df.residuo_balanco_n_kg.abs().max(),1e-9)
        self.assertLess(df.residuo_balanco_kg.abs().max(),1e-9)
        self.assertGreaterEqual(df.od_mg_L.min(),0)

    def test_measurement_metrics_and_separated_dates(self):
        d,_,_=run(self.thermal,replace(Config(),max_days=1),P,"acoplado")
        m=pd.DataFrame({"data":d.data_fim.iloc[:3],"periodo":["calibracao","validacao","validacao"],
                        "tan_mg_N_L":d.tan_mg_N_L.iloc[:3]+.1})
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"m.csv";m.to_csv(path,sep=";",decimal=",",index=False)
            result=compare_measurements(d,path)
            for x in result["metricas"].values():
                self.assertAlmostEqual(x["RMSE"],.1)
                self.assertAlmostEqual(x["vies"],-.1)
            m.loc[m.index[2],"periodo"]="calibracao"
            m.to_csv(path,sep=";",decimal=",",index=False)
            with self.assertRaises(ValueError): compare_measurements(d,path)

    def test_guardrails(self):
        with self.assertRaises(ValueError): replace(P,ph=10).validate()
        with self.assertRaises(ValueError): replace(P,digestibility=1.1).validate()
        with self.assertRaises(ValueError): NitrogenBalance(P,0)
        b=NitrogenBalance(P,V)
        with self.assertRaises(ValueError): b.prepare(1,100,30,25,5,0,.25)

if __name__=="__main__":
    unittest.main()
