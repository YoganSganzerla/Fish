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

## Premissas de escopo — temperatura, OD e trocas gasosas

- Cenário nominal sem precipitação pluviométrica: não contabilizar entrada de chuva, resfriamento, diluição, transbordamento ou eventos de mistura causados por chuva. Não pressupor que chuva seja necessariamente benéfica ou que os resultados sejam conservadores em eventos meteorológicos extremos. Manter as demais forçantes existentes (radiação, vento, temperatura do ar, umidade e renovação do córrego).
- Desprezar a transferência térmica pela geomembrana e pelo terreno no balanço nominal; esta é uma simplificação, não uma afirmação de isolamento térmico físico perfeito.
- Não adicionar modelos de mistura por convecção natural ou circulação hidrodinâmica provocada pelos aeradores nesta etapa. Manter o termo de mistura pelo vento já existente. Usar a temperatura média do tanque como variável de referência dos módulos acoplados; os seis perfis verticais existentes são diagnósticos não validados, e a inversão térmica persistente observada na revisão não deve ser interpretada como previsão física confiável da temperatura por profundidade.
- Modelar o OD como concentração homogênea nos 4.800 m³, sem resolução de diferenças locais. O aerador é representado pelo fluxo de O₂ na equação de transferência gasosa existente (assinado em relação à saturação), e não por uma equação de mistura ou circulação. A homogeneidade é hipótese do modelo, a verificar com medições em posições e profundidades distintas.
- Preservar o balanço de CO₂ do pH V1, inclusive a possibilidade de transferência gasosa mecânica e natural. A aeração pode remover CO₂ quando há excesso em relação ao equilíbrio atmosférico, mas sua eficiência não é necessariamente igual à de O₂. O coeficiente mecânico de CO₂ permanece uma aproximação sujeita a análise de sensibilidade e calibração; não presumir degaseificação garantida ou calibrá-lo para obter pH desejado.

Referências para as limitações: https://ask.ifas.ufl.edu/publication/FA002 (chuva/nebulosidade e OD); https://pubs.usgs.gov/publication/70043555 (transferência de CO₂ dependente do tipo de aerador). Premissas aprovadas para limitar o escopo da simulação nominal; não modificam os códigos ou resultados atuais e não dispensam validação em condições reais.

## Visualização interativa — temperatura

- [Gráfico interativo (HTML)](outputs/temperatura/interativo/index.html): baixe e abra no navegador (a versão do repositório requer internet para carregar Plotly.js).
- [Documentação e regeneração](visualizacao/README.md).
- Média diária, zoom, períodos, dados horários, faixa de referência de 26–32 °C e exportação CSV/PNG. A fonte continua sendo `resultados_digital_twin.csv`, sem recalcular o modelo e sem exibir perfis por profundidade não validados.
- Dia 1 corresponde a 31/12/2028, início do ciclo térmico sintético existente no CSV; não representa a data atual nem uma data real de cultivo.

## Visualização interativa — oxigênio dissolvido (OD)

- [Gráfico interativo OD (HTML)](outputs/oxigenio/interativo/index.html): baixe e abra no navegador; a versão do repositório requer internet para carregar Plotly.js.
- [Documentação, rastreabilidade e regeneração](visualizacao/od_README.md).
- Cenário nominal isolado, sem nitrificação acoplada; 431 dias, 41.376 intervalos de 15 minutos. Média e extremos diários, limites de 5 e 3 mg/L, períodos com/sem luz, painel opcional dos aeradores, datas sintéticas e exportação CSV/PNG. Nenhum modelo ou resultado original foi alterado.

## Digital Twin de fitoplâncton e clorofila-a V1 — NÃO VALIDADO

- [Gráfico interativo](outputs/fitoplancton/v1/index.html) (baixe e abra no navegador; Plotly.js pela CDN).
- [Modelo, dados e documentação](fitoplancton_v1/README.md), [indicadores diários](outputs/fitoplancton/v1/indicadores_diarios.csv), [comparação dos quatro cenários](outputs/fitoplancton/v1/comparacao_cenarios.csv).
- Estado algal conservativo de N, clorofila e biomassa C estimadas, atenuação da luz na coluna, água de entrada com/sem algas; acoplamento N–OD–pH da referência PH V1, sem duplicar fotossíntese. Simulações de 431 dias, 15 min, sem calibração com dados reais.
- Cópia versionada das dependências da referência em `fitoplancton_v1/base/`, sem sobrescrever modelos anteriores. Template de medições reais e comparador de calibração/validação incluídos; não se presume sobrevivência nem se ajustam taxas para forçar concentrações adequadas.
