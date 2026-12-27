# Compostos nitrogenados V1 — NÃO VALIDADO

> Documento histórico da V1 publicada (2% de sobras). O padrão executável atual é 0% de sobras, por decisão do usuário; os resultados V1 preservados mantêm 2%, e o comando de cenários V1 usa esse valor explicitamente. A extensão de partida está documentada em [Revisão dos primeiros 30 dias](nitrogenio_inicio_30dias.md).

## Escopo e relação com OD

Tanque homogêneo de 150 × 16 × 2 m (4.800 m³), 72.000 tilápias-do-Nilo de 30 g até 1.000 g, 26 aeradores de pás duplas, 2 cv, SAE proxy 2,2 kg O₂/kWh, renovação de 10% do volume/dia (20 m³/h); dados confirmados pelo usuário. A água é uma única camada; os estoques orgânicos, metabólicos e de sedimento são compartimentos de massa, não camadas térmicas. O CSV térmico original (SHA Git a63f61deaa8e3f5a8b4776766b4b8d3e3a182e5a) é somente lido, com a mesma interpolação e calendário sintético da V1.1 do OD. Nenhuma alteração na lei de crescimento, ração, FCR ou parâmetros/equações térmicos. A referência V1.1 permanece na branch feature/oxigenio-dissolvido, commit 8bc75d3c9725b31f1cf6600896c7ebaffef91271.

- **Isolado**: usa OD, temperatura, ração e crescimento da referência, sem realimentar o OD. O O₂ da nitrificação é uma demanda diagnóstica, não um consumo que já conste do balanço de OD. O comando de cenários compartilha a trajetória original para todas as sensibilidades isoladas.
- **Acoplado**: a extensão opcional de `simulate` insere explicitamente a demanda de O₂ da nitrificação em `Rates` antes da seleção de aeradores. A solução analítica de OD e o controlador não mudam quando N está desabilitado. Se houver anóxia/demanda não atendida, a transformação efetiva de N é multiplicada pela fração de oxigênio realmente atendida (a mesma alocação proporcional usada para os demais consumos de OD). Não há N oxidado sem o O₂ correspondente. O consumo de resíduos de ração anterior representa demanda carbonácea hipotética, não FOD total; mantido separado. Ainda poderá haver sobreposição empírica com respiração de fundo/sedimento (não medidos); investigar essa separação na calibração.
- **Sem equipamentos de remoção forçada**: não existe biofiltro dedicado, stripping, tratamento químico, dosagem de alcalinizante ou remoção mecânica de lodo. A renovação contínua é uma exportação física; aeradores não removem automaticamente N. O modelo não atribui eficiência de stripping ao Trevisan.
- pH constante por cenário (7,5 referência, 7/8/8,5 sensibilidades), sem simulação dinâmica de pH, CO₂, alcalinidade ou fitoplâncton. Os parâmetros iniciais e da entrada de água são zero *como hipótese de referência de água sem N*, NÃO análises laboratoriais. O cenário de referência também não concede crédito a assimilação algal, desnitrificação ou volatilização desconhecidas; portanto é conservador quanto à omissão desses sumidouros, **não um limite superior garantido** (pH, água de entrada, cinética e sedimento são incertos). O uso dos processos naturais opcionais não presume intervenção do produtor.

## Equações, unidades e proveniência

Estados em kg N: TAN A, nitrito I, nitrato J, N orgânico suspenso L, N sedimentado S, N algal P e dois estoques metabólicos G1/G2. Massa de N nos peixes não faz parte dos estoques ambientais; contabiliza-se o incremento a partir da biomassa nominal. Para V=4.800 m³, C (mg N/L) = M (kg N)/(V/1000); 1 mg N/L = 4,8 kg N. A coluna NH₃-N é parte de TAN, não massa adicional. Conversões aproximadas por massas molares inteiras: NH₃ = NH₃-N×17/14; NH₄ = NH₄-N×18/14; NO₂ = NO₂-N×46/14; NO₃ = NO₃-N×62/14. Nas saídas, colunas *_mg_N_L expressam N; *_mg_L, as espécies moleculares/iônicas.

### Alimentação, retenção e resíduos

