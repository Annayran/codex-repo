# Modelo do cérebro de demandas

Código e templates de restauração, sem demandas, contatos, apontamentos, acessos ou dados de clientes.

Copiar `00 - Central/Automacao` e `90 - Templates` para o vault de destino após revisão. O Python procura o parser YAML já incluído em `vendor/yaml`; versão 6.0.3 e licença mantidas. Não há runtime Python, extensão nativa ou credencial empacotados.

Os testes usam vault temporário próprio; não devem escrever no vault real. Instalação de dependências ou mudanças no ambiente não são executadas por este backup.
