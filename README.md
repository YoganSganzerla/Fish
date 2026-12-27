# Fish
Digital twin de um tanque de piscicultura em Palotina/PR.

## Oxigênio dissolvido (V1.1 — NÃO VALIDADO)
- Modelo térmico original: `thermal_tank_model_v2.py` (preservado).
- Modelo OD homogêneo e agenda de aeração: `dissolved_oxygen_model.py`.
- Ração e FCR contínuos em função do peso: `tilapia_growth_model_v2.py`.
- Comparação de cenários: `run_oxygen_scenarios.py`.
- [Equações, parâmetros, fontes e limitações](docs/oxigenio.md).
- [Resultados de referência](outputs/oxigenio/referencia/) e [comparação de cenários](outputs/oxigenio/cenarios/).
- Configuração exemplo: `config/oxigenio_exemplo.json`.

```sh
pip install -r requirements-oxygen.txt
python dissolved_oxygen_model.py
python run_oxygen_scenarios.py
python -m unittest discover -s tests -p test_dissolved_oxygen.py
```

O modelo é uma simulação não validada e não é autorização de operação de aeradores. Não usa InfluxDB, API de IA nem equipamentos reais. O cálculo de crescimento/ração é provisório: será tratado em módulo posterior. Dashboard e validação de campo adiados conforme orientação do usuário.
