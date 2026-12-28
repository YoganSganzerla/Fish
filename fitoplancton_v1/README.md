# Fitoplâncton e clorofila-a V1 — NÃO VALIDADO

Objetivo: estimar a biomassa algal e a clorofila-a para comparação futura com sensores, preservando o balanço de N e o acoplamento OD–pH da referência PH V1. Sem ajustar parâmetros para obter resultados aceitáveis. A série térmica existente (SHA-256 `ba174af21bf05ffcc6e94c3f44150e153f2599ad3f6fd49db4531f67f3e5e2b0`) é usada sem recalcular a temperatura; geometria 150 × 16 × 2 m, 72.000 tilápias, 26 aeradores e renovação 10%/dia, passo 15 min. Datas sintéticas: 31/12/2028 a 06/03/2030. Ciclo nominal 431 dias; não é previsão de sobrevivência sob estresse químico.

## Modelo

- Um único estado biológico: estoque de N no fitoplâncton (kg N). Concentração N = estoque/(V/1000) em mg N/L. C:N = 106×12/(16×14) kg C/kg N (Redfield, hipótese); C em mg C/L; biomassa seca estimada por C/0,45 (fração C da matéria seca assumida). Clorofila-a (µg/L) = 1000 × mg N/L ÷ 13 (razão N:clorofila da referência, não medição). O estoque inicial de 1,248 kg N equivale a 20 µg/L de clorofila-a e 1,477 mg C/L, ou 3,281 mg/L de matéria seca estimada.
- Crescimento com temperatura Q10, luz, TAN + nitrato, limitação residual e capacidade efetiva de 6,24 kg N, herdados da referência; a capacidade não é limite físico/sanitário. Assimilação limitada pelo N disponível e DIC. Crescimento zero sem luz e sem estoque. Perdas por retorno à matéria orgânica e sedimentação (cineticas herdadas), renovação homogênea com entrada algal configurável. Não há novo compartimento de zooplâncton; consumo por zooplâncton não é separado das perdas agregadas.
- Novo modelo óptico: I(z) = I0 exp(-kz), k = k_fundo + k_algas × clorofila-a. Média em profundidade de I/(K+I), com K = 100 W/m², H = 2 m: [ln(1+I0/K) − ln(1+I0 exp(-kH)/K)]/(kH); quando k=0, recupera a função anterior. Um único estado algal homogêneo; não é modelo de perfis de biomassa. A radiação solar de onda curta é proxy de PAR como no modelo anterior; coeficientes k são hipóteses de sensibilidade, e a limitação residual 0,7 foi mantida como fator não explicado (recalibrar para evitar sobreposição com luz). O modelo óptico não altera o modelo térmico.
- Referência: k_fundo=0, k_algas=0 e entrada zero. Atenuação: 0,5 m⁻¹ e 0,01 m²/mg clorofila-a; entrada zero. Entrada de algas: mesmos coeficientes e hipótese de 20 µg/L na água do córrego (0,26 mg N/L). Maior atenuação: 1,5 m⁻¹ e 0,02 m²/mg, entrada zero. Nenhuma dessas hipóteses é uma condição medida.
- Mantém-se o cálculo de fotossíntese associada à formação de biomassa e respiração de manutenção da referência PH V1: a produção empírica de OD V1 é **substituída**, não somada. Formação de O2 associada à assimilação de TAN/nitrato e remoção de DIC, consumo de O2 e produção de CO2 por respiração, nitrificação com competição por O2 e alcalinidade. Não se modela ainda toda a fotossíntese bruta (fixação/respiração de reservas de C independentes do N) nem um balanço completo de C da biomassa/zooplâncton.
- P reativo: opção de sensibilidade com concentração prescrita e fator Monod de P (desativada nos quatro cenários, para não inventar um balanço de P); futura implementação deve incluir P da ração, excreção, mineralização, sedimentação e renovação. Ficocianina, turbidez e zooplâncton são variáveis para medição posterior, não saídas fictícias.
- Por passo: Δ N_algas = assimilação TAN/NO3 − retorno orgânico − deposição + entrada − efluente. Balanços N, O2, DIC, alcalinidade e COD herdados; acrescentado resíduo independente do estoque algal.

## Resultados (hipóteses, não metas)

| Cenário | Clorofila média (µg/L) | Clorofila máxima (µg/L) | OD mínimo (mg/L) | Horas OD <5 mg/L |
|---|---:|---:|---:|---:|
| pH V1, sem atenuação explícita | 13,405 | 36,853 | 4,672 | 886,25 |
| Atenuação, entrada sem algas | 4,437 | 22,068 | 4,704 | 962,00 |
| Atenuação + 20 µg/L na entrada | 22,804 | 34,305 | 4,671 | 953,00 |
| Maior atenuação, entrada sem algas | 0,542 | 20,000 | 4,704 | 963,75 |

