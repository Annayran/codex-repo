# Backup dos agentes Sankhya e da base Nexo

Snapshot de 30/11/2026. Este diretório preserva os perfis de worker/reviewer, as regras globais e as skills zaya-sankhya-development e cerebro-demandas. O motor do cérebro e os templates estão em ../knowledge-template. A implementação atual do Nexo está em ../projects/nexo-ai.

## Biblioteca de engenharia já publicada

A biblioteca completa está preservada neste mesmo repositório, no commit `2f1684fa763d8822e1e591255ea9d07838a26025` (branch master na captura):

https://github.com/Annayran/codex-repo/tree/2f1684fa763d8822e1e591255ea9d07838a26025

Ela contém 1.755 arquivos rastreados. O snapshot não duplica esses arquivos nem transforma dados de clientes em padrão corporativo. O manifesto fixa a versão de referência.

## Conteúdo e integridade

- `agents/`: perfis zaya_worker e zaya_reviewer.
- `skills/`: pacotes completos das duas skills, com scripts e referências.
- `AGENTS.md`: regras globais sanitizadas para portabilidade.
- `manifest.json`: origens por grupo, SHA-256 da fonte e da cópia, ajustes explícitos e referência da biblioteca.
- `../knowledge-template/`: automação do cérebro, PyYAML 6.0.3 puro, licença e templates vazios; nenhum cadastro real do vault.
- `../projects/nexo-ai/`: código, documentação e builds declarados do Nexo; SDK do ERP não é redistribuído.

As fontes locais continuam canônicas. Estas são cópias para restauração, não uma segunda versão autoral independente. Caminhos pessoais foram portabilizados nas cópias; os originais não foram editados. Nenhum arquivo de conta, config.toml real, chave, sessão, conversa, log bruto, banco, manifesto privado ou credencial temporária está incluído.

## Restauração manual

1. Revisar este backup e os manifestos antes de sobrescrever qualquer arquivo na máquina de destino. Preservar edições locais divergentes.
2. Copiar os perfis para a pasta de agentes do usuário e instalar as skills nas pastas de skills correspondentes. Conferir o formato de configuração aceito pelo aplicativo instalado; o config.toml pessoal não foi copiado.
3. Repor as regras globais somente após revisar diferenças. `%USERPROFILE%` em documentos representa a pasta do usuário, não um caminho literal universal.
4. Restaurar a biblioteca de engenharia a partir do commit fixado, no caminho canônico adotado pelo ambiente, e conferir as referências da skill. Não executar atualização automática de repositórios ou ferramentas.
5. Restaurar a automação do cérebro em `00 - Central/Automacao` do vault e os modelos em `90 - Templates`. Ajustar o launcher para o Python existente. O parser YAML já incluído mantém a versão original; nenhuma nota de cliente acompanha este modelo.
6. Para o Nexo, seguir o README do projeto. Preservar Java 21/Maven do receptor e alvo Java 8/Gradle do adaptador. Obter o SDK Sankhya autorizado separadamente e homologar na versão instalada.
7. Provisionar credenciais pelo mecanismo protegido do ambiente. As sessões temporárias de outubro expiraram e não são reaproveitáveis. Não publicar o perfil de demonstração ou expor o serviço local sem configuração própria.

## Limites deste PR

A auditoria completa local encontrou documentos, fontes de clientes, anexos e histórico fora das branches atuais. O backup público não é uma cópia integral do PC ou do vault. Esses materiais exigem triagem e destino privado apropriado. Este pacote prioriza o funcionamento dos agentes, suas regras e o Nexo, sem incluir dados operacionais privados.