A cada evento de alimentação de 15 minutos, F = kg efetivamente fornecidos e ΔB = ganho nominal atribuído ao evento = F × fator de densidade / FCR (ou zero no teste de biomassa fixa). O FCR original é tratado como conversão bruta da ração oferecida, já incorporando perdas; não recalculamos o crescimento a partir da ração ingerida, o que duplicaria a correção de desperdício. Soma dos ganhos = crescimento diário anterior.
- N_F = F × PB/6,25 (FAO [1]).
- N_ret = ΔB × PB_corporal/6,25. N_abs = N_F × (1−f_sobra) × D.
- N_sobra = N_F × f_sobra; N_fezes = N_F − N_sobra − N_abs; N_metab = N_abs − N_ret. Se N_ret exceder N_abs, o código rejeita parâmetros incompatíveis em vez de criar nitrogênio. Não se modelam fertilizantes, alimentação natural, mortalidade, fixação biológica ou ureia separadamente.
- PB juvenil 38%, engorda 32%, centrada em 60 g: valores escolhidos dentro das faixas de orientação do Sisteminha Embrapa [2], não formulação de fabricante ou recomendações específicas para 30 peixes/m². Transição smoothstep contínua em log(peso), largura 60/√2 a 60√2 g, decisão matemática de engenharia que evita saltos. Sem mudar massa oferecida.
- PB corpo inteiro 16% matéria úmida: proxy arredondada de El-Wahab et al. [3], tabela 4 (matéria seca ≈26%, proteína da matéria seca ≈61%). Não representa todos os tamanhos/condições; manter ajustável.
- Digestibilidade proteica D=85%: aproximação de engenharia informada pela média estimada de 86,6% de 130 rações brasileiras em Montanhini Neto & Ostrensky [4], não medição desta ração.
- Fração da ração não ingerida=2%: hipótese sem dado local, ajustável. Feces e sobras vão a L, não diretamente a TAN.
- Excreção após a alimentação: G1 recebe N_metab; dG1/dt=−kG1, dG2/dt=k(G1−G2), dA/dt=kG2. k=Q10^((T−25)/10)/6 (h⁻¹). Para um pulso, G1'=G1 exp(−kh), G2'=(G2+G1 kh) exp(−kh); a diferença da soma dos estoques é a liberação de TAN. Pico calculado de 6 h a 25°C; escolha de modelo de engenharia informada pelo pico pós-prandial de 6 h observado por Obirikorang et al. [5], não ajuste da curva desse estudo. Q10=1,8 hipótese para variação do atraso, proxy já usado na respiração do OD. Toda excreção metabólica não retida é atribuída a TAN após atraso, simplificação conservadora quanto a esse aporte. Os estoques transitórios permanecem no encerramento do ciclo; não são exportados como efluente no modelo.

### Mineralização, sedimento e outros processos naturais

Para uma perda de primeira ordem de estoque M, transferência por passo = M×(1−exp(−k h)). Se ocorrerem dois destinos competindo pelo mesmo estoque, usar k_total e distribuir pela fração k_i/k_total.
- L → TAN: k=0,35/dia a 25°C com Q10=1,8, **hipótese** transferida da escala de tempo carbonácea adotada no OD (não corresponde a medição de mineralização de N).
- L → S: 0,8/dia proxy de taxa de sedimentação de algas em Burford & Lorenzen [6], tabela 1 (viveiro de camarão, não material particulado de tilápia).
- S → TAN: 0,06/dia a 25°C proxy de remobilização de sedimento de [6], com Q10=1,8 hipótese. Sem retirada mecânica de sedimento.
- P recebe assimilação de TAN e NO₃: perda de primeira ordem de cada soluto k=u × Q10^((T−25)/10) × I/(I+100)/24 por h. u=0 na referência; 0,15/dia na sensibilidade, **hipótese** de retirada efetiva por luz, não crescimento algal medido, sem alegar coeficiente de [6]. I do CSV (radiação global proxy de PAR). O estoque P retorna a L por 0,10/dia a 25°C (hipótese) e a S por 0,8/dia (proxy [6]); estes dois destinos não atuam no cenário com P inicial e assimilação iguais a zero. O modelo explícito de fitoplâncton/P e as realimentações em fotossíntese/respiração serão tratados depois.
- Desnitrificação NO₃→N₂: k=0 na referência, sensibilidade 0,05/dia a 25°C × Q10, **hipótese efetiva** para zonas anaeróbias do sedimento (não poluição instantânea nem processo dependente diretamente do OD médio da água). Não simula O₂ alcalinidade/equivalente carbono associado; [7] demonstra relevância do processo em outros viveiros.
- Volatilização NH₃: perda natural de A com k=volatilization_nh3_day × fração não ionizada/24. Referência e comparação=0; parâmetro opcional, sem coeficiente de transferência medido nem crédito associado à aeração. Estrutura conceitual [6,8].

