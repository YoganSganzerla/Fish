"""Verificação numérica de partida; não validação biológica."""
import unittest
from dataclasses import replace
import pandas as pd
import numpy as np
from dissolved_oxygen_model import Config, ROOT, load_thermal
from nitrogen_balance import NitrogenBalance, NitrogenConfig
from nitrogen_startup import StartupBalance, StartupConfig, logistic_step
from nitrogen_model import run
from run_nitrogen_startup import make_scenarios

V=4800.
class TestStartup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.thermal=load_thermal(ROOT/"resultados_digital_twin.csv")
    def test_logistic_and_independence(self):
        self.assertEqual(logistic_step(0,1,1),0)
        self.assertEqual(logistic_step(1,1,1),1)
        self.assertEqual(logistic_step(.1,0,1),.1)
        self.assertTrue(.1<logistic_step(.1,.2,1)<1)
        b=StartupBalance(replace(StartupConfig(),initial_tan_mg_N_L=2),V)
        r=b.finish(b.prepare(0,0,30,25,5,0,.25),True)
        self.assertGreater(r["atividade_aob_fim"],.1)
        self.assertEqual(r["atividade_nob_fim"],.05)
        old=b.aob,b.nob
        b.finish(b.prepare(0,0,30,25,0,0,.25),True)
        self.assertEqual((b.aob,b.nob),old)
    def test_algae_need_seed_light_n_and_capacity(self):
        p=replace(StartupConfig(),algae_growth_day_25=1.45,initial_algae_kg_N=.312,
                  initial_tan_mg_N_L=2,initial_no3_mg_N_L=1)
        b=StartupBalance(p,V)
        r=b.finish(b.prepare(0,0,30,25,5,500,.25),True)
        self.assertGreater(r["n_assimilado_tan_kg"],0)
        self.assertGreater(r["n_assimilado_no3_kg"],0)
        self.assertAlmostEqual(r["residuo_acumulado_n_kg"],0,places=10)
        for cfg,solar in ((p,0),(replace(p,initial_algae_kg_N=0),500),
                          (replace(p,initial_tan_mg_N_L=0,initial_no3_mg_N_L=0),500)):
            b=StartupBalance(cfg,V)
            r=b.finish(b.prepare(0,0,30,25,5,solar,.25),True)
            self.assertEqual(r["n_assimilado_tan_kg"]+r["n_assimilado_no3_kg"],0)
        b=StartupBalance(replace(p,algae_capacity_kg_N=.313,algae_return_day_25=0,
                                  algae_settling_day=0,exchange_fraction_day=0),V)
        for i in range(96):
            r=b.finish(b.prepare(0,0,30,25,5,500,.25),True)
        self.assertLessEqual(b.stock["algas"],.313+1e-10)
    def test_sediment_needed(self):
        p=replace(StartupConfig(),initial_no3_mg_N_L=2,denitrification_day_25=.05)
        b=StartupBalance(p,V)
        r=b.finish(b.prepare(0,0,30,25,5,0,.25),True)
        self.assertEqual(r["n_desnitrificado_kg"],0)
        b=StartupBalance(replace(p,initial_sediment_kg_N=2.4),V)
        r=b.finish(b.prepare(0,0,30,25,5,0,.25),True)
        self.assertGreater(r["n_desnitrificado_kg"],0)
        self.assertAlmostEqual(r["residuo_acumulado_n_kg"],0,places=10)
    def test_default_feed_consumed_and_legacy_unchanged(self):
        self.assertEqual(NitrogenConfig().uneaten_fraction,0)
        b=NitrogenBalance(NitrogenConfig(),V)
        r=b.finish(b.prepare(100,50,30,25,5,0,.25),True)
        self.assertEqual(r["n_nao_ingerido_kg"],0)
        self.assertGreater(r["n_fezes_kg"],0)
        c=replace(Config(),max_days=30)
        _,daily,_=run(self.thermal,c,replace(NitrogenConfig(),uneaten_fraction=.02))
        ref=pd.read_csv(ROOT/"outputs/nitrogenio/referencia/resumo_diario.csv",sep=";",decimal=",").head(30)
        self.assertEqual(list(ref.columns),list(daily.columns))
        # A referência é serializada com oito algarismos significativos.
        import io
        rounded=pd.read_csv(io.StringIO(daily.to_csv(index=False,sep=";",decimal=",",float_format="%.8g")),sep=";",decimal=",")
        pd.testing.assert_frame_equal(ref,rounded,check_dtype=False,check_exact=True)
    def test_all_integrated_scenarios(self):
        c=replace(Config(),max_days=30)
        ref=None
        for name,_,p,cls in make_scenarios():
            df,d,s=run(self.thermal,c,p,balance_cls=cls)
            self.assertEqual(len(d),30)
            self.assertLess(df.residuo_balanco_n_kg.abs().max(),1e-9)
            self.assertLess(df.residuo_balanco_kg.abs().max(),1e-9)
            self.assertGreaterEqual(df.filter(regex=r"^estoque_.*_kg_N$").min().min(),-1e-10)
            self.assertTrue(np.allclose(df.nitrificacao_o2_kg,
                         3.43*df.n_nitrificado_etapa1_kg+1.14*df.n_nitrificado_etapa2_kg))
            if cls is StartupBalance:
                for col in ["atividade_aob_fim","atividade_nob_fim"]:
                    self.assertTrue(df[col].between(0,1).all())
                    self.assertTrue((df[col].diff().dropna()>=-1e-12).all())
            if name!="v1_historico":
                self.assertEqual(df.n_nao_ingerido_kg.sum(),0)
            fixed=d[["temperatura_media_C","biomassa_fim_kg","racao_fornecida_kg"]]
            if ref is None: ref=fixed
            else: pd.testing.assert_frame_equal(ref,fixed)
    def test_guardrails(self):
        for p in (replace(StartupConfig(),aob_initial_activity=1.1),
                  replace(StartupConfig(),algae_capacity_kg_N=0),
                  replace(StartupConfig(),algae_uptake_day_25=.1)):
            with self.assertRaises(ValueError): p.validate()

if __name__=="__main__":
    unittest.main()
