# Fish — qualidade da água V2 (diagnósticos integrados)

**Simulação não validada.** Dia 1 = 31/12/2028 (calendário sintético); ciclo nominal de 431 dias, 41.376 intervalos de 15 minutos. Tanque com geomembrana, 4.800 m³, 72.000 tilápias, 26 aeradores de 2 cv, renovação de 10%/dia. Hipóteses de mistura homogênea e de ausência de contato água-solo e chuva mantidas. Não se modela mortalidade ou redução de crescimento por toxicidade, nem se presume que o ciclo real seja seguro.

## O que mudou

A cinética de `fitoplancton_v1` já fecha N, OD, DIC, alcalinidade e pH conjuntamente. A classe `QualityBalance` usa esse mesmo balanço, sem somar novamente fotossíntese ou consumo biológico, sem alterar parâmetros para reduzir concentrações. O novo diagnóstico verifica a especiação no pH e temperatura **finais** de cada intervalo:

- TAN = NH3-N + NH4-N (mg N/L); NH3 = TAN × f × 17/14, NH4 = TAN × (1 − f) × 18/14.
- f = 1/(1 + 10^(0,09018 + 2729,92/(T + 273,15) − pH)), válida no domínio térmico da função herdada.
- TAN de referência (mg N/L) = 0,05 × 14/17 / f. Aumentar pH e temperatura aumenta f e reduz a referência TAN.
- NO2 em mg NO2/L = NO2-N × 46/14; NO3 em mg NO3/L = NO3-N × 62/14.
- Exportação de todos os estados, fluxos, atividade AOB/NOB, resíduos de conservação e indicadores, incluindo CO2 livre, DIC, bicarbonato e alcalinidade. Não se assume pH fixo. pH responde ao equilíbrio carbonato, CO2 e alcalinidade; N reage à disponibilidade de O2, assimilação algal e temperatura. Troca gasosa de CO2 por aeradores é hipótese herdada.
- P ainda é fator prescrito, e zooplâncton/bactérias heterotróficas não são populações medidas individualmente. Não se introduz transferência com minerais do solo.

## Critérios de triagem (herdados)
NH3 0,05 mg NH3/L; NO2 0,50 mg NO2/L; NO3 10 mg N/L (=44,29 mg NO3/L); pH 6,5–8,0; OD alerta 5 e crítica 3 mg O2/L; temperatura de referência 26–32 °C. Não são limites universais de toxicidade: dependem de espécie, estágio, exposição e química. Em NH4, clorofila, CO2, alcalinidade, DIC e biomassa não há limite validado nesta versão. Horas sinalizadas são contagem de intervalos de 15 min, não integral de duração contínua; OD usa o mínimo do intervalo, demais critérios usam o fim de intervalo. No painel, faixa diária mínimo–máximo de OD e pH inclui extremos do intervalo; demais valores são amostras finais. TAN de referência diário é média de referências instantâneas, não limiar fixo nem substituto da triagem de 15 min.

## Reproduzir

A partir da raiz do repositório, usando as dependências Python da referência (numpy/pandas):
```sh
python qualidade_agua_v2/executar.py --termico resultados_digital_twin.csv --workers 4
python qualidade_agua_v2/gerar_grafico.py
python -m unittest discover -s qualidade_agua_v2/tests -v
```
O térmico deve ter SHA-256 `ba174af21bf05ffcc6e94c3f44150e153f2599ad3f6fd49db4531f67f3e5e2b0`; não recalcular nem substituir silenciosamente. O parâmetro opcional `--regressao` recebe a pasta de séries completas do fitoplâncton V1; os quatro cenários reproduziram todos os 48 campos anteriores comuns (incluindo datas; tolerância numérica 2e-8). Testes unitários verificam conservação NH3-N+NH4-N, conversões, monotonicidade e limite dinâmico. Não é validação em tanque real. O relatório diário comprimido e resumo são publicados; os CSV integrais de 15 min são gerados localmente pelo código. Painel interativo usa Plotly.js 2.30 (MIT); versão CDN exige internet; gerador admite JS local e avisos de licença. Ciclo diário para quatro cenários, resolução de 15 min no principal `luz_media`. CSV do painel arredondado, não substituir dados integrais de análise. 