### Nitrificação em duas etapas

M_N de substrato no início da reação (após excreção/mineralização etc. no mesmo passo).
- r1 (kg N/h) = (V/1000) × k1 × K1 × C_TAN/(K1+C_TAN) × C_OD/(KO1+C_OD) × fT × fpH/24.
- r2 análoga para C_NO2, k2, K2, KO2. A etapa 2 usa só o nitrito já existente nesse ponto, sem consumir antecipadamente aquele gerado pela etapa 1. Cada fluxo por passo é limitado à massa disponível.
- fT=1,8^((T−25)/10), proxy hipotético da dependência térmica dentro da faixa do CSV. fpH=exp[−(max(7,5−pH,pH−8,0)/0,8)²], curva **hipotética** contínua com patamar ótimo 7,5–8,0 informado pela EPA [9], seção 4.6.1. Não prevê inibição específica por NH₃ ou HNO₂ nem crescimento/aclimatação de nitrificantes. Isso importa principalmente quando se excede muito o domínio de concentração observado; resultados são cenários de estresse, não previsões biológicas de alta concentração.
- Monod duplo conforme estrutura de EPA WQEM [10], mas separado em duas reações. k1=0,15/dia a 25°C: inclinação de primeira ordem para baixa C, ancorada na taxa global n de Burford & Lorenzen [6] em outro tipo de viveiro. k2=0,30/dia: hipótese (2× k1); não são taxas máximas bacterianas medidas. K1=K2=10 mg N/L: **hipótese de capacidade efetiva**; rmax volumétrica = k×K (respectivamente 1,5 e 3 mg N/L/dia a 25°C); não se transfere diretamente a biomassa bacteriana de lodos ativados para viveiro. Testam-se também k1/k2 triplicados e reduzidos a 1/3, com os demais termos fixos. KO1=0,79 e KO2=0,47 mg O₂/L, proxies de lodo ativado convencional da EPA [9], tabela 4-5, sem validação para o tanque. Não há biofiltro dimensionado.
- Etapa 1: NH₄⁺+1,5O₂→NO₂⁻+2H⁺+H₂O. O₂=3,43 kg/kg N oxidado; consumo de alcalinidade=7,14 kg CaCO₃ eq./kg N oxidado.
- Etapa 2: NO₂⁻+0,5O₂→NO₃⁻. O₂=1,14 kg/kg N oxidado. Coeficientes teóricos de oxidação sem síntese celular [9]. Não contabilizar 4,57 integralmente duas vezes. A demanda de alcalinidade é **fluxo estequiométrico**, não concentração residual ou recomendação de dosagem. Não há limitação por alcalinidade disponível nem feedback de pH nesta versão.

### Especiação e renovação

Emerson et al. [11] (água doce, 0–50°C): pKa=0,09018+2729,92/(273,15+T); f=1/(1+10^(pKa−pH)); NH₃-N=f×TAN, NH₄-N=(1−f)×TAN. Usar T interpolada do mesmo passo; pH fixo do cenário. O efeito de pH sobre toxicidade não deve ser interpretado como remoção de TAN.

Renovação homogênea contínua: M'=M+(M_in−M)(1−exp(−Qh/V)), M_in=C_in×V/1000; entrada=Qh×C_in/1000, saída=M+entrada−M'. Aplicada a TAN, NO₂, NO₃, N orgânico e algal (inlet orgânico/algas=0 hipótese); sedimento e estoques metabólicos não são carreados. Taxa 0,10/dia confirmada. Outros cenários 0,05 e 0,20/dia **somente no balanço N isolado**; não representam novos projetos de renovação nem resultados térmicos/OD recalculados. O programa recusa outra taxa no modo acoplado. O perfil e a vazão térmicos permanecem bloqueados.

Balanço de conservação em cada passo:
```
Δ(A+I+J+L+S+P+G1+G2) =
  N_ração − N_retido + N_entrada − N_efluente − N_desnitrificado − N_volatilizado
```
Todos os demais fluxos são internos e cancelam. Os passos são fracionados em processos sequenciais, com entradas de ração, reações e renovação; fluxos potencialmente limitados pelo estoque e pelo OD não são simplesmente cortados sem balanço. O passo base usa 15 min; média diária é de amostras de fim de passo, máximos e alertas de N usam amostras de fim de passo, não máximos contínuos garantidos. As saídas reportam ambos os resíduos de N (kg N) e OD (kg O₂).

## Indicadores de risco, não limites de operação

