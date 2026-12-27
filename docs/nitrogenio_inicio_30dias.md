# Revisão de partida — primeiros 30 dias — NÃO VALIDADO

## Escopo

Estudo de sensibilidades, não calibração nem recomendação de manejo. Mesmo
tanque 4.800 m³, 72.000 tilápias de 30 g, 26 aeradores de 2 cv, SAE proxy
2,2 kg O₂/kWh, vazão 20 m³/h, temperatura **somente lida** do modelo térmico
validado e mesmas equações de OD, alimentação e crescimento. Passos de 15
minutos, os 30 dias iniciais da trajetória original, sem modificar data
de povoamento. pH constante 7,5 (suposição), TAN, NO₂ e NO₃ dissolvidos
inicialmente e na água de entrada iguais a zero (hipótese de água limpa,
não resultado analítico de laboratório). A água limpa não é necessariamente
estéril. Não se adicionam filtros, tratamento químico, fertilização,
inoculação ou novos equipamentos.

O consumo de toda a ração fornecida foi confirmado pelo usuário. A fração
não ingerida passa de 0,02 a **0**; mantém-se digestibilidade de 0,85
(hipótese) e proteína conforme a V1. Ração digerida e não retida gera
excreção metabólica; a fração não digerida compõe fezes, mesmo com 100%
de consumo. A trajetória V1 publicada, de 431 dias, é histórica (2%
sobras); seus arquivos e o comando de reprodução de cenários V1 são
preservados. A nova extensão não recalcula o ciclo completo.

## Novos processos

Os fluxos e unidades da V1 estão em [nitrogenio.md](nitrogenio.md).
Os novos processos não criam nem eliminam massa por ajuste de curvas.
As hipóteses podem ser alteradas em StartupConfig e make_scenarios.
S = N lábil sedimentar, P = N no fitoplâncton, A = TAN, I = NO₂-N,
J = NO₃-N; estoques em kg N, concentrações em mg N/L
(1 mg N/L = 4,8 kg N). Taxas abaixo em dia⁻¹, divididas por 24
quando o intervalo é em h.

### 1. Maturação bacteriana independente

A capacidade efetiva das etapas amônio → nitrito e nitrito → nitrato
é multiplicada por fatores relativos de atividade b_A e b_N entre 0 e 1,
não por biomassas bacterianas medidas.

```
r1 = b_A * r1_V1(A, T, OD, pH)
r2 = b_N * r2_V1(I, T, OD, pH)
db_j/dt = μ_j * f_T * f_pH * C_j/(K_gj + C_j)
          * OD/(K_Oj + OD) * f_O2_atendido * b_j*(1-b_j)
```

Integração logística exata com taxa mantida constante no passo. Se faltar
substrato ou oxigênio, a maturação é limitada; 0 e 1 são invariantes.
O fator de OD atendido é a relação entre demanda realmente atendida e
potencial (1 quando demanda zero). Os fatores não são massas de células
e o modelo não resolve morte bacteriana nem N incorporado em biofilme.
A maturação espontânea com inóculo positivo é uma hipótese; a ausência
completa das duas comunidades é representada por b=0, sem colonização
externa. A nitrificação preserva a estequiometria V1 e sua demanda efetiva
de 3,43 e 1,14 kg O₂/kg N (etapas 1 e 2), acoplada ao controlador de OD.
A nitrificação não destrói N: converte suas formas. A maturação mais
lenta da etapa 2 pode gerar pico transitório de nitrito.

UF/IFAS [1] discute desenvolvimento de biofiltro em semanas, dependente
de condições ambientais; é RAS, não viveiro. A estrutura logística e os
valores seguintes são **hipóteses de engenharia**, não transferências
de taxa medida ou duração garantida de maturação.

| Parâmetro novo | Valor | Origem/status |
|---|---:|---|
| b_A, b_N iniciais | 0,10; 0,05 | Hipótese de viveiro pouco colonizado |
| b_A, b_N ativos | 0,50; 0,35 | Sensibilidade de viveiro previamente colonizado |
| μ_A, μ_N a 25 °C | 0,30; 0,22/d | Hipóteses; ritmos independentes |
| K_gA, K_gN | 0,50; 0,25 mg N/L | Hipóteses de crescimento |
| f_T, f_pH, K_Oj | V1 | Mesmos termos e proveniência de nitrificação |

### 2. Fitoplâncton

