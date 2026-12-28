# Temperatura interativa

A visualização utiliza Plotly.js 2.30.0 (MIT), sem recalcular o modelo térmico. A fonte é `resultados_digital_twin.csv` (8.760 registros horários; 365 dias, tanque de 4.800 m³). SHA-256 do CSV de referência: `ba174af21bf05ffcc6e94c3f44150e153f2599ad3f6fd49db4531f67f3e5e2b0`.

- [Gráfico HTML](../outputs/temperatura/interativo/index.html): baixe o arquivo e abra em seu navegador (a versão de GitHub utiliza CDN para carregar Plotly.js, portanto requer internet).
- A visualização inicial usa a média diária da temperatura média do tanque. Seleções de 30 dias, 7 dias ou 24 horas exibem dados horários; a resolução também pode ser escolhida manualmente.
- Os indicadores mínimo e máximo são valores horários; a média é calculada a partir dos valores horários do intervalo selecionado. É possível comparar a água com o ar e o córrego, ampliar por arraste, restaurar a visualização com duplo clique e exportar PNG ou CSV horário.
- A faixa de 26–32 °C é referência de cultivo de tilápia (Embrapa, 2024), não um limite de sobrevivência. A faixa não é usada para modificar os valores da simulação.
- Os dias representam o ciclo térmico sintético, não datas reais de cultivo. Não são exibidos perfis por profundidade, pois ainda não foram validados.
- Nenhuma equação, entrada ou saída da simulação foi alterada. O modelo ainda requer validação de campo.

## Regenerar

Da raiz do repositório, com Python 3 (sem dependências adicionais):

```sh
python visualizacao/gerar_temperatura_interativa.py
```

Para gerar HTML totalmente offline, use o bundle completo Plotly.js 2.30.0 e os avisos de licença do pacote correspondente:

```sh
python visualizacao/gerar_temperatura_interativa.py --plotly-js /caminho/plotly.js --license /caminho/avisos-de-licenca --output temperatura_offline.html
```

A lógica de seleção, estatísticas, zoom e exportação dos dados foi testada com uma simulação da interface em JavaScript. Todos os 26.280 valores das três séries do HTML foram comparados com o CSV de origem. A renderização visual e o download PNG ainda requerem teste em um navegador real.

Biblioteca: [Plotly.js](https://github.com/plotly/plotly.js), licença MIT.