Atenção: o cenário isolado de OD anterior (mínimo 5,002 mg/L) não é comparável como se apenas o fitoplâncton tivesse mudado; nesta versão há demanda de nitrificação e outros processos acoplados de pH V1. Os cenários de fitoplâncton mantêm o mesmo pH V1, e o comparador sem atenuação reproduziu a série original de 41.376 pontos (OD, pH, NH3, clorofila, aeradores, produção e respiração algal, tolerância 10⁻⁸). Nenhum cenário ficou abaixo de 3 mg/L, porém há horas abaixo de 5 mg/L e compostos nitrogenados acima da triagem existente. Não concluir que o tanque real terá tais valores. A queda quase a zero sem entrada algal demonstra sensibilidade à luz, taxas de perdas e renovação, não confirmação de extinção biológica real. Medir clorofila da água de entrada, a transparência e a atenuação óptica. A faixa descritiva de clorofila 50–200 µg/L relatada em outros viveiros não é threshold de sobrevivência.

## Calibração futura

Template vazio em `config/medicoes_campo_template.csv`, sem dados inventados: clorofila-a calibrada em laboratório (e fluorescência bruta), biomassa C/seca por método documentado, OD, pH, NH3, fotossíntese/respiração (campanhas de balanço diurno/noturno), radiação e PAR em profundidade, fósforo reativo, ficocianina, turbidez e Secchi. Medir também clorofila e P no córrego. Um sensor de fluorescência não é medida direta de biomassa nem contagem de células; interferências de turbidez/luz e composição algal devem ser estimadas com pares de laboratório e sensor. Comparar por instante relativo ao cultivo, não pela data fictícia: `comparar_campo.py` exige dia do cultivo, hora local (15 min exatos), data real e fase calibração/validação; calcula RMSE, MAE, viés e cobertura sem preencher lacunas ou ajustar o modelo. A simulação inicial não tem observação de fim de passo no minuto 0, logo esse ponto fica sem pareamento. Para validação física futura, usar também série meteorológica/renovação realmente medidas.

## Reprodução e arquivos

O código utiliza uma cópia versionada das dependências PH V1 de referência em `base/`: o branch de trabalho tinha versões diferentes do OD/N raiz e não disponibilizava os módulos PH/eco nas consultas. A cópia preserva os modelos raiz e permite reprodução com o mesmo acoplamento. As funções de crescimento, térmico (entrada CSV) e aeração foram mantidas.

Da raiz do repositório, com as dependências Python numpy, pandas e matplotlib:

```sh
python fitoplancton_v1/rodar.py
python -m unittest discover -s fitoplancton_v1/tests -v
python fitoplancton_v1/gerar_grafico.py
python fitoplancton_v1/comparar_campo.py --medicoes arquivo_real.csv --serie outputs/fitoplancton/v1/serie_luz_media.csv.gz
```

[Gráfico interativo](../outputs/fitoplancton/v1/index.html) (baixe e abra; versão do repositório requer internet para carregar Plotly.js). Visualização diária de vários indicadores, seleção 15 min de clorofila/biomassa, comparação dos cenários, datas, zoom. Detalhe de 15 min usa gzip e requer suporte de navegador a DecompressionStream; valores arredondados a seis algarismos significativos no gráfico, séries CSV originais 10 algarismos. A versão offline embute Plotly.js 2.30.0 com licenças. A lógica da interface foi testada com mock JavaScript; renderização visual em navegador real continua pendente.

[Comparação dos cenários](../outputs/fitoplancton/v1/comparacao_cenarios.csv), [resumo JSON](../outputs/fitoplancton/v1/resumo.json), [configuração](../outputs/fitoplancton/v1/config_executada.json), resumo diário compactado. Execute `rodar.py` para regenerar os CSV de 15 minutos completos.

Fontes metodológicas (não valores específicos do tanque):
- EPA AQUATOX 3.2, capítulo 4: atenuação e autossombreamento, https://www.epa.gov/sites/default/files/2018-09/documents/aquatox_tech_doc_3.2.pdf
- USGS TM 1-D10: fluorescência de pigmentos algais, https://pubs.usgs.gov/publication/tm1D10/full
- Water Quality for Pond Aquaculture: valores descritivos de clorofila-a em viveiros, https://freshwater-aquaculture.extension.org/wp-content/uploads/2019/08/Water_Quality_for_Pond_Aquaculture.pdf