## Validação de campo

Use `template_medicoes.csv`, registando data real, dia correspondente do ciclo, hora local (15 min) e período `calibracao` ou `validacao`. O comparador não interpola nem calibra. Células sem medição podem ficar vazias; verificar se o instrumento/laboratório reporta massa da espécie ou massa de N. Data 00:00 inicial não é fim de intervalo, assim o primeiro par só existe a partir de 00:15; a data real deve corresponder ao dia e horário declarados.

```sh
python qualidade_agua_v2/comparar_campo_qualidade.py --medicoes medicoes.csv --serie outputs/qualidade_agua/v2/serie_luz_media.csv.gz
```

## Resultado e limitações

No cenário de luz média, NH3 atingiu 0,141489 mg/L; NO2 1,186795 mg/L; NO3-N 28,299112 mg/L; pH 7,19505–8,13907; OD mínimo 4,703796 mg/L. Assim, os nitrogenados ainda ultrapassam a triagem; não é correto concluir que o tanque real reproduz esses valores ou que a população morrerá. Não foi feita calibração artificial. Próximo passo: medir concentrações da água de entrada/saída, alcalinidade, clorofila-a, fósforo, cloreto, carga de sólidos/retirada de lodo, atividade de nitrificação/desnitrificação, e comparar a dinâmica com ração, biomassa, renovação e OD. O balanço de fluxos de todo o ciclo permite distinguir transferência interna (nitrificação e assimilação) de saída definitiva (renovação e desnitrificação).

Referência de química: US EPA, [Ammonia](https://www.epa.gov/caddis/ammonia), efeito de pH e temperatura sobre a fração NH3.

## Sensibilidade — 26 × 28 aeradores

Cenário adicional solicitado: 28 unidades de 2 cv (26 continua cenário padrão e referência). Somente a capacidade instalada foi variada; a validação admite até 28. A lógica de acionamento por demanda, parâmetros de transferência por unidade, renovação, térmico, lote, cinética e limites de triagem são idênticos. Comparação para quatro cenários de fitoplâncton, cada um com datas, 41.376 intervalos, temperatura, peso e ração idênticos (verificados campo a campo pelo comparador).

```sh
# Gera as duas séries completas; a pasta da referência não é substituída pelo cenário 28.
python qualidade_agua_v2/executar.py --termico resultados_digital_twin.csv --workers 4
python qualidade_agua_v2/executar.py --termico resultados_digital_twin.csv --aeradores 28 --workers 4
python qualidade_agua_v2/comparar_aeradores.py
```

[Comparativo interativo e arquivos de resumo](../outputs/qualidade_agua/v2/aeradores_28/): mínimos/médias/máximos para ambos os cenários, 15 min no principal e diário nos quatro cenários. Potência elétrica estimada instalada passa de 45,00 para 48,46 kW (7,69%). No cenário luz média: mínimo OD 4,703796 → 4,866471 mg/L; intervalos sinalizados OD < 5 mg/L 962 → 443,25 h; energia simulada 176.002,26 → 179.648,60 kWh (+2,07%); capacidade insuficiente na previsão do controlador 941,50 → 430,75 h; 1.207,75 h com mais de 26 unidades acionadas. NH3 máximo 0,141489 → 0,141948 mg/L; TAN máximo 8,641506 → 8,461571 mg N/L; NO2 máximo 1,186795 → 1,184847 mg/L; NO3-N máximo 28,299112 → 28,422567 mg N/L. A diferença de NH3 é consistente com o ligeiro aumento da fração não ionizada (incluindo remoção de CO2 por aeradores, hipótese não calibrada), apesar da menor TAN. Nitrogenados continuam fora da triagem; aumento de OD não equivale a remoção de N. A modelagem não prevê mortalidade nem valida desempenho de equipamentos reais. Energia é proxy (SAE/eficiência presumidos), não medição. O painel compara a referência de 26 com o cenário de 28, sem alterar a referência antiga; exporta séries arredondadas. Horas de capacidade insuficiente são intervalos sinalizados pela previsão de 30 minutos, não duração observada de déficit; horas OD < 5 igualmente contam intervalos sinalizados. 
