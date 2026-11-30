"""CLI local do cerebro de demandas. Parser YAML isolado; sem rede."""
import argparse
import contextlib
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import uuid

sys.path.insert(0, str(Path(__file__).with_name('vendor')))
import yaml

ZONE = dt.timezone(dt.timedelta(hours=-3), 'America/Sao_Paulo')
DEFAULT_VAULT = Path.home() / 'Documents' / 'Obsidian Vault'
DEMANDS = '04 - Demandas'
HOURS = '09 - Diário e Apontamentos'
RUNTIME = '.cerebro-runtime'
OS_FIELDS = ('entregavel', 'validacao_por', 'validacao_canal', 'validacao_evidencia',
             'pendencia', 'pendencia_acordada_com', 'pendencia_responsavel',
             'pendencia_fup', 'previsao')


def now():
    return dt.datetime.now(ZONE)


def safe_text(text):
    if re.search(r'(?i)(?:password|senha|token|secret|api[_-]?key)\s*[:=]\s*\S+|-----BEGIN .*PRIVATE KEY|://[^\s/@]+:[^\s/@]+@', text):
        raise ValueError('Possivel segredo: use uma referencia ao gerenciador de senhas.')
    return text


def contained(root, relative):
    result = (root / relative).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError('Caminho fora do vault.')
    return result


def load_note(path):
    raw = path.read_bytes()
    text = re.sub(r'\r+\n', '\n', raw.decode('utf-8-sig'))
    match = re.match(r'^---\r?\n(.*?)\r?\n---(?:\r?\n|$)', text, re.S)
    if not match:
        raise ValueError('Nota sem frontmatter gerenciado.')
    try:
        parsed = yaml.safe_load(match.group(1))
        if not isinstance(parsed, dict):
            raise ValueError('Frontmatter deve ser um mapa.')
        meta = NoteMetadata(normalize_dates(parsed))
    except yaml.YAMLError:
        raise ValueError('Frontmatter YAML invalido; corrigir antes de continuar.')
    if meta.get('gerenciado_por') != 'cerebro-demandas':
        raise ValueError('Nota nao gerenciada por este utilitario.')
    meta.revision = hashlib.sha256(raw).hexdigest()
    return meta, text[match.end():].lstrip('\r\n')


class NoteMetadata(dict):
    revision = None


def normalize_dates(value):
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: normalize_dates(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_dates(item) for item in value]
    return value


