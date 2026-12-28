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

## Padrão obrigatório dos gráficos

Sempre que a temperatura da água influenciar uma variável simulada, mostrar também a temperatura correspondente, com unidade (°C) e eixo temporal alinhado aos resultados. Nos gráficos diários, usar a média diária do modelo térmico; nos perfis intradiários, usar a temperatura do mesmo passo de simulação. Em curvas paramétricas com temperatura fixa (ex.: alimentação a 29 °C), explicitar essa condição na legenda/eixo, sem inserir uma série temporal desconectada. Não alterar valores simulados ou equações para fins de visualização. Aplicar este padrão também aos próximos módulos.

## Compostos nitrogenados (V1 — NÃO VALIDADO)

- Balanço conservativo por compartimentos: `nitrogen_balance.py`.
- Execução isolada/acoplada, importação CSV e gráficos: `nitrogen_model.py`.
- Sensibilidades de pH, renovação e processos naturais: `run_nitrogen_scenarios.py`.
- [Equações, coeficientes, fontes e limitações](docs/nitrogenio.md).
- [Referência](outputs/nitrogenio/referencia/) e [cenários](outputs/nitrogenio/cenarios/).
- Configuração: `config/nitrogenio_exemplo.json`; cabeçalho de medições: `config/nitrogenio_medicoes_template.csv`.

```sh
python nitrogen_model.py
python nitrogen_model.py --modo isolado --ph 8 --output outputs/nitrogenio/execucao/ph8
python run_nitrogen_scenarios.py
python -m unittest discover -s tests -v
```

Não atribui ao viveiro filtros, tratamento químico ou remoção forçada de N.
pH e qualidade de entrada são hipóteses; renovação de referência 10%/dia.
A execução acoplada contabiliza a nitrificação no balanço de oxigênio; a
execução OD sem módulo N mantém os resultados anteriores. A simulação de
crescimento nominal não é uma previsão de sobrevivência sob estresse químico.

## Revisão de partida (primeiros 30 dias — NÃO VALIDADO)

O consumo integral da ração (0% de sobras) passa a ser o padrão do módulo N;
digestibilidade continua sendo uma hipótese de 85%. A referência V1 publicada
permanece histórica, com 2% de sobras; `run_nitrogen_scenarios.py` reproduz
explicitamente essa configuração antiga.

- [Hipóteses, equações, resultados e limitações dos 30 dias](docs/nitrogenio_inicio_30dias.md).
- [Comparação dos sete cenários](outputs/nitrogenio/inicio_30dias/).
- Maturação AOB/NOB independente, crescimento do fitoplâncton dependente de
  estoque inicial/luz/N e desnitrificação dependente de estoque sedimentar.
- Nitrificação acoplada ao OD; novas interações fitoplâncton–OD–pH–alcalinidade
  dependem dos próximos módulos. Sem alterar o térmico ou recalcular a referência
  de 431 dias.

```sh
python run_nitrogen_startup.py
python -m unittest discover -s tests -v
```


## pH V1 — visualização e thresholds (NÃO VALIDADO)

- [Gráfico do ciclo completo](outputs/ph/v1/01_ph_ciclo.png) e [demais gráficos](outputs/ph/v1/).
- [Padrão obrigatório de thresholds, fontes, unidades e limitações](docs/plot_thresholds.md).
- `plot_thresholds.py`: função de plotagem compartilhada. `ph_plots.py`: replotagem dos resultados simulados existentes, sem recalcular o modelo. Arquivos CSV.GZ na pasta de saída contêm somente as colunas de visualização, não dados de campo.

```sh
pip install -r requirements-oxygen.txt
python ph_plots.py
```

As faixas e referências não mudam as equações, os coeficientes ou as séries simuladas. Indicar limites apenas quando fundamentados, distinguindo referência de literatura e meta operacional, e preservar o eixo temporal da temperatura. Validação depende de medições reais futuras.

## Premissa construtiva permanente — geomembrana

Os tanques reais que o Fish Digital Twin deve representar são impermeabilizados por geomembrana. Portanto, a água não está em contato direto com o solo natural do fundo ou das paredes. Não incluir troca química direta água–solo, dissolução de minerais do terreno ou infiltração pelo fundo/paredes na condição nominal de geomembrana íntegra. A geomembrana não elimina o acúmulo de resíduos orgânicos (fezes e matéria orgânica), biofilme ou sedimento depositado sobre o revestimento; esses processos de respiração, mineralização e desnitrificação continuam relevantes. Carbonatos dissolvidos na água de abastecimento ou provenientes de manejo registrado também continuam relevantes. A V1 do pH já não inclui interação mineral explícita com o solo; os parâmetros sedimentares e de renovação dos modelos existentes deverão ser verificados com dados de campo para esse tipo de tanque. Este registro não altera os códigos, coeficientes ou resultados já simulados.