A estrutura tem como referências modelos de balanço de N em viveiros
[2,3]. O aumento de biomassa algal depende de sementes (estoque inicial),
luz, N inorgânico assimilável, temperatura e capacidade efetiva. Não é
uma remoção definitiva de N. A queda de algas resulta em N orgânico ou
sedimentar; a mineralização devolve TAN e a renovação exporta algas.

```
C_DIN = (A + J)/4,8
f_luz = irradiância/(irradiância + 100 W/m²)
g = μ_P * Q10^((T-25)/10) * f_luz * C_DIN/(K_N+C_DIN)
    * f_outros * max(0, 1-P/P_max)
U = min(A+J, P_max-P, P*expm1(g*Δt))
U_A = U*A/(A+J); U_J = U*J/(A+J)
Clorofila-a proxy (µg/L) = 1000*(P/4,8)/13
```

O termo disponível P_max-P é limitado a ≥0. U=0 no escuro, sem
estoque inicial ou sem DIN. O NO₂ não é assimilado nesta implementação.
Não há balanço explícito de fósforo, transparência, espécies de algas,
pastejo, fotossíntese/respiração algal variável ou pH dinâmico. A
fotossíntese e a respiração do modelo OD anterior permanecem intactas.
Assim, os cenários algais e qualquer economia de aeração associada são
apenas uma resposta parcial ao consumo de O₂ da nitrificação.

| Parâmetro | Valor | Origem/status |
|---|---:|---|
| μ_P | 1,45/d | [3], tabela 1, viveiro de camarão; proxy adotado como taxa de referência a 25 °C, não parâmetro local |
| N:clorofila-a | 13 em massa | [3], tabela 1; proxy, não medição |
| Q10 | 1,8 | Hipótese V1 mineralização, reutilizada como sensibilidade de crescimento algal |
| K_N | 0,05 mg N/L | Hipótese (não valor de [3]) |
| K_luz | 100 W/m² | Hipótese V1; radiação incidente, sem perfil óptico |
| f_outros | 0,7; 1,0 | Hipótese de limitação por fatores não modelados |
| P_max | 6,24; 12,48 kg N | Hipótese (100; 200 µg/L de clorofila equivalente), não alvo desejável |
| Semente | 0,312; 1,248; 0,624 kg N | Hipóteses (5; 20; 10 µg/L de clorofila equivalente) |
| Retorno | 0,10/d a 25 °C | Hipótese V1 |
| Sedimentação algal | 0,15; 0,10/d | Hipóteses de sensibilidade, não valor de [3] |

[4] relata clorofila-a de 7,87–37,10 µg/L entre períodos de cultivo
de tilápia em outro sistema brasileiro e até 92 µg/L no final;
não é base para afirmar que o tanque local terá essas concentrações.
Alta clorofila pode sinalizar eutrofização e risco de oscilações noturnas
de OD/pH; o cenário de maior potencial não é meta operacional.

### 3. Sedimento e desnitrificação

V1 mantém sedimentação e remineralização do N orgânico; portanto o
sedimento pode ser tanto sumidouro temporário quanto fonte posterior de
TAN. Perda gasosa potencial de NO₃-N por desnitrificação:

```
f_S = S/(2,4 kg N + S)
D = J * [1-exp(-k_denit * f_T,min * f_S * Δt)]
```

k_denit = 0 ou 0,05/d a 25 °C, hipótese (não valor medido nem taxa
de volatilização de [3]); f_T,min é Q10 da mineralização da V1.
O estoque orgânico sedimentar é um proxy grosseiro de disponibilidade
de carbono e ambiente redutor, não estado redox ou medição do sedimento.
S inicial de 0 ou 2,4 kg N (1 g N/m²) é hipótese. N desnitrificado é
removido do balanço como perda gasosa idealizada; sem quantificar N₂O.
Estudos de balanço em outros viveiros [5] confirmam relevância do sedimento
e das perdas gasosas, mas não autorizam atribuir a taxa local.
Não há consumo de O₂ adicional pelo sedimento neste módulo além da
demanda já representada no OD. Recuperação de alcalinidade não modelada.

## Resultados comparativos

Todos partem de N dissolvido zero, mesma temperatura média diária
(31,77–32,06 °C), ração 51,77 → 81,06 kg/d e biomassa 2.160 →
3.637 kg em 30 dias. 1.904,53 kg de ração fornecida e 115,44 kg N
ingeridos nos cenários de consumo integral, com 37,82 kg N retidos
no crescimento nominal. Nenhum resultado é medido.

