# Resultados gerados

- `termico/`: gráficos de referência do modelo térmico existente.
- `crescimento/`: gráficos de referência do modelo de crescimento existente.
- `oxigenio/`: destino planejado para os próximos resultados do módulo de oxigênio dissolvido.

Os PNGs existentes foram realocados sem alterar seu conteúdo. Os scripts térmicos e de crescimento ainda gravam seus arquivos no diretório de execução original; nenhum código foi modificado nesta etapa. Os CSVs térmicos e de crescimento foram mantidos na raiz para preservar dependências e dados de referência. Os novos módulos deverão usar pastas de saída por módulo e não sobrescrever a referência térmica.
