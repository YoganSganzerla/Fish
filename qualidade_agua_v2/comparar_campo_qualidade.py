"""Compara observações reais alinhadas ao dia/hora do ciclo (15 min)."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fitoplancton_v1'))
from comparar_campo import FIELDS,main
FIELDS.update({k:k for k in ('tan_mg_N_L','nh3_mg_N_L','nh4_mg_N_L','nh4_mg_L',
    'no2_mg_N_L','no2_mg_L','no3_mg_N_L','no3_mg_L','co2_livre_mg_L',
    'alcalinidade_mg_CaCO3_L','dic_mg_C_L','temperatura_fim_C')})
if __name__=='__main__':main()
