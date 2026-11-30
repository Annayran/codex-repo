# Guia operacional
## Continuidade
O AGENTS.md global aciona a skill cerebro-demandas nas demandas vinculadas ao vault. Novos chats devem carregar a configuração instalada; se necessário, reabra o chat/app ou invoque $cerebro-demandas explicitamente.
Coordenador atualiza a nota, worker implementa e revisor independente examina mudanças relevantes. Não é um serviço permanentemente ativo.

## Rotina de horas
Peça início explicitamente. Pausa gera rascunho. Confirme início, fim e pausas antes de preparar o lançamento. O sistema não converte execução de IA em hora humana.
Uma única sessão pode ficar ativa. Status mostra sessão pendente entre chats. Caso esqueça de pausar, corrija o intervalo antes de confirmar.
Apontamentos já existentes continuam nos painéis; utilitário novo só altera os próprios registros, sem reformatar notas antigas.

## Z-One
A exportação gera 00 - Central/Exportacao Z-One.csv apenas com intervalos gerenciados confirmados e ainda não lançados.
CSV é apoio, não formato oficial de importação do Z-One. Use as informações no roteiro da empresa e confira os campos produto, serviço, consultor, OS/item e atividade.
Marque lançado somente depois da confirmação no sistema. Não existe automação de formulário nesta versão.

## Git
A pasta .git estava vazia, sem histórico. O repositório local será criado preservando as notas. Nenhum remote será adicionado por suposição.
O primeiro registro versiona apenas os arquivos desta integração. Notas corporativas existentes não são adicionadas em lote.
O índice Git não é backup independente. Definir destino privado autorizado e testar restauração antes de ativar sincronização.
Política de publicação de projetos: veja politica-agentes.json. Campo publicacao_automatica no projeto não concede autorização sozinho.
Nunca usar adição em massa de arquivos nem versionar credenciais.

## Comunicação
Use o template Comunicação para resumo, fonte, decisões e próxima ação. Não importar caixas inteiras. Importação futura depende da conta e do escopo escolhido.
A informação técnica do cliente fica no repositório; no vault registre referência e situação gerencial.

## Recursos
Bases, Properties, Templates, Daily Notes, Backlinks, Bookmarks e File Recovery compõem a primeira versão. Seu vault já usa os principais recursos.
Web Clipper oficial é opção para captura deliberada de páginas: https://obsidian.md/clipper.
Plugins comunitários não foram instalados: esta versão funciona com recursos nativos e evita dar acesso adicional aos dados corporativos.
Obsidian Git pode ser avaliado quando o destino e a política de sincronização estiverem definidos: https://publish.obsidian.md/git-doc/Start%20here.
Evite dois mecanismos publicando/sincronizando o mesmo vault sem uma política testada.

## Comandos
Consulte a referência da skill ou rode cerebro.ps1 --help nesta pasta. Em geral, converse com o agente para operar o fluxo.
## Recuperação
Alterações de configuração recebem cópia local em .cerebro-runtime/backups. Esse diretório é ignorado pelo Git e não substitui backup externo.
Não restaurar cópias sobre notas editadas posteriormente sem comparar o conteúdo.

## Roteiro do relato da OS
Consultar [[00 - Central/Roteiro de OS]]. O utilitário monta ENTREGÁVEL, VALIDAÇÃO, PENDÊNCIA e PREVISÃO, sem misturar horários com o relato. Aprovação do cliente exige identidade, canal e evidência reais; testes técnicos são evidências do entregável.

## Recursos visuais
Abra [[00 - Central/Mapa do trabalho.canvas]] para navegar pela operação e [[00 - Central/Recursos visuais]] para diferenciar relações, mapa e indicadores quantitativos.
