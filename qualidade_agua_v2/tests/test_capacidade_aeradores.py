"""Limite do equipamento: cenário autorizado, sem mudar os outros parâmetros."""
from dataclasses import replace
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'fitoplancton_v1'))
from modelo_fitoplancton import PhytoBalance
from dissolved_oxygen_model import Config

class TestCapacidade(unittest.TestCase):
    def test_novo_cenario(self):
        for n in (0,26,28):
            replace(Config(),aerators=n).validate()
        with self.assertRaises(ValueError):replace(Config(),aerators=29).validate()
        with self.assertRaises(ValueError):replace(Config(),aerators=-1).validate()
        with self.assertRaises(ValueError):replace(Config(),aerators=28,outage_units=29).validate()
    def test_potencia(self):
        a,b=Config(),replace(Config(),aerators=28)
        self.assertAlmostEqual(a.estimated_input_kw,b.estimated_input_kw)
        self.assertAlmostEqual(b.aerators*b.estimated_input_kw/(a.aerators*a.estimated_input_kw),28/26)

if __name__=='__main__':unittest.main()