def save_note(path, meta, body, create=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    # JSON rejeita valores nao finitos; YAML preserva edicao nativa de Properties.
    json.dumps(meta, ensure_ascii=False, allow_nan=False, default=str)
    text = '---\n' + yaml.safe_dump(dict(meta), allow_unicode=True, sort_keys=False) + '---\n\n' + body
    if create:
        with path.open('x', encoding='utf-8', newline='\n') as handle:
            handle.write(text)
    else:
        temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            temporary.write_text(text, encoding='utf-8', newline='\n')
            expected = getattr(meta, 'revision', None)
            if expected and hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError('Nota alterada desde a leitura; operacao cancelada para preservar a edicao.')
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink()


@contextlib.contextmanager
def lock(vault):
    runtime = contained(vault, RUNTIME)
    runtime.mkdir(exist_ok=True)
    lock_path = runtime / 'operation.lock'
    try:
        descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise ValueError('Outra operacao esta ativa. Se houve interrupcao, verificar o lock antes de remove-lo.')
    try:
        os.close(descriptor)
        yield runtime
    finally:
        lock_path.unlink(missing_ok=True)


def read_state(runtime):
    path = runtime / 'active.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def notes(vault):
    for path in contained(vault, HOURS).glob('*.md'):
        try:
            meta, body = load_note(path)
        except ValueError:
            if 'cerebro-demandas' in path.read_text(encoding='utf-8-sig'):
                raise ValueError('Apontamento gerenciado invalido; corrigir antes de exportar ou confirmar horarios.')
            continue
        if meta.get('tipo_registro') == 'apontamento':
            yield path, meta, body


def parse_timestamp(value):
    result = value if isinstance(value, dt.datetime) else dt.datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError('Horario deve incluir offset, por exemplo 2026-10-22T09:00:00-03:00.')
    return result


def demand(vault, relative):
    path = contained(vault, relative)
    if not path.is_relative_to(contained(vault, DEMANDS)) or path.suffix != '.md':
        raise ValueError('Selecione uma nota em 04 - Demandas.')
    return path, *load_note(path)


def format_os(meta):
    def value(field, missing='Não informado'):
        content = meta.get(field)
        return str(content).strip() if content is not None and str(content).strip() else missing

    return '\n'.join((
        'ENTREGÁVEL: ' + value('entregavel'),
        'VALIDAÇÃO: Por: ' + value('validacao_por')
        + '; Canal: ' + value('validacao_canal')
        + '; Evidência: ' + value('validacao_evidencia', 'Não informada'),
        'PENDÊNCIA: ' + value('pendencia', 'Não informada')
        + '; Acordada com: ' + value('pendencia_acordada_com')
        + '; Responsável: ' + value('pendencia_responsavel')
        + '; FUP: ' + value('pendencia_fup'),
        'PREVISÃO: ' + value('previsao', 'Não informada'),
    ))


def run(args):
    vault = Path(args.vault).resolve()
    if not vault.is_dir() or not (vault / '.obsidian').is_dir():
        raise ValueError('Vault inexistente ou sem .obsidian.')
    with lock(vault) as runtime:
        if args.command == 'create':
            safe_text(args.title)
            safe_text(args.next)
            for value in (args.company, args.project, args.os):
                safe_text(value)
            request_id = args.request_id
            if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', request_id):
                raise ValueError('ID de requisicao invalido.')
            identifier = 'DEM-' + hashlib.sha256(request_id.encode()).hexdigest()[:16]
            filename = identifier + '.md'
            destination = contained(vault, DEMANDS) / filename
            if destination.exists():
                existing, _ = load_note(destination)
                if existing.get('request_id') != request_id:
                    raise ValueError('Colisao de identificador; nenhuma nota alterada.')
                return str(Path(DEMANDS) / filename)
            meta = dict(tipo_registro='demanda', tipo='solicitacao', id_demanda=identifier,
                        request_id=request_id,
                        gerenciado_por='cerebro-demandas', empresa=args.company, projeto=args.project,
                        status='capturada', prioridade='media', responsavel_atual='eu',
                        data_recebimento=now().date().isoformat(), proxima_acao=args.next,
                        numero_os=args.os, status_os='pendente' if args.os else 'nao_aplicavel',
                        horas_realizadas=0, conferencia_administrativa=False,
                        status_revisao='nao_iniciada', status_entrega='local',
                        ultima_atualizacao=now().isoformat(), tags=['demanda'])
            save_note(destination, meta,
                      '# ' + args.title + '\n\n## Contexto\n\n## Criterios de conclusao\n\n- [ ] Definir resultado esperado\n\n## Continuidade dos agentes\n\n## Historico e decisoes\n', create=True)
            return str(Path(DEMANDS) / filename)
        if args.command == 'status':
            state = read_state(runtime)
            return json.dumps(state or {'sessao_ativa': False}, ensure_ascii=False)
        if args.command == 'start':
            if read_state(runtime):
                raise ValueError('Ja existe uma sessao ativa; pause antes de iniciar outra.')
            path, meta, _ = demand(vault, args.demand)
            state = dict(id=uuid.uuid4().hex, demanda=path.relative_to(vault).as_posix(),
                         inicio=now().isoformat(), empresa=meta.get('empresa'),
                         projeto=meta.get('projeto'), numero_os=meta.get('numero_os'))
            with (runtime / 'active.json').open('x', encoding='utf-8') as handle:
                json.dump(state, handle, ensure_ascii=False)
            return 'Sessao iniciada. Intervalo sera rascunho ate confirmacao.'
        if args.command == 'pause':
            safe_text(args.description)
            state = read_state(runtime)
            if not state:
                raise ValueError('Nao existe sessao ativa.')
            end = now()
            start = parse_timestamp(state['inicio'])
            if end <= start:
                raise ValueError('Relogio anterior ao inicio; conferir horarios.')
            identifier = 'APT-' + state['id']
            path = contained(vault, HOURS) / (identifier + '.md')
            if not path.exists():
                meta = dict(tipo_registro='apontamento', gerenciado_por='cerebro-demandas',
                            id_apontamento=identifier, data=start.astimezone(ZONE).date().isoformat(),
                            empresa=state.get('empresa'), projeto=state.get('projeto'),
                            demanda='[[' + str(Path(state['demanda']).with_suffix('')).replace('\\', '/') + ']]',
                            numero_os=state.get('numero_os'), inicio=start.isoformat(), fim=end.isoformat(),
                            produto='', servico='', consultor='', item_os='', total_itens_os='',
                            numero_os_parceiro='', numero_os_relacionada='', motivo='',
                            intervalo_minutos=0, quantidade_horas=round((end-start).total_seconds()/3600, 6),
                            descricao=args.description, horarios_confirmados=False, origem_horarios='cronometro',
                            status_os='pendente', status_lancamento='nao_tentado', horas_lancadas=False,
                            tentativa_lancamento_em='', quantidade_tentativas=0, motivo_nao_lancamento='',
                            mensagem_erro='', bloqueado_por='', proxima_tentativa='', data_lancamento='',
                            conferencia_administrativa=False, tags=['apontamento'],
                            **{field: '' for field in OS_FIELDS})
                save_note(path, meta, '# Apontamento — rascunho\n\nConferir horarios e atividade antes de lancar no Z-One.\n', create=True)
            else:
                previous, _ = load_note(path)
                if previous.get('id_apontamento') != identifier:
                    raise ValueError('Conflito de apontamento; estado ativo preservado.')
            (runtime / 'active.json').unlink()
            return str(path.relative_to(vault))
        if args.command == 'os':
            supplied = {field: getattr(args, field) for field in OS_FIELDS
                        if getattr(args, field) is not None}
            if not supplied:
                raise ValueError('Informe pelo menos um campo do roteiro de OS.')
            path = contained(vault, args.note)
            if not path.is_relative_to(contained(vault, HOURS)) or path.suffix != '.md':
                raise ValueError('Apontamento fora da pasta de horas.')
            meta, body = load_note(path)
            if (meta.get('tipo_registro') != 'apontamento' or meta.get('horas_lancadas')
                    or meta.get('status_lancamento') == 'lancado'):
                raise ValueError('Registro invalido ou ja lancado; nao alterar silenciosamente.')
            for field, value in supplied.items():
                safe_text(value)
                if field in ('pendencia_fup', 'previsao') and value:
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                        raise ValueError('Data do roteiro deve usar ISO AAAA-MM-DD.')
                    dt.date.fromisoformat(value)
            meta.update(supplied)
            save_note(path, meta, body)
            return format_os(meta)
        if args.command == 'confirm':
            path = contained(vault, args.note)
            if not path.is_relative_to(contained(vault, HOURS)):
                raise ValueError('Apontamento fora da pasta de horas.')
            meta, body = load_note(path)
            if meta.get('tipo_registro') != 'apontamento' or meta.get('horas_lancadas'):
                raise ValueError('Registro invalido ou ja lancado; nao alterar silenciosamente.')
            start, end = parse_timestamp(args.start), parse_timestamp(args.end)
            minutes = (end-start).total_seconds()/60 - args.break_minutes
            if not math.isfinite(args.break_minutes) or not math.isfinite(minutes) or end <= start or args.break_minutes < 0 or minutes <= 0:
                raise ValueError('Intervalo ou pausas invalidos.')
            for other, record, _ in notes(vault):
                if other == path or not record.get('horarios_confirmados'):
                    continue
                other_start, other_end = parse_timestamp(record['inicio']), parse_timestamp(record['fim'])
                if start < other_end and end > other_start:
                    raise ValueError('Sobreposicao com outro apontamento confirmado; divida em intervalos nao sobrepostos.')
            meta.update(inicio=start.isoformat(), fim=end.isoformat(), intervalo_minutos=args.break_minutes,
                        quantidade_horas=round(minutes/60, 6), horarios_confirmados=True,
                        data=start.astimezone(ZONE).date().isoformat(), confirmado_em=now().isoformat())
            save_note(path, meta, body)
            return 'Horario confirmado; Z-One continua nao_tentado. Conferir tambem apontamentos antigos nao gerenciados.'
        if args.command == 'update':
            path, meta, body = demand(vault, args.demand)
            safe_text(args.next)
            safe_text(args.summary)
            if args.status:
                meta['status'] = args.status
            meta.update(proxima_acao=args.next, ultima_atualizacao=now().isoformat())
            if meta.get('status') == 'concluida':
                meta['data_conclusao'] = now().date().isoformat()
            event_id = args.event_id or uuid.uuid4().hex
            if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', event_id):
                raise ValueError('ID de evento invalido.')
            marker = '<!-- evento:' + event_id + ' -->'
            if marker in body:
                return 'Evento ja registrado; nenhuma alteracao.'
            body += '\n' + marker + '\n- ' + now().isoformat() + ' — ' + args.summary + '\n'
            save_note(path, meta, body)
            return 'Continuidade atualizada.'
        if args.command == 'export':
            output = io.StringIO(newline='')
            writer = csv.writer(output, delimiter=';')
            columns = ('id_apontamento', 'data', 'empresa', 'projeto', 'demanda', 'produto', 'servico',
                       'consultor', 'numero_os', 'item_os', 'total_itens_os', 'numero_os_parceiro',
                       'numero_os_relacionada', 'inicio', 'fim', 'intervalo_minutos',
                       'quantidade_horas', 'descricao', 'descricao_os')
            writer.writerow(columns)
            count = 0
            for _, record, _ in sorted(notes(vault), key=lambda item: str(item[1].get('inicio', ''))):
                if (not record.get('horarios_confirmados') or record.get('horas_lancadas')
                        or record.get('status_lancamento') == 'lancado'):
                    continue
                if args.date and str(record.get('data')) != args.date:
                    continue
                values = [format_os(record) if key == 'descricao_os' else record.get(key, '')
                          for key in columns]
                # Neutralizar formulas ao abrir CSV em uma planilha.
                values = ["'" + value if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t', '\r')) else value for value in values]
                writer.writerow(values)
                count += 1
            destination = contained(vault, '00 - Central/Exportacao Z-One.csv')
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(output.getvalue(), encoding='utf-8-sig', newline='')
            return f'{count} apontamento(s) preparado(s). Nenhum lancamento realizado. Apenas notas gerenciadas sao exportadas.'
        raise ValueError('Comando desconhecido.')


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--vault', default=str(DEFAULT_VAULT))
    sub = p.add_subparsers(dest='command', required=True)
    create = sub.add_parser('create')
    create.add_argument('--title', required=True)
    create.add_argument('--request-id', required=True)
    create.add_argument('--company', required=True)
    create.add_argument('--project', default='')
    create.add_argument('--os', default='')
    create.add_argument('--next', required=True)
    sub.add_parser('status')
    start = sub.add_parser('start')
    start.add_argument('--demand', required=True)
    pause = sub.add_parser('pause')
    pause.add_argument('--description', required=True)
    os_script = sub.add_parser('os')
    os_script.add_argument('--note', required=True)
    for field in OS_FIELDS:
        os_script.add_argument('--' + field.replace('_', '-'))
    confirm = sub.add_parser('confirm')
    confirm.add_argument('--note', required=True)
    confirm.add_argument('--start', required=True)
    confirm.add_argument('--end', required=True)
    confirm.add_argument('--break-minutes', type=float, default=0)
    update = sub.add_parser('update')
    update.add_argument('--demand', required=True)
    update.add_argument('--next', required=True)
    update.add_argument('--summary', required=True)
    update.add_argument('--event-id')
    update.add_argument('--status', choices=['capturada', 'planejada', 'em_andamento', 'aguardando', 'bloqueada', 'concluida', 'cancelada'])
    export = sub.add_parser('export')
    export.add_argument('--date')
    return p


if __name__ == '__main__':
    try:
        print(run(parser().parse_args()))
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as error:
        print('Erro: ' + str(error), file=sys.stderr)
        sys.exit(2)
