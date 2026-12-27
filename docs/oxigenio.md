# Módulo de oxigênio dissolvido (OD) — V1.1
**Estado: NÃO VALIDADO. Simulação de engenharia, sem controle de hardware.**

## Escopo e proveniência
O usuário confirmou tanque de 150 × 16 × 2 m, 2.400 m², 4.800 m³, renovação de 10%/dia (20 m³/h), tilápia-do-Nilo, 72.000 juvenis de 30 g, abate a 1.000 g, 26 aeradores de pás duplas Trevisan de 2 cv. A massa inicial é 2.160 kg; a máxima teórica, sem mortalidade, é 72.000 kg (15 kg/m³). A taxa máxima planejada é 30 peixes/m². A profundidade e a vazão ficam bloqueadas por coerência térmica.

O modelo térmico existente é intocado. O arquivo `resultados_digital_twin.csv` (8.760 registros, passo 1 h, SHA Git de referência a63f61deaa8e3f5a8b4776766b4b8d3e3a182e5a) fornece T média, T do córrego, radiação e vento. Entre horas, interpola-se linearmente. O ciclo de 365 dias é repetido para cultivos mais longos; as datas do CSV são um calendário sintético (começo em 2028-12-31). A data real do povoamento não foi fornecida. Não se alteram equações, parâmetros, arquivos ou saídas térmicas; os cenários de insolação afetam apenas a fotossíntese do OD, e não o calor da água.

Premissas de campo não medidas: mistura perfeita de uma camada, volume fixo, renovação contínua, ausência de mortalidade na projeção de carga, água doce, sem variação real de pressão. Não representa bolsões anóxicos, fluxo local, estratificação de OD, pane elétrica real ou sobrevivência. Não usar como dimensionamento certificado ou comando de PLC.

## Equações e parâmetros
As unidades internas são kg O₂, kg O₂/h, m³ e horas. C = OD em mg/L = g/m³; M=V*C/1000 kg. Para o tanque, 1 mg/L = 4,8 kg O₂.

| Termo | Equação | Proveniência |
|---|---|---|
| Saturação | Benson & Krause: exp(-139.34411+1.575701e5/Tk−6.642308e7/Tk²+1.243800e10/Tk³−8.621949e11/Tk⁴) | USGS [1]; 0–40°C, água doce |
| Pressão | P/P0=(1−2.25577e-5*z)^5.25588; Cs=C0*(P/P0−u/760)/(1−u/760), u=10^(8.10765−1750.286/(235+T)) | Atmosfera padrão troposférica [2], vapor USGS [1]; correção ideal aproximada, termo não ideal omitido; z=333 m da sede, não altitude medida no tanque [3] |
| Reaeração natural | k600=(2.07+0.215*U^1.7)/100 m/h; k_n=k600*(Sc/600)^−0.5/depth; Sc=1800.6−120.1*T+3.7818*T²−0.047608*T³ | Cole & Caraco (1998) [4], EPA WQEM (2023) [5]. Vento do CSV utilizado como proxy U10, altura não verificada; lei de lago adotada como aproximação |
| Aeração mecânica | OTR=n*SOTR*alpha*1.024^(T−20)*(Cs−C)/9.09; SOTR=SAE_proxy*potência_nominal_eixo | Boyd (1998), Eq. 12 e tabela 3 [6]. Fluxo assinado: acima da saturação, transferência negativa; não confundir SAE/SOTR padronizados com OTR de campo |
| Renovação | Q*(C_in−C)/1000 kg/h; C_in=f_in*Cs(T_córrego) | Conservação de massa; **f_in=0.8 hipótese**, nenhum OD de entrada medido |
| Fotossíntese bruta | P=V/1000*pmax*I/(I+KI) | Família de resposta saturante à luz, mecanismo apoiado por FAO [7]; **pmax=0.65 mg/L/h e KI=100 W/m² são hipóteses não calibradas**, não coeficientes transferidos da FAO. I é radiação global, proxy de PAR; P=0 sem luz. Fitoplâncton dinâmico adiado |
| Respiração de peixes | R=B*r(W,T)/1e6 kg/h; r=mg O₂/kg peixe/h | Kim & Cho (1999) [8], valores do estudo para 4, 40, 120 e 400 g e 20, 25 e 30°C. Interpolação log-log em peso, log-linear em T; extrapola acima de 400 g e 30°C, marcada no CSV. Sem extrapolar como dado medido. Multiplicador de sensibilidade padrão 1 |
| Respiração de fundo | Rw=V/1000*0.06*1.8^((T−25)/10) | Taxa **hipotética** em mg/L/h na referência 25°C; Q10=1.8 selecionado dentro da faixa 1.5–2 de Boyd (1973) [9] |
| Sedimentos | Rs=area/24000*1.5*1.8^((T−25)/10) | 1.5 g O₂/m²/dia a 25°C, **hipótese** dentro da faixa medida 0.39–3.39 em outros viveiros FAO [10]. Q10 proxy da respiração |
| Resíduos da ração | L+=(ração*0.20); demanda potencial=L*(1−exp(−0.35*Q10*dt/24))/dt; L-=consumo real | Pool de carga orgânica em kg O₂ equivalente, **rendimento residual 0.20 kg O₂/kg ração e decaimento 0.35/dia a 25°C são hipóteses**, não FOD total de Boyd. FOD inclui respiração, matéria orgânica e nitrificação [11]; aplicar FOD integral junto à respiração dos peixes contaria demanda duas vezes. Nitrificação explícita será integrada no módulo nitrogenado; não há balanço de N nesta versão. Não se simula sedimentação/exportação de L separadamente |
| Ração / crescimento provisório | F=B*feed_rate(W)*temperature_feed_factor(T_diária); ganho=(ração/FCR(T))*density_factor | Chamadas às funções de `tilapia_growth_model_v2.py`, atualizadas somente para continuidade da taxa por peso e do FCR. Frações originais 3,5/2,5/1,8/1,2% da biomassa/dia agora ligadas por transições contínuas (veja abaixo); fator exp(-((T−29)/4.5)^2); FCR base 1.20/1.35/1.55/1.70 interpolado pela mesma regra +0.01*(29−T)^2. Coeficientes herdados NÃO validados pelo usuário; mortalidade omitida, todos iguais, qualidade da água diferente de OD não considerada. Ração repartida às 08,13,18h conforme exemplo existente em simulate_sensors_v2.py. Projeção nominal mesmo sob OD baixo para revelar insuficiência, opcionalmente suspender ração em OD baixo via `--limitar-racao`. No teste fixo de 72 t, peso mantido e ração calculada sem limite de ganho; não é regime de manutenção comprovado. |

