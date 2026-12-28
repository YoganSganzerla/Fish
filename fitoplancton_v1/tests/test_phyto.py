import math,sys,unittest,json
from pathlib import Path
from dataclasses import replace
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modelo_fitoplancton import PhytoConfig,PhytoBalance,observations,average_light_limitation
from dissolved_oxygen_model import Config,simulate
from ph_model import PHConfig,PHBalance

class TestPhyto(unittest.TestCase):
    def config(self,**changes):
        return replace(PhytoConfig(algae_growth_day_25=1.45,initial_algae_kg_N=1.248,algae_settling_day=.15),**changes)
    def test_units(self):
        z=observations(1.248,4.8,self.config())
        self.assertAlmostEqual(z['clorofila_a_ug_L'],20.)
        self.assertAlmostEqual(z['fitoplancton_mg_N_L'],.26)
        self.assertAlmostEqual(z['fitoplancton_mg_C_L'],.26*106*12/(16*14))
        self.assertGreater(z['fitoplancton_seco_estimado_mg_L'],z['fitoplancton_mg_C_L'])
    def test_optics(self):
        self.assertEqual(average_light_limitation(0,100,1,2),0)
        self.assertAlmostEqual(average_light_limitation(500,100,0,2),5/6)
        self.assertLess(average_light_limitation(500,100,1,2),5/6)
        self.assertLess(average_light_limitation(500,100,2,2),average_light_limitation(500,100,1,2))
        numerical=sum(500*math.exp(-1.3*(i+.5)*2/10000)/(100+500*math.exp(-1.3*(i+.5)*2/10000)) for i in range(10000))/10000
        self.assertAlmostEqual(average_light_limitation(500,100,1.3,2),numerical,places=7)
    def test_dark_and_no_seed(self):
        for p,solar in [(self.config(),0.),(self.config(initial_algae_kg_N=0.),400.)]:
            obj=PhytoBalance(p,4800);obj.check_oxygen_config(Config(),True)
            obj._solar=solar
            result=obj._algal_uptake({'tan':10.,'no3':10.,'algas':p.initial_algae_kg_N},1,.8,.25)
            self.assertEqual(sum(result.values()),0.)
    def test_coupled_and_mass(self):
        cfg=replace(Config(),max_days=2)
        df=pd.DataFrame({'data':pd.date_range('2028-12-31',periods=8760,freq='h'),'T_media_C':25.,
            'T_corrego_C':24.,'radiacao_W_m2':[400. if 7<=i%24<18 else 0. for i in range(8760)],'vento_m_s':1.})
        p=self.config(inlet_algas_mg_N_L=.26)
        b=PhytoBalance(p,cfg.volume_m3)
        s,_=simulate(df,cfg,nitrogen=b,coupled=True)
        for k in ['residuo_fitoplancton_kg_N','residuo_balanco_n_kg','residuo_balanco_kg','residuo_dic_kg','residuo_alcalinidade_kg']:
            self.assertLess(s[k].abs().max(),1e-8,k)
        self.assertEqual(s.loc[s.radiacao_W_m2==0,'fotossintese_kg'].abs().max(),0.)
        self.assertGreater(s.loc[s.radiacao_W_m2==0,'respiracao_algas_kg'].sum(),0.)
        self.assertTrue((s.n_entrada_algas_kg>0).all())
        self.assertAlmostEqual(s.clorofila_a_ug_L.iloc[-1],s.clorofila_proxy_ug_L.iloc[-1])
    def test_exact_legacy_no_attenuation(self):
        cfg=replace(Config(),max_days=1)
        df=pd.DataFrame({'data':pd.date_range('2028-12-31',periods=8760,freq='h'),'T_media_C':25.,
            'T_corrego_C':24.,'radiacao_W_m2':[500. if 7<=i%24<18 else 0. for i in range(8760)],'vento_m_s':1.})
        p=self.config(water_extinction_m_inv=0,chl_extinction_m2_mg=0)
        from dataclasses import asdict,fields
        legacy=PHConfig(**{k:v for k,v in asdict(p).items() if k in {f.name for f in fields(PHConfig)}})
        a,_=simulate(df,cfg,nitrogen=PHBalance(legacy,4800),coupled=True)
        b,_=simulate(df,cfg,nitrogen=PhytoBalance(p,4800),coupled=True)
        for k in ['od_mg_L','ph_fim','clorofila_proxy_ug_L','tan_mg_N_L','aeradores_ligados','fotossintese_kg']:
            self.assertLess((a[k]-b[k]).abs().max(),1e-10,k)

if __name__=='__main__':unittest.main()
