# Oxigênio dissolvido (OD) interativo

[Gráfico HTML](../outputs/oxigenio/interativo/index.html): baixe o arquivo e abra em seu navegador. A versão do repositório utiliza a CDN de Plotly.js 2.30.0 (MIT), portanto requer internet. Sem instalações adicionais.

## Escopo e visualização

- Cenário nominal **isolado de OD**, sem nitrificação acoplada, conforme `outputs/oxigenio/referencia/`; não representa as saídas dos cenários posteriores do ecossistema N–OD–pH. Simulação não validada.
- 431 dias e 41.376 intervalos de 15 minutos. Dia 1 = **31/12/2028**; dia 431 = **06/03/2030**. São datas sintéticas da simulação, não calendário operacional ou clima futuro observado. O ciclo térmico de 365 dias repete-se.
- Visão inicial: OD médio diário, com faixa dos extremos diários calculados sobre os intervalos, e linhas fixas de alerta (5 mg/L) e crítico (3 mg/L), conforme a configuração nominal. Os limites não garantem condições adequadas ou sobrevivência.
- Períodos: ciclo completo, 30 dias, 7 dias ou 24 horas. Seleção de datas, zoom e alternância de resolução. A janela curta mostra OD nos instantes de 15 minutos e fundo cinza durante intervalos sem radiação solar no modelo, sem assumir um horário fixo para o nascer/pôr do sol.
- Aeradores: opção para exibir painel alinhado, mantendo unidades distintas (quantidade de aeradores, até 26 disponíveis). Na resolução diária, máximo de aeradores ligados; a cada 15 min, quantidade por intervalo.
- Estatísticas do intervalo escolhido: extremos por intervalo, média aritmética dos valores de fim de passo, e número de horas equivalentes dos passos sinalizados pelos limites. Em zoom arbitrário, os passos parcialmente visíveis entram nas estatísticas/exportação, sem interpolar medições.
- CSV exportado mantém datas de início e fim de cada passo, dia de cultivo, OD de início/fim, extremos, aeradores, luz/sem luz e alertas. Exportação PNG também disponível.

## Dados e rastreabilidade

Série densa original preservada de uma execução nominal anterior, com os mesmos resultados publicados. A visualização não altera os resultados nem as equações.

- SHA-256 da série densa `serie_od_15min.csv`: `7b0481d0062c2b1d8d88d26afebc35ff23575b6f42b5ec538fc8f60dfba4c223`.
- SHA-256 do [resumo diário](../outputs/oxigenio/referencia/resumo_diario.csv): `2a2aa65332f17abb95209a0bf6e523c6b20dd4bf5ae9aa3e844116150eb8bc9b`.
- SHA-256 da [agenda dos aeradores](../outputs/oxigenio/referencia/operacao_aeradores.csv): `b38b94dbdbe32b9298506a2fdbce81186476bc10a1212df2b7dee57e5a4675e3`.

O gerador verifica cronologia, continuidade do OD, extremos, luz/sem luz, resumo diário e agenda dos aeradores. A lógica da interface, seleção de datas/zoom, estatísticas e exportação CSV foi testada em JavaScript com interface simulada. A apresentação visual e o download PNG requerem conferência em navegador real.

## Regenerar

Da raiz do repositório, para reproduzir a série densa nominal caso ainda não esteja disponível localmente:

```sh
python dissolved_oxygen_model.py --config outputs/oxigenio/referencia/config_executada.json --sem-graficos
```

Em seguida, gerar a visualização (Python 3, biblioteca padrão):

```sh
python visualizacao/gerar_od_interativo.py
```

Também é possível fornecer a série densa original diretamente com `--series /caminho/serie_od_15min.csv`. Para uso totalmente offline, inclua o bundle Plotly.js 2.30.0 e seus avisos de licença:

```sh
python visualizacao/gerar_od_interativo.py --plotly-js /caminho/plotly.js --license /caminho/avisos-de-licenca --output OD_offline.html
```

Biblioteca: [Plotly.js](https://github.com/plotly/plotly.js) (licença MIT).
