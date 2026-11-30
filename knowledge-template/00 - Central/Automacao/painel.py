"""Gera indicadores locais a partir de frontmatter operacional; nao le acessos."""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import math
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).with_name('vendor')))
import yaml

FOLDERS = ('04 - Demandas', '05 - Projetos', '09 - Diário e Apontamentos')
FIELDS = {'tipo_registro', 'status', 'empresa', 'projeto', 'demanda', 'proxima_acao',
          'responsavel_atual', 'horarios_confirmados', 'quantidade_horas',
          'horas_lancadas', 'status_lancamento'}
LABELS = {'capturada': 'Capturadas', 'planejada': 'Planejadas', 'em_andamento': 'Em andamento',
          'aguardando': 'Aguardando', 'bloqueada': 'Bloqueadas', 'concluida': 'Concluídas',
          'cancelada': 'Canceladas'}


def header(path):
    with path.open(encoding='utf-8-sig') as stream:
        if stream.readline().strip() != '---':
            raise ValueError('Sem frontmatter')
        lines = []
        for line in stream:
            if line.strip() == '---':
                data = yaml.safe_load(''.join(lines))
                if not isinstance(data, dict):
                    raise ValueError('Propriedades invalidas')
                return {key: data.get(key) for key in FIELDS}
            lines.append(line)
            if len(lines) > 300 or sum(map(len, lines)) > 32768:
                raise ValueError('Cabecalho excede limite')
    raise ValueError('Frontmatter incompleto')


def collect(vault):
    counts = Counter()
    statuses = Counter()
    confirmed_pending = confirmed_posted = 0.0
    for folder_name in FOLDERS:
        folder = vault / folder_name
        for path in folder.glob('*.md'):
            if path.resolve().parent != folder.resolve():
                counts['fora_escopo'] += 1
                continue
            counts['notas_inspecionadas'] += 1
            try:
                meta = header(path)
            except (OSError, ValueError, yaml.YAMLError):
                counts['metadados_invalidos'] += 1
                continue
            kind = meta.get('tipo_registro')
            if kind == 'demanda':
                counts['demandas'] += 1
                status = meta.get('status')
                statuses[LABELS.get(status, 'Outro ou não informado')] += 1
                if status not in ('concluida', 'cancelada'):
                    counts['demandas_abertas'] += 1
                    if any(not meta.get(field) for field in ('empresa', 'responsavel_atual', 'proxima_acao', 'status')):
                        counts['demandas_incompletas'] += 1
            elif kind == 'projeto':
                counts['projetos'] += 1
            elif kind == 'apontamento':
                counts['apontamentos'] += 1
                if meta.get('horarios_confirmados') is not True:
                    counts['horarios_a_confirmar'] += 1
                    continue
                quantity = meta.get('quantidade_horas')
                if isinstance(quantity, bool) or not isinstance(quantity, (int, float)) or not math.isfinite(quantity) or quantity <= 0:
                    counts['duracao_invalida'] += 1
                    continue
                counts['apontamentos_confirmados'] += 1
                if meta.get('horas_lancadas') is True or meta.get('status_lancamento') == 'lancado':
                    confirmed_posted += quantity
                else:
                    confirmed_pending += quantity
    return counts, statuses, confirmed_pending, confirmed_posted


def render(result):
    counts, statuses, pending, posted = result
    updated = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).isoformat(timespec='seconds')
    lines = ['---', 'tipo_registro: central', 'pagina: indicadores', 'gerenciado_por: painel-cerebro',
             '---', '', '# Indicadores', '', '[[00 - Central/Início|Início]] · [[00 - Central/Hoje|Hoje]] · [[00 - Central/Horas e OS|Horas e OS]]', '',
             '> [!info] Retrato dos registros', '> Atualizado em '+updated+'. Não é atualização em tempo real.',
             '> O agente pode atualizar este painel após alterações nas demandas e apontamentos.', '',
             '| O que precisa de atenção | Quantidade |', '|---|---:|',
             '| Demandas abertas | '+str(counts['demandas_abertas'])+' |',
             '| Demandas abertas com campos faltando | '+str(counts['demandas_incompletas'])+' |',
             '| Apontamentos aguardando confirmação de horário | '+str(counts['horarios_a_confirmar'])+' |',
             '| Durações confirmadas inválidas ou ausentes | '+str(counts['duracao_invalida'])+' |',
             '| Notas com cabeçalho inválido/ausente | '+str(counts['metadados_invalidos'])+' |', '',
             '## Demandas por situação', '']
    if statuses:
        lines += ['```mermaid', 'pie title Demandas registradas']
        lines += ['    "'+label+'" : '+str(amount) for label, amount in sorted(statuses.items())]
        lines += ['```', '']
    else:
        lines += ['Nenhuma demanda com metadados válidos encontrada.', '']
    lines += ['## Horas explicitamente confirmadas', '']
    if pending + posted > 0:
        lines += ['```mermaid', 'pie title Horas confirmadas']
        if pending > 0:
            lines += ['    "Ainda não lançadas" : '+format(pending, '.6f')]
        if posted > 0:
            lines += ['    "Lançadas" : '+format(posted, '.6f')]
        lines += ['```', '', '| Situação | Horas |', '|---|---:|',
                  '| Confirmadas e não lançadas | '+format(pending, '.2f')+' |',
                  '| Confirmadas e lançadas | '+format(posted, '.2f')+' |', '']
    else:
        lines += ['Ainda não há horas com confirmação explícita e duração válida. Isso não significa que não houve trabalho.', '']
    lines += ['## Como ler', '', '- Escopo: propriedades de notas nas pastas de demandas, projetos e diário/apontamentos; sem ler o corpo das notas.',
              '- Apontamentos antigos sem confirmação explícita ficam fora da soma até conferência. Diários não contam como apontamentos.',
              '- Campos ausentes não viram horas iguais a zero. Valores inválidos são sinalizados acima.',
              '- Todo o período disponível está incluído; sem comparação mensal ou horas por cliente nesta versão.',
              '- Não são consultadas notas de acesso, credenciais, contatos, e-mails ou anexos.',
              '- Este arquivo é gerado. Registre decisões nas demandas; não edite os totais manualmente.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vault', type=Path, default=Path.home() / 'Documents/Obsidian Vault')
    parser.add_argument('--audit-only', action='store_true')
    args = parser.parse_args()
    vault = args.vault.resolve()
    if not (vault / '.obsidian').is_dir():
        raise ValueError('Vault invalido')
    result = collect(vault)
    if args.audit_only:
        print(dict(result[0]))
        return
    target = vault / '00 - Central/Indicadores.md'
    original = target.read_bytes() if target.exists() else None
    if original is not None and b'gerenciado_por: painel-cerebro' not in original:
        raise ValueError('Destino existente nao gerenciado; preservado')
    text = render(result)
    temporary = target.with_name(target.name+'.snapshot.tmp')
    target.parent.mkdir(exist_ok=True)
    try:
        with temporary.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(text)
        if (target.read_bytes() if target.exists() else None) != original:
            raise ValueError('Painel mudou durante geracao; preservado')
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    print('Indicadores atualizados; nenhum dado de cliente exibido no terminal.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        print('Erro: '+str(error), file=sys.stderr)
        sys.exit(2)