### Equipamentos
[Aerador de Pás Duplo Trevisan](https://www.trevisan.ind.br/produtos/aquicultura/aerador-de-pas-duplo-trevisan) indicado pelo usuário. Não foi possível confirmar a ficha de desempenho/SOTR do fabricante: não atribuímos SAE 2.2 ao modelo Trevisan. Boyd [6] reporta faixa 1.1–3.0 kg O₂/kWh, média 2.2 para aeradores elétricos de pás. O usuário aprovou 2.2 kg O₂/kWh como proxy central, não como dado Trevisan medido. Usamos a média multiplicada pela potência nominal DE EIXO (2 cv × 0.73549875 = 1.471 kW), como **proxy conservadora de SOTR** 3.236 kg O₂/h/equipamento em condição padrão; não é ensaio do produto nem SAE elétrica medida. Alpha=0.94, média de viveiros de Shelton & Boyd conforme relatado em [12], não medição local. Rendimento elétrico de 85% é **hipótese** (não fator de potência e não comprovado); potência absorvida estimada 1.731 kW/unidade e 45.0 kW para 26 ligados. Potência nominal total de eixo 38.25 kW. Energia é estimativa e não inclui alimentadores, bombas, partida, perdas de transmissão externas ou custo.

### Integração e controller virtual
dC/dt = a − k*C, em que k = k_n + n*k_m + Q/V. Os termos constantes têm os fluxos de saturação, entrada, fotosíntese e demandas. A solução analítica exata a coeficientes constantes em cada intervalo evita instabilidade dos termos de transferência. A previsão usa horizonte de 30min (hipótese de projeto). A cada 15min, testa inteiros entre 0 e a quantidade disponível e seleciona o mínimo que projeta OD >= 5 mg/L. Se não bastar, usa todos disponíveis e sinaliza insuficiência. Histerese de 0,15 mg/L para redução de estágio. Pode atuar durante o dia ou a noite; fotossíntese reduz necessidade sem forçar desligamento por horário. Não há atribuição física de unidades, intertravamentos, alternância por horas de motor, controle de partida ou confirmação por sensores; somente quantidade, início, fim e duração de cada janela. Não conecte ao PLC.
Limiares 5 mg/L (meta/alerta) e 3 mg/L (alerta crítico de cenário) são escolhas preliminares informadas pela revisão [13], não limites de segurança certificados. O controlador usa apenas a projeção do modelo. Tempo em alerta conta intervalos tocando o limiar, aproximação conservadora com resolução de 15min. Déficit de demanda = oxigênio que não pode ser oxidado/respirado quando C chega a zero; o algoritmo conserva massa em vez de cortar valores negativos ocultamente. O resíduo numérico é reportado. C pode superar Cs; a reaeração/aeração então removem oxigênio em vez de aplicar teto artificial.

## V1.1 — continuidade da alimentação e do FCR

A V1 aplicava uma taxa constante em cada faixa e trocava abruptamente aos
100, 300 e 700 g. A correção altera a lei usada pelo crescimento e consumo
de O₂, não os pontos do gráfico a posteriori. As quatro taxas de alimentação
e quatro FCR originais permanecem os patamares da curva. Uma transição
contínua de primeira derivada (C1) é centrada em cada limiar w*=100, 300,
700 g. Tomamos a faixa w*/√2 a w*√2 (70,7–141,4 g; 212,1–424,3 g;
495,0–989,9 g). Esta largura é uma **hipótese matemática de engenharia**,
não referência biológica ou ajuste de dados. Foi escolhida de forma que
a ração absoluta W*r(W) não diminua com o peso a temperatura e população
constantes usando as taxas originais. A transição em log(peso) evita dar
a mesma largura em gramas para juvenis e adultos:

- u = clip((ln(W/w*) + ln(√2))/(2 ln(√2)), 0, 1)
- h = 3u² − 2u³
- r(W) = exp((1−h) ln(r_anterior) + h ln(r_seguinte))

A mesma interpolação positiva é aplicada ao FCR base. Fora das três
regiões de transição os patamares são inalterados. A curva térmica,
o fator gaussiano de alimentação e a correção térmica do FCR não foram
alterados. Portanto, a ração total pode subir ou descer gradualmente
durante o cultivo conforme a temperatura influencie o apetite.

O último dia mantém o limite de ração idealizado necessário para atingir
1.000 g, sem ultrapassar o alvo. O CSV distingue:
- `racao_referencia_kg_dia`: ração equivalente para um dia completo,
  antes do corte de abate;
- `racao_prevista_kg`: ração programada após eventual redução de abate;
- `racao_fornecida_kg`: ração de fato aplicada na simulação, incluindo
  eventual restrição por OD baixo;
- `ajuste_abate_kg`: diferença entre a referência e a quantidade programada.

O gráfico de ciclo mostra a referência contínua e destaca com um ponto
a quantidade fornecida no dia final, se houver corte. O balanço de OD e o
acumulado de ração utilizam a quantidade fornecida, nunca a taxa ilustrativa.
As curvas de alimentação e FCR V1/V1.1 podem ser comparadas em
`05_curvas_alimentacao.png`. Os CSVs e imagens históricos do crescimento isolado V2.1 não foram
regenerados nesta etapa; os resultados atualizados são os do módulo OD.
O modelo permanece provisório e não validado;
a mudança modifica os resultados de crescimento, consumo de ração e
aeração, que devem ser recalculados por toda a duração do ciclo.

## Execução
Python 3.10+ com NumPy, pandas e Matplotlib. Testado em Python 3.12.16; bibliotecas 2.3.5, 2.2.3 e 3.10.8, respectivamente.

```bash
pip install -r requirements-oxygen.txt
python dissolved_oxygen_model.py
python dissolved_oxygen_model.py --config config/oxigenio_exemplo.json --output outputs/oxigenio/meu_cenario
python dissolved_oxygen_model.py --solar 0.25 --sae 1.1 --output outputs/oxigenio/baixa_eficiencia
python dissolved_oxygen_model.py --inicio-ciclo 90 --limitar-racao --output outputs/oxigenio/cenario_outono
python run_oxygen_scenarios.py
python -m unittest discover -s tests -p test_dissolved_oxygen.py -v
```

As saídas incluem série de 15 min, resumo diário, agenda compactada de acionamentos com quantidade/duração e energia, parâmetros efetivamente executados, diagnóstico JSON e cinco PNGs. **Os horários do cenário não são datas operacionais reais.** As séries densas são geradas localmente, não versionadas por padrão. O CSV de agenda e o resumo diário de referência são versionados, juntamente com os gráficos e comparação de cenários. 
Campos `aerador_horas` = quantidade × duração; por exemplo, 10 aeradores por 2 h = 20 aerador-horas. Luz vs sem luz usa radiação >0 no CSV (não horário fixo).

## Padrão dos gráficos

Conforme orientação do usuário, todos os gráficos temporais do módulo que dependem da temperatura da água incluem um painel térmico alinhado. Os gráficos 01, 03 e 04 usam a média diária da água (a mesma entrada para alimentação e crescimento); o gráfico 02 usa a temperatura no início de cada passo de OD de 15 minutos. A curva paramétrica 05 mantém 29 °C explicitamente indicada para a comparação de quantidade de ração a temperatura constante; as curvas de taxa e FCR base são, por definição, independentes de T antes da correção térmica. Nenhuma equação ou saída de dados é modificada apenas para visualização.

## Validação e limites
Nenhuma medição real foi fornecida nesta fase; todas as saídas são identificadas como NÃO VALIDADO. O módulo térmico é uma entrada fixa, não prova de validade do módulo OD. A importação opcional `--medicoes caminho.csv` aceita `data;od_mg_L` com datas coincidentes e decimal vírgula; calcula RMSE/viés no conjunto informado e contabiliza pares, não calibra nem declara validação independente. Quando dados reais existirem, alinhar calendário, altura do vento, sensores e histórico de aeração/ração, ajustar parâmetros em período de calibração e avaliar em outro período cronologicamente separado. Definir critério com o usuário. Antes de dimensionar equipamentos, exigir ensaio ou ficha de SOTR/SAE do Trevisan, OD de entrada, medições diurnas/noturnas, consumo energético, biomassa real e evolução da matéria orgânica. Os cenários de SAE e radiação destinam-se a mostrar sensibilidade, não probabilidade; temperatura é fixada deliberadamente para não violar a modelagem térmica. O teste de biomassa fixa de 72 t dura 21 dias próximo ao período mais quente com carga residual inicialmente zero; primeiros dias são transitórios. O modelo não prevê mortalidade nem garante capacidade real.

## Referências
1. USGS, Office of Water Quality Technical Memorandum 2011.03, Benson & Krause (1980/1984): https://water.usgs.gov/water-resources/memos/documents/WQ.2011.03.pdf
2. NASA Glenn Research Center, modelo de atmosfera padrão (troposfera): https://www.grc.nasa.gov/www/k-12/airplane/atmosmet.html
3. IPARDES, Aniversário de Palotina, altitude da sede IBGE 333 m: https://www.ipardes.pr.gov.br/Evento/Aniversario-de-Palotina
4. Cole & Caraco (1998), relação k600 de vento em lago, reproduzida em Dugan et al./modelos de troca gasosa: https://bg.copernicus.org/articles/16/3297/2019/
5. US EPA (2023), Water Quality Eutrophication Model Modeling Framework, equação de Schmidt em água doce: https://www.epa.gov/system/files/documents/2023-09/WQEM_Modeling_Framework.pdf
6. Boyd, C.E. (1998), Pond water aeration systems, Aquacultural Engineering 18, 9–40; tabela 3 e Eq. 12: https://www.ecowin.org/pdf/documents/Boyd%201998%20pond%20aeration%20systems.pdf
7. FAO, Improving Pond Water Quality, seção 2.5: https://www.fao.org/fishery/docs/CDrom/FAO_Training/FAO_Training/General/x6709e/x6709e02.htm
8. Kim & Cho (1999), estudo de consumo de oxigênio de Oreochromis niloticus por peso e temperatura, Journal of Aquaculture 12(3), 247–254, resumo e tabela de valores: https://www.dbpia.co.kr/journal/articleDetail?nodeId=NODE00684703
9. Boyd (1973), The Chemical Oxygen Demand of Waters and Biological Materials from Ponds: https://doi.org/10.1577/1548-8659(1973)102%3C606:TCODOW%3E2.0.CO;2
10. FAO, Guidelines for Monitoring of Productivity in Fish Ponds: https://www.fao.org/4/AC235E/AC235E00.htm
11. Boyd, Calculating the Feed Oxygen Demand (FOD) of Aquafeeds: https://li01.tci-thaijo.org/index.php/JFE/article/view/81392
12. CMFRI Special Publication No.22, capítulo 5.7, pond oxygen transfer (Shelton & Boyd): https://eprints.cmfri.org.in/3264/1/Special_Publication_No_22.pdf
13. Effect of environmental factors on growth performance of Nile tilapia (2022), revisão de OD: https://pmc.ncbi.nlm.nih.gov/articles/PMC9640449/
