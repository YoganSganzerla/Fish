"""Diagnósticos de qualidade acoplados à cinética de fitoplâncton V1."""
from pathlib import Path
import sys
import math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fitoplancton_v1'))
from modelo_fitoplancton import PhytoBalance
from nitrogen_balance import nh3_fraction

def especiacao(tan, temperatura, ph, alerta_nh3):
    """TAN em mg N/L; alerta em mg NH3/L. Não altera massas."""
    if tan < 0 or alerta_nh3 <= 0 or not all(map(math.isfinite,(tan,temperatura,ph,alerta_nh3))):
        raise ValueError('Concentração ou referência inválida.')
    f=nh3_fraction(temperatura,ph)
    return dict(nh3_fracao_pct=100*f,nh3_mg_N_L=tan*f,nh4_mg_N_L=tan*(1-f),
                nh3_mg_L=tan*f*17/14,nh4_mg_L=tan*(1-f)*18/14,
                tan_ref_nh3_mg_N_L=alerta_nh3*14/17/f)

class QualityBalance(PhytoBalance):
    """Mantém balanços V1; expõe referência TAN e verifica especiação final."""
    def _finish_environment(self,f,rates,aerators,h):
        extra=super()._finish_environment(f,rates,aerators,h)
        spec=especiacao(f['tan_mg_N_L'],extra['temperatura_fim_C'],extra['ph_fim'],self.cfg.alert_nh3_mg_L)
        for k in ('nh3_mg_N_L','nh4_mg_N_L','nh3_mg_L','nh4_mg_L'):
            if not math.isclose(extra[k],spec[k],abs_tol=1e-10,rel_tol=1e-10):
                raise ArithmeticError('Especiação final inconsistente: '+k)
        extra.update(nh3_fracao_pct=spec['nh3_fracao_pct'],tan_ref_nh3_mg_N_L=spec['tan_ref_nh3_mg_N_L'])
        return extra
