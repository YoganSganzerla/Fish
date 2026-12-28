import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modelo_qualidade import especiacao
class TestQualidade(unittest.TestCase):
    def test_mass(self):
        d=especiacao(2,25,7.5,.05)
        self.assertAlmostEqual(d['nh3_mg_N_L']+d['nh4_mg_N_L'],2)
        self.assertAlmostEqual(d['nh3_mg_L']*14/17+d['nh4_mg_L']*14/18,2)
    def test_threshold(self):
        for t in (15,25,35):
            for ph in (6.5,7.5,8.5):
                x=especiacao(1,t,ph,.05)
                self.assertAlmostEqual(especiacao(x['tan_ref_nh3_mg_N_L'],t,ph,.05)['nh3_mg_L'],.05)
    def test_dependencies(self):
        v=lambda t,p:especiacao(1,t,p,.05)
        self.assertGreater(v(25,8)['nh3_fracao_pct'],v(25,7)['nh3_fracao_pct'])
        self.assertLess(v(30,8)['tan_ref_nh3_mg_N_L'],v(20,8)['tan_ref_nh3_mg_N_L'])
    def test_zero(self):
        self.assertEqual(especiacao(0,25,7.5,.05)['nh3_mg_L'],0)
    def test_error(self):
        for args in [(-1,25,7,.05),(1,55,7,.05),(1,25,7,0)]:
            with self.assertRaises(ValueError):especiacao(*args)
if __name__=='__main__':unittest.main()