Triagem exploratória: NH₃ >0,05 mg NH₃/L e NO₂⁻ >0,50 mg NO₂/L (Pedrazzani et al. [12], tabela 3, avaliação de bem-estar semi-intensiva); NO₃-N >10 mg N/L, referência de triagem ambiental baseada na referência ambiental de águas doces classe 2 reproduzida pela Embrapa [13] (unidade mg N/L verificada no texto CONAMA 357/2005 [16]), não limite específico de segurança, autorização de descarga ou mortalidade. Ajustar após aprovação. Exposição crônica, tamanho do peixe e cloreto influenciam toxicidade [14]. Cloreto desconhecido; não há dose ou proteção assumida. Sem regra automática de interrupção baseada em N até o modelo de crescimento/mortalidade ser revisto com dados. **As 72 t representam projeção nominal de carga e não sobrevivência/viabilidade**: as concentrações simuladas podem comprometer crescimento muito antes de 1 kg. Não usar os dias de alerta como previsão de mortes ou controle de campo.
 
### Resultados de referência (todas as premissas acima, NÃO VALIDADOS)

Ciclo nominal 431 dias; ração 111.286 kg; N da ração 5.725,62 kg; incremento N nos peixes 1.787,90 kg (31,23% do N da ração; comparação qualitativa ao estudo de Osti et al. [15], 26% em outro sistema, não validação); N exportado 3.671,19 kg; estoque final 266,53 kg N. Resíduo máximo por passo <2×10⁻¹³ kg N; acumulado <1,1×10⁻¹² kg N. Sem remoção gasosa/assimilação na referência. Pico dos compostos: TAN 36,01 mg N/L; NH₃ 1,134 mg NH₃/L; NO₂-N 3,674 mg N/L (12,07 mg NO₂/L); NO₃-N 10,608 mg N/L (46,98 mg NO₃/L). Nitrificação estimada 5.842,97 kg O₂ no ciclo; demanda de alcalinidade 9.795,39 kg CaCO₃ equivalente, **não dose**. OD acoplado mínimo 4,985 mg/L vs 5,002 da referência; 26 vs 25 aeradores simultâneos; 40 h de intervalos de OD abaixo de 5 mg/L; energia de 136.991 vs 126.071 kWh. A capacidade real permanece desconhecida, e os 26 equipamentos não removem de forma suficiente o N neste cenário. Não concluir que o tanque real terá esses picos: taxas, pH, qualidade da água e outros processos são incertos.

## Execução e saídas

Python 3.10+ com os mesmos requisitos de OD. Não necessita API externa, sensores ou servidor.
```sh
pip install -r requirements-oxygen.txt
python nitrogen_model.py --config config/nitrogenio_exemplo.json --output outputs/nitrogenio/execucao
python nitrogen_model.py --modo isolado --ph 8 --output outputs/nitrogenio/execucao/ph8
python nitrogen_model.py --modo isolado --renovacao 0.20 --output outputs/nitrogenio/execucao/renovacao20
python run_nitrogen_scenarios.py
python -m unittest discover -s tests -v
```
`--config-od` aceita configuração OD existente; `--dias` limita ciclo, `--medicoes` compara observações. O modo acoplado executa a agenda com N, mantendo o módulo OD original executável isoladamente. `outputs/nitrogenio/referencia`: CSV diário, agenda compactada, resumo JSON, parâmetros utilizados e 5 PNGs. CSV denso de série a cada 15 min é gerado localmente, não versionado. `outputs/nitrogenio/cenarios`: comparações e parâmetros, gráficos 06–08. O gráfico 02 usa ração de referência dia completo, marca o fornecimento parcial do abate, e fluxos reais simulados. A cor roxa representa T média/dia ou T no passo intradiário; todas as figuras temporais incluem T alinhada.

### Medições e validação

