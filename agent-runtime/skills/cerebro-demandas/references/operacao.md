# Operação
## Utilitário local
Python: `%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`
Script: `%USERPROFILE%\Documents\Obsidian Vault\00 - Central\Automacao\cerebro.py`
Launcher: `%USERPROFILE%\Documents\Obsidian Vault\00 - Central\Automacao\cerebro.ps1`

Usar PowerShell: `& '<launcher>' <comando> <argumentos>`.
O launcher usa o Python já disponível e PyYAML 6.0.3 isolado na pasta vendor da ferramenta; não altera dependências dos projetos. Se o runtime mudar, atualizar o caminho.

## Comandos
- create --request-id ID-ESTAVEL --title TITULO --company '[[02 - Empresas/Empresa]]' --project '[[05 - Projetos/Projeto]]' --os NUMERO --next ACAO
- update --demand '04 - Demandas/DEM-ID.md' --status em_andamento --next ACAO --summary RESUMO --event-id EVENTO-ESTAVEL
- start --demand '04 - Demandas/DEM-ID.md'
- status
- pause --description ATIVIDADE
- confirm --note '09 - Diário e Apontamentos/APT-ID.md' --start '2026-10-22T09:00:00-03:00' --end '2026-10-22T10:00:00-03:00' --break-minutes 0
- export --date 2026-10-22

As datas acima são apenas exemplos. Os agentes usam data e intervalos reais confirmados.
create exige chave estável para deduplicação; título alterado em retry não substitui uma nota existente.
Notas criadas usam frontmatter YAML convencional, compatível com Properties do Obsidian.
O utilitário lê YAML com parser seguro, mas só modifica notas marcadas como gerenciadas; notas antigas não são reformatadas. Agentes podem editá-las preservando formato.

## Concorrência
Um lock local serializa o CLI. Lock abandonado requer conferir se o processo terminou antes de remover.
Atualizações comparam a versão lida antes de substituir; preservar edição manual e evitar editar a mesma nota simultaneamente no Obsidian e no CLI. Não há transação compartilhada com o editor.
pause pode ser repetido após interrupção sem duplicar apontamento. Não iniciar sessão nova antes de recuperar a anterior.
CLI verifica sobreposição de notas gerenciadas confirmadas; o agente deve conferir horários antigos também.
Exportação não altera estado administrativo e neutraliza fórmulas de CSV.

## Campos adicionados
Demanda: id_demanda, repositorio_local, branch_trabalho, status_revisao (nao_iniciada/em_revisao/ajustes/aprovada), status_entrega (local/commit_local/enviado/mr_aberto/entregue), commit_entrega, referencia_contexto, ultima_atualizacao, testes_executados.
Apontamento: id_apontamento, horarios_confirmados, origem_horarios, confirmado_em.
Projeto: repositorio_local, branch_base, publicacao_automatica (false inicialmente).

## Política
politica-agentes.json documenta repositórios autorizados. A lista inicialmente vazia não concede push ou commit em projetos.
O vault tem Git local; sem origin não existe backup remoto. Não habilitar publicação automática do vault, pois seu índice pode conter informação corporativa.

## Roteiro oficial de OS
Relato com quatro blocos: ENTREGÁVEL, VALIDAÇÃO, PENDÊNCIA e PREVISÃO, separado das horas.
Use `os --note '09 - Diário e Apontamentos/APT-ID.md' --entregavel 'Resultado efetivo'` e complete somente dados conhecidos:
`--validacao-por`, `--validacao-canal`, `--validacao-evidencia`, `--pendencia`, `--pendencia-acordada-com`, `--pendencia-responsavel`, `--pendencia-fup`, `--previsao`.
FUP e previsão usam data ISO AAAA-MM-DD quando definidos. O comando retorna o texto pronto e salva os campos; não altera horários, confirmação ou status do lançamento.
Ausências ficam explicitamente não informadas. Não declarar “sem pendências” sem confirmação. Export CSV inclui descricao_os, mantendo descricao original e horários separados.

## Pendências de cliente
Lançar horas e resolver uma pendência são estados independentes. FUP de apontamento pode continuar em Hoje mesmo após o lançamento. Ao comprovar resolução, marcar pendencia_resolvida=true; ao registrar uma nova pendência, desmarcar explicitamente essa opção. Preservar a descrição e a evidência no histórico. Não presumir resolução a partir de lançamento ou pagamento.

## Indicadores e interface
Executar o Python já indicado com `00 - Central/Automacao/painel.py --vault <vault>` após atualizar demandas ou apontamentos. Para diagnóstico sem escrever, usar `--audit-only`. Escopo: cabeçalho das notas diretas em demandas, projetos e apontamentos. O retrato mostra a data de geração; não há observação em segundo plano.
