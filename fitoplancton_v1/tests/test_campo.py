import sys,unittest,pandas as pd
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from comparar_campo import compare
class TestCampo(unittest.TestCase):
    def test_alignment(self):
        sim=pd.DataFrame({'data_inicio':['2028-12-31 00:00:00','2028-12-31 00:15:00'],'data_fim':['2028-12-31 00:15:00','2028-12-31 00:30:00'],'clorofila_a_ug_L':[20.,21.]})
        med=pd.DataFrame({'data_real':['2027-01-01 00:15:00','2027-01-01 00:30:00'],'dia_cultivo':[1,1],'hora_local':['00:15','00:30'],'periodo':['calibracao','validacao'],'clorofila_a_ug_L':[18.,22.]})
        pairs,m=compare(med,sim)
        self.assertEqual(m['clorofila_a_ug_L']['calibracao']['RMSE'],2)
        self.assertEqual(m['clorofila_a_ug_L']['validacao']['RMSE'],1)
        self.assertEqual(m['clorofila_a_ug_L']['validacao']['vies_simulado_menos_real'],-1)
if __name__=='__main__':unittest.main()