| Cenário | Pico TAN mg N/L | Pico NH₃ mg/L | Pico NO₂ mg/L | Pico NO₃-N mg N/L |
|---|---:|---:|---:|---:|
| V1 histórica (2% sobras) | 2,340 | 0,081 | 2,397 | 2,263 |
| Consumo integral, madura | 2,354 | 0,082 | 2,410 | 2,278 |
| Maturação | 2,379 | 0,082 | 3,907 | 2,161 |
| Maturação + algas | 2,296 | 0,079 | 3,500 | 1,549 |
| Maturação + algas + sedimento | 2,267 | 0,078 | 3,497 | 1,206 |
| Viveiro biologicamente ativo | 2,341 | 0,080 | 2,407 | 1,216 |
| Maior potencial algal | 1,790 | 0,061 | 2,208 | 0,420 |

Valores máximos amostrados a cada 15 min, não máximos contínuos garantidos.
NH₃ e NO₂ são massas do composto, TAN e NO₃-N são massas do N.
Não comparar diretamente concentrações de íon e de elemento.
No cenário integrado ilustrativo (maturação + algas + sedimento), o
nitrito inicial é muito baixo: 0,0043 mg/L no dia 1, 0,614 no dia 7,
3,150 no dia 15 e 2,600 no dia 30. O pico de 3,497 antecede o fim.
A atividade AOB chega a 99,85%, NOB a 93,04%, relativas à capacidade
hipotética madura. Assimilação acumulada 15,72 kg N (fluxo bruto com
reciclagem); desnitrificação 3,06 kg N (perda hipotética); efluente
43,70 kg N. A massa inicial algal de 0,312 kg N aparece explicitamente
no balanço. O cenário de potencial algal tem concentração equivalente
de 115,67 µg/L no fim e não elimina o risco de NH₃ ou NO₂. Todos os
cenários ultrapassam os indicadores de triagem provisórios de NH₃ e NO₂
da V1, não limites biológicos certificados; não se adotou nenhuma
estratégia de controle adicional. Os cenários com algas também podem
alterar pH e OD de formas não incluídas aqui.

## Arquivos e reprodutibilidade

```sh
python run_nitrogen_startup.py
python -m unittest discover -s tests -v
```

Resultados em `outputs/nitrogenio/inicio_30dias/`: comparações, resumos,
configurações completas dos sete cenários, agenda de aeração ilustrativa e
quatro gráficos incluindo a temperatura correspondente. As séries de 15
minutos são geradas localmente e não versionadas. Balanços por passo e
acumulados verificados em N e OD; teste de regressão reproduz exatamente
os 30 primeiros dias da tabela V1 histórica com 2% de sobras (mesma
precisão do CSV). Sem dados locais de TAN, NO₂, NO₃, clorofila,
alcalinidade, pH e OD, nem análises de entrada/sedimento, não se atribui
probabilidade aos cenários. Sem RMSE/viés de validação. Próximas etapas:
medições separadas para calibração e validação, integração de pH,
alcalinidade, CO₂, fósforo, transparência e trocas OD–fitoplâncton.

## Referências

1. UF/IFAS Extension, *Fish Health Management Considerations in Recirculating Aquaculture Systems — Part 3: General Recommendations and Problem-Solving Approaches*. https://ask.ifas.ufl.edu/publication/FA101 (orientação geral de maturação de biofiltro; não parâmetro de viveiro).
2. Lorenzen, Cowan & Struve (1997), *Impact of farming intensity and water management on nitrogen dynamics in intensive pond culture*. https://doi.org/10.1046/j.1365-2109.1997.00875.x
3. Burford & Lorenzen (2004), *Modeling nitrogen dynamics in intensive shrimp ponds: the role of sediment remineralization*. Tabela 1. https://doi.org/10.1016/S0044-8486(03)00358-2 ; https://fisheriessolutions.org/wp-content/uploads/2015/02/Burford_Lorenzen_2004_Sediment.pdf
4. *Eutrophization process in a system used for rearing the nile tilapia (Oreochromis niloticus), São Paulo State, Brazil* (2012). https://www.scielo.br/j/alb/a/hyN4V3C8z4btHpdDD5D94QM/?lang=en
5. Estudo de balanço de nitrogênio em viveiros de tilápia e camarão, repositório UNESP: https://repositorio.unesp.br/entities/publication/fe0987ce-3e59-4401-a77b-06ae6fc9101d