CSV separado por `; ` (sem espaço), decimal vírgula, cabeçalho `data;periodo;tan_mg_N_L;nh3_mg_L;no2_mg_N_L;no3_mg_N_L`; qualquer subconjunto das variáveis de concentração com unidades reconhecidas é permitido. Datas devem coincidir com fim dos passos, calendário real a alinhar com data de povoamento. Campo periodo=`calibracao` ou `validacao`; o segundo período deve ser cronologicamente posterior. Exemplo sem medições em `config/nitrogenio_medicoes_template.csv`. O comparador calcula n, descartes, RMSE e viés de cada variável e período separadamente; **não ajusta automaticamente parâmetros, não declara validação**. Sem dados reais, nem RMSE experimental nem erro aceitável são conhecidos. Para calibrar: medir ração/PB, peso real/sobrevivência, TAN, nitrito, nitrato (unidades explícitas), OD, T, pH, alcalinidade, cloretos, N na entrada e saída, material sedimentado e clorofila. Ajustar taxas e condições iniciais no período de calibração e avaliar no período independente. Definir limites aceitáveis com usuário. Não extrapolar o modelo de pH fixo à dinâmica real; revisar inibição de nitrificação e limitação por alcalinidade, fotossíntese e estresse antes de operação. Testes automatizados verificam balanços, integração, preservação da curva térmica, controle e unidades; não são validação experimental. Interface web continua adiada conforme etapa anterior.

## Bibliografia

1. FAO, *The nutrition and feeding of farmed fish and shrimp — Principles of feed and fertilizer analysis*. https://www.fao.org/4/ab468e/AB468E01.htm
2. Embrapa/UFU/FAPEMIG (2019), Sisteminha, Módulo 1, p. 39, alimentação dos peixes. https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1111791/1/SisteminhaEmbrapaUFUFapemigBaixa2019.pdf
3. El-Wahab et al., tabela 4, composição corporal de tilápia. https://doi.org/10.1111/jwas.12651
4. Montanhini Neto, R.; Ostrensky, A. (2014), Evaluation of commercial feeds intended for the Brazilian production of Nile tilapia. https://doi.org/10.1111/anu.12154
5. Obirikorang et al. (2020), Effects of oilseed meals on pellet characteristics, faecal matter production, postprandial ammonia and phosphorus excretion rates in Nile tilapia. https://doi.org/10.1080/09712119.2020.1840382
6. Burford & Lorenzen (2004), Modeling nitrogen dynamics in intensive shrimp ponds: the role of sediment remineralization. Tabela 1. https://doi.org/10.1016/S0044-8486(03)00358-2 ; texto: https://fisheriessolutions.org/wp-content/uploads/2015/02/Burford_Lorenzen_2004_Sediment.pdf
7. Nitrogen budget in integrated aquaculture systems with Nile tilapia and Amazon River prawn (2017), https://repositorio.unesp.br/entities/publication/fe0987ce-3e59-4401-a77b-06ae6fc9101d
8. Lorenzen, Cowan & Struve (1997), Impact of farming intensity and water management on nitrogen dynamics in intensive pond culture. https://www.gov.uk/research-for-development-outputs/impact-of-farming-intensity-and-water-management-on-nitrogen-dynamics-in-intensive-pond-culture-a-mathematical-model-applied-to-thai-commercial-shrimp-farms
9. US EPA (2010), Nutrient Control Design Manual, cap. 4, tabela 4-5, estequiometria e cinéticas. https://www.epa.gov/sites/default/files/2019-08/documents/nutrient_control_design_manual.pdf
10. US EPA (2023), WQEM Modeling Framework, eq. 94 e 95. https://www.epa.gov/system/files/documents/2023-09/WQEM_Modeling_Framework.pdf
11. Emerson et al. (1975), Aqueous ammonia equilibrium calculations: effect of pH and temperature. https://doi.org/10.1139/f75-274 ; fórmula reproduzida no USGS OFR 2015-1051, https://pubs.usgs.gov/of/2015/1051/pdf/ofr2015-1051.pdf
12. Pedrazzani et al. (2020), Tilapia On-Farm Welfare Assessment Protocol for Semi-intensive Production Systems, tabela 3. https://doi.org/10.3389/fvets.2020.606388
13. Embrapa (2021), Recomendações práticas para avaliação da qualidade da água na produção de tilápia em tanques-redes, tabela 1. https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1131162/1/Queiroz-Recomendacoes-praticas-2021.pdf
14. Atwood et al. (2001), Toxicity of Nitrite to Nile Tilapia: Effect of Fish Size and Environmental Chloride. https://doi.org/10.1577/1548-8454(2001)063%3C0049%3ATONTNT%3E2.0.CO%3B2
15. Osti et al. (2018), Nitrogen and phosphorus flux from the production of Nile tilapia through the application of environmental indicators. https://doi.org/10.1590/1519-6984.02116

16. CONAMA 357/2005, texto publicado pela ANA, tabela de águas doces classe 2, parâmetro nitrato 10 mg/L N (referência ambiental, não limite aplicável automaticamente ao tanque): https://www.ana.gov.br/portalpnqa/Publicacao/RESOLUCAO_CONAMA_n_357.pdf
