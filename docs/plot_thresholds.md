# Fish — padrão de thresholds para gráficos

**Regra do projeto:** todo gráfico de estado físico/químico/biológico deve mostrar, sempre que houver uma referência tecnicamente defensável, os limites/faixas em unidades compatíveis, mantendo todos os pontos simulados e a temperatura alinhada. Adicionar limites de processo/operacionais somente quando documentados e identificá-los separadamente de referências de literatura. Se não existir limite fixo aplicável, indicar isso explicitamente; não inventar um número. As referências não alteram a simulação, não são garantia de sobrevivência e não substituem dados de campo.

## Referências na versão pH V1

| Variável | Linha/faixa | Natureza |
|---|---:|---|
| Temperatura | 26–32 °C | Faixa de referência Embrapa para viveiros escavados |
| pH | 6,5–8,0 | Faixa de referência Embrapa, também configuração de triagem do modelo; personalizável |
| Alcalinidade total | >20 mg CaCO₃/L | Referência inferior Embrapa |
| CO₂ livre | <10 mg CO₂/L | Referência Embrapa |
| NH₃ não ionizada | <0,10 mg NH₃/L | Referência FAO para tilápia-do-Nilo; unidade de massa de NH₃, não TAN nem NH₃-N |
| NH₃ não ionizada | 0,05 mg NH₃/L | Alerta conservador provisório já configurado no Fish, NÃO limite toxicológico universal |
| OD | >4 mg O₂/L | Referência inferior Embrapa |
| OD | 5 mg O₂/L | Meta de controle já configurada no Fish, alinhada à FAO |
| OD | 3 mg O₂/L | Marcador crítico provisório já configurado no Fish; não equivale a limite de letalidade |
| Amplitude diária de pH | 2 unidades | Embrapa indica possíveis efeitos negativos de amplitudes superiores |
| Aeradores | 26 unidades | Capacidade instalada do tanque nominal, não limite biológico |
| Ração | Sem limite fixo | Curva de alimentação dependente de peso, temperatura e manejo |
| Fluxos C e alcalinidade | 0 | Referência de sinal/ balanço, não limite de segurança |

A faixa verde é uma referência, e não confirmação de condições seguras. Linhas tracejadas vermelhas são referências de literatura/triagem; traço-ponto âmbar é capacidade, meta ou alerta provisório do modelo. Caso pH ou limites operacionais sejam personalizados, referenciar a configuração original da execução. Limites de nutrientes exigem cuidado com a forma química e unidade; evitar comparar TAN em mg N/L diretamente a NH₃ molecular ou NO₂-N a NO₂. Oxigênio, CO₂, pH, temperatura, duração da exposição e amônia devem ser avaliados juntos. Critérios de validação e alarmes operacionais serão revisados com dados independentes; não há garantia de operação.

### Fontes
- Embrapa, *Manual de piscicultura familiar em viveiros escavados*, 2ª ed., 2024, capítulo 4, tabela 1 (p. 57) e p. 64: https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1167143/1/manual-2024-2edicao.pdf
- FAO, *Optimal temperature and water quality for Nile tilapia*, workshop TiLV, 8 set. 2021, p. 4: https://www.fao.org/fileadmin/user_upload/faoweb/FI/news/VirtualCourseTiLV2021/Day5Checklist6.pdf
- Configuração do Fish pH V1 (`config_cenarios.json`, chaves `oxigenio` e `cenarios.*.ph`). Hipóteses e metas existentes, sem dados de campo.

## Reprodução
`plot_thresholds.py` centraliza as linhas e bandas; `ph_plots.py` gera os gráficos sem reexecutar a simulação. No pacote completo de pH V1, execute `python ph_plots.py` após instalar `requirements-oxygen.txt`. A integração com `run_ph.py` usa a mesma função de plotagem. O repositório de gráficos contém também dados reduzidos às colunas de visualização das séries simuladas, não medições. Os quatro arquivos originais do modelo que foram usados no replot foram verificados por SHA-256 e permaneceram intactos.
