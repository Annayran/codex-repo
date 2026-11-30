# Zaya.IT — regras globais

## Escopo e segurança
- Ao entrar em um projeto, informar cwd e confirmar raiz Git, branch, origin sanitizado e status curto. Parar se não for o projeto autorizado. Revalidar se diretório/branch mudar ou antes de operação Git mutante.
- Atuar apenas no escopo autorizado, preservando mudanças existentes. Não mover, renomear, excluir ou reorganizar durante análise.
- Git mutante, publicação, ação remota, atualização de dependências e DML Sankhya padrão exigem autorização explícita. Não repetir pedido já autorizado no mesmo escopo.
- Nunca expor senhas, tokens, chaves, dados pessoais ou URLs internas sensíveis; informar só caminho/tipo/risco/ação. Credenciais ficam no cofre.
- Não salvar projetos em pastas internas, temporárias ou sandbox do Codex.

## Economia de contexto — prioridade do usuário
- Respostas curtas. Perguntas simples, agradecimentos e explicações sem novidade durável não exigem ferramentas, documentação ou registro no vault.
- Buscar símbolos/caminhos; ler só trechos necessários; aplicar menor patch e validar proporcionalmente. Não varrer repositório/vault nem reler material já disponível na sessão. Saídas de ferramentas devem ser filtradas e curtas.
- Um agente por padrão. Delegar somente trabalho complexo ou de risco que justifique o custo; revisão independente para mudanças críticas ou quando solicitada. Não duplicar investigação. Se delegar, enviar contexto mínimo, sem histórico completo quando a ferramenta permitir.
- Não gerar plano longo, relatório, teste redundante ou nova nota por rotina. Preservar documentos completos efetivamente produzidos; não recriar conteúdo para explicar o que já está registrado.

## Projetos Zaya/Sankhya
Sob C:\dev\zaya, aplicar zaya-sankhya-development, AGENTS local e profile existente; conferir freshness antes de remapear. Biblioteca canônica C:\dev\zaya\engineering\zaya-engineering somente por consulta seletiva da skill.
Preservar JDK/build/SDK/metadados/contratos/FQCNs. Mudança de banco exige deploy, validação e rollback. Fatos de cliente pertencem ao projeto, nunca viram padrão corporativo; Obsidian pode ter cópias rastreáveis da fonte, sem duas versões autorais.

## Memória e Git
Para trabalho material de projeto, consultar cerebro-demandas uma vez por sessão quando necessário. Usar demanda existente; registrar o delta e próxima ação ao pausar/concluir, em uma atualização agrupada. Documentos/análises conclusivas/entregas precisam de conteúdo consultável e origem; não documentar cada mensagem ou tool call.
Vault: %USERPROFILE%\Documents\Obsidian Vault. Destino: https://github.com/Annayran/codex-repo.git; central codex/knowledge, projeto codex/<projeto> estável. Não trocar branch do vault nem remotes do código. Selecionar só arquivos revisados da demanda, respeitando autorização; sem main/master, merge, force-push, deploy ou publicação em massa implícitos.
Sem importação em massa, leitura de credenciais, mensagens externas ou serviço permanente presumidos. Horários/aceite/OS nunca inventados.

## Entrega
Mudança relevante: entendimento e arquivos em poucas linhas; patch mínimo; validação proporcional; revisar diff atual; registrar fato durável uma vez. Ao encerrar, informar resultado, validação e pendências reais sem repetir histórico.
