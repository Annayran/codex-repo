import contextlib
import csv
import datetime as dt
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cerebro


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / '.obsidian').mkdir()
        self.clock = dt.datetime(2026, 10, 22, 9, tzinfo=cerebro.ZONE)
        self.now_patch = patch('cerebro.now', side_effect=lambda: self.clock)
        self.now_patch.start()
        self.addCleanup(self.now_patch.stop)

    def invoke(self, *arguments):
        return cerebro.run(cerebro.parser().parse_args(['--vault', str(self.root), *arguments]))

    def create(self):
        return self.invoke('create', '--request-id', 'test-demand', '--title', 'Validar continuidade', '--company', '[[Empresa de teste]]', '--next', 'Analisar escopo')

    def pause(self, demand):
        self.invoke('start', '--demand', demand)
        self.clock += dt.timedelta(hours=2)
        return self.invoke('pause', '--description', 'Implementacao e validacao')

    def exported_rows(self):
        path = self.root / '00 - Central/Exportacao Z-One.csv'
        with path.open(encoding='utf-8-sig', newline='') as handle:
            return list(csv.DictReader(handle, delimiter=';'))

    def test_complete_workflow_and_idempotent_update(self):
        demand = self.create()
        self.invoke('update', '--demand', demand, '--status', 'em_andamento', '--next', 'Revisar', '--summary', 'Testes aprovados', '--event-id', 'execution-1')
        before = (self.root / demand).read_bytes()
        self.invoke('update', '--demand', demand, '--next', 'Outra acao', '--summary', 'Duplicado', '--event-id', 'execution-1')
        self.assertEqual(before, (self.root / demand).read_bytes())
        note = self.pause(demand)
        meta, _ = cerebro.load_note(self.root / note)
        self.assertFalse(meta['horarios_confirmados'])
        self.invoke('export')
        self.assertEqual(0, len(self.exported_rows()))
        self.invoke('confirm', '--note', note, '--start', '2026-10-22T09:00:00-03:00', '--end', '2026-10-22T11:00:00-03:00', '--break-minutes', '15')
        meta, _ = cerebro.load_note(self.root / note)
        self.assertEqual(1.75, meta['quantidade_horas'])
        self.assertEqual('nao_tentado', meta['status_lancamento'])
        self.assertFalse(meta['horas_lancadas'])
        self.invoke('export')
        self.assertEqual(1, len(self.exported_rows()))

    def test_reject_concurrent_session(self):
        demand = self.create()
        self.invoke('start', '--demand', demand)
        with self.assertRaisesRegex(ValueError, 'ativa'):
            self.invoke('start', '--demand', demand)

    def test_overlapping_work_is_not_counted_twice(self):
        demand = self.create()
        first = self.pause(demand)
        self.invoke('confirm', '--note', first, '--start', '2026-10-22T09:00:00-03:00', '--end', '2026-10-22T11:00:00-03:00')
        second = self.pause(demand)
        with self.assertRaisesRegex(ValueError, 'Sobreposicao'):
            self.invoke('confirm', '--note', second, '--start', '2026-10-22T10:00:00-03:00', '--end', '2026-10-22T12:00:00-03:00')

    def test_invalid_pause_and_path_cannot_modify_outside_vault(self):
        demand = self.create()
        note = self.pause(demand)
        with self.assertRaisesRegex(ValueError, 'invalidos'):
            self.invoke('confirm', '--note', note, '--start', '2026-10-22T09:00:00-03:00', '--end', '2026-10-22T10:00:00-03:00', '--break-minutes', '90')
        with self.assertRaisesRegex(ValueError, 'fora do vault'):
            self.invoke('start', '--demand', '../outside.md')

    def test_crash_after_note_write_does_not_duplicate(self):
        demand = self.create()
        self.invoke('start', '--demand', demand)
        state = (self.root / cerebro.RUNTIME / 'active.json').read_bytes()
        self.clock += dt.timedelta(hours=1)
        note = self.invoke('pause', '--description', 'Validacao')
        previous = (self.root / note).read_bytes()
        (self.root / cerebro.RUNTIME / 'active.json').write_bytes(state)
        self.invoke('pause', '--description', 'Repeticao apos interrupcao')
        self.assertEqual(previous, (self.root / note).read_bytes())
        self.assertEqual(1, len(list(cerebro.notes(self.root))))

    def test_existing_notes_are_preserved(self):
        folder = self.root / cerebro.HOURS
        folder.mkdir()
        old = folder / 'antigo.md'
        original = '---\ntipo_registro: apontamento\n---\nNota manual\n'
        old.write_text(original, encoding='utf-8')
        self.invoke('export')
        self.assertEqual(original, old.read_text(encoding='utf-8'))

    def test_secrets_are_rejected_before_creating_note(self):
        with self.assertRaisesRegex(ValueError, 'segredo'):
            self.invoke('create', '--request-id', 'test-secret', '--title', 'senha=example-test', '--company', 'Teste', '--next', 'Revisar')
        self.assertFalse((self.root / cerebro.DEMANDS).exists())

    def test_frontmatter_delimiter_in_text_and_create_retry(self):
        first = self.create()
        self.assertEqual(first, self.create())
        self.invoke('start', '--demand', first)
        self.clock += dt.timedelta(hours=1)
        note = self.invoke('pause', '--description', 'Correcao --- validacao')
        meta, _ = cerebro.load_note(self.root / note)
        self.assertEqual('Correcao --- validacao', meta['descricao'])

    def test_nan_rejected_and_concurrent_edit_preserved(self):
        note = self.pause(self.create())
        with self.assertRaisesRegex(ValueError, 'invalidos'):
            self.invoke('confirm', '--note', note, '--start', '2026-10-22T09:00:00-03:00', '--end', '2026-10-22T10:00:00-03:00', '--break-minutes', 'nan')
        path = self.root / note
        meta, body = cerebro.load_note(path)
        path.write_text(path.read_text(encoding='utf-8') + '\nEdicao do usuario', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'alterada'):
            cerebro.save_note(path, meta, body)
        self.assertIn('Edicao do usuario', path.read_text(encoding='utf-8'))

    def test_native_yaml_properties_remain_usable(self):
        note = self.pause(self.create())
        path = self.root / note
        meta, body = cerebro.load_note(path)
        native_yaml = cerebro.yaml.safe_dump(dict(meta), allow_unicode=True, sort_keys=True)
        native_yaml = native_yaml.replace("'2026-10-22'", '2026-10-22')
        native_yaml = native_yaml.replace("'2026-10-22T09:00:00-03:00'", '2026-10-22T09:00:00-03:00')
        self.assertIsInstance(cerebro.yaml.safe_load(native_yaml)['data'], dt.date)
        self.assertIsInstance(cerebro.yaml.safe_load(native_yaml)['inicio'], dt.datetime)
        path.write_text('---\n' + native_yaml + '---\n\n' + body, encoding='utf-8')
        self.invoke('confirm', '--note', note, '--start', '2026-10-22T09:00:00-03:00', '--end', '2026-10-22T10:00:00-03:00')
        meta, _ = cerebro.load_note(path)
        self.assertTrue(meta['horarios_confirmados'])
        self.invoke('export', '--date', '2026-10-22')
        self.assertEqual(1, len(self.exported_rows()))

    def test_repeated_windows_edits_do_not_accumulate_carriage_returns(self):
        demand = self.create()
        path = self.root / demand
        path.write_bytes(path.read_bytes().replace(b'\n', b'\r\n'))
        for index in range(3):
            self.invoke('update', '--demand', demand, '--next', 'Revisar', '--summary', 'Atualizacao', '--event-id', 'newline-' + str(index))
        raw = path.read_bytes()
        self.assertNotIn(b'\r', raw)
        self.assertEqual(3, raw.count(b'<!-- evento:newline-'))

    def test_complete_os_script_preserves_body_and_original_activity(self):
        note = self.pause(self.create())
        path = self.root / note
        original, body = cerebro.load_note(path)
        text = self.invoke('os', '--note', note,
                           '--entregavel', 'Relatorio de teste disponibilizado',
                           '--validacao-por', 'Responsavel ficticio',
                           '--validacao-canal', 'Canal de teste',
                           '--validacao-evidencia', 'Cenario de teste conferido',
                           '--pendencia', 'Conferir segundo cenario',
                           '--pendencia-acordada-com', 'Equipe ficticia',
                           '--pendencia-responsavel', 'Responsavel de teste',
                           '--pendencia-fup', '2026-10-23',
                           '--previsao', '2026-10-26')
        current, current_body = cerebro.load_note(path)
        self.assertEqual(body, current_body)
        self.assertEqual(original['descricao'], current['descricao'])
        self.assertEqual(['ENTREGÁVEL', 'VALIDAÇÃO', 'PENDÊNCIA', 'PREVISÃO'],
                         [line.split(':', 1)[0] for line in text.splitlines()])
        self.assertIn('Responsavel ficticio', text)
        self.assertIn('Cenario de teste conferido', text)
        self.assertIn('2026-10-23', text)
        self.assertIn('2026-10-26', text)
        for field in cerebro.OS_FIELDS:
            self.assertTrue(current[field])

    def test_missing_os_validation_does_not_imply_approval(self):
        note = self.pause(self.create())
        original, _ = cerebro.load_note(self.root / note)
        self.assertTrue(all(original[field] == '' for field in cerebro.OS_FIELDS))
        text = self.invoke('os', '--note', note, '--entregavel', 'Arquivo de teste')
        self.assertIn('VALIDAÇÃO: Por: Não informado; Canal: Não informado; Evidência: Não informada', text)
        self.assertIn('PREVISÃO: Não informada', text)
        self.assertIn('Acordada com: Não informado', text)
        self.assertNotIn('aprovad', text.lower())
        self.assertNotIn('Implementacao e validacao', text)

    def test_os_export_keeps_time_and_administrative_state_separate(self):
        note = self.pause(self.create())
        self.invoke('os', '--note', note, '--entregavel', 'Arquivo de teste')
        self.invoke('confirm', '--note', note, '--start', '2026-10-22T09:00:00-03:00',
                    '--end', '2026-10-22T11:00:00-03:00', '--break-minutes', '15')
        self.invoke('export')
        rows = self.exported_rows()
        self.assertEqual(1, len(rows))
        self.assertEqual('1.75', rows[0]['quantidade_horas'])
        self.assertEqual('15.0', rows[0]['intervalo_minutos'])
        self.assertEqual('Implementacao e validacao', rows[0]['descricao'])
        self.assertIn('ENTREGÁVEL: Arquivo de teste', rows[0]['descricao_os'])
        self.assertEqual(4, len(rows[0]['descricao_os'].splitlines()))
        meta, _ = cerebro.load_note(self.root / note)
        self.assertEqual('nao_tentado', meta['status_lancamento'])
        self.assertFalse(meta['horas_lancadas'])

    def test_os_rejects_outside_notes_and_preserves_legacy_notes(self):
        demand = self.create()
        original_demand = (self.root / demand).read_bytes()
        with self.assertRaisesRegex(ValueError, 'fora da pasta'):
            self.invoke('os', '--note', demand, '--entregavel', 'Teste')
        self.assertEqual(original_demand, (self.root / demand).read_bytes())
        folder = self.root / cerebro.HOURS
        folder.mkdir(exist_ok=True)
        legacy = folder / 'legado.md'
        original = b'---\ntipo_registro: apontamento\n---\nNota manual\n'
        legacy.write_bytes(original)
        with self.assertRaisesRegex(ValueError, 'nao gerenciada'):
            self.invoke('os', '--note', str(legacy.relative_to(self.root)), '--entregavel', 'Teste')
        self.assertEqual(original, legacy.read_bytes())

    def test_os_requires_fields_valid_dates_and_unposted_note(self):
        note = self.pause(self.create())
        path = self.root / note
        original = path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'pelo menos um'):
            self.invoke('os', '--note', note)
        with self.assertRaises(ValueError):
            self.invoke('os', '--note', note, '--pendencia-fup', '2026-02-30')
        with self.assertRaisesRegex(ValueError, 'ISO'):
            self.invoke('os', '--note', note, '--previsao', 'amanha')
        with self.assertRaisesRegex(ValueError, 'segredo'):
            self.invoke('os', '--note', note, '--validacao-evidencia', 'senha=example-test')
        self.assertEqual(original, path.read_bytes())
        meta, body = cerebro.load_note(path)
        meta['status_lancamento'] = 'lancado'
        cerebro.save_note(path, meta, body)
        with self.assertRaisesRegex(ValueError, 'ja lancado'):
            self.invoke('os', '--note', note, '--entregavel', 'Teste')

    def test_export_excludes_posted_status_even_if_hours_flag_is_false(self):
        note = self.pause(self.create())
        self.invoke('confirm', '--note', note, '--start', '2026-10-22T09:00:00-03:00',
                    '--end', '2026-10-22T10:00:00-03:00')
        path = self.root / note
        meta, body = cerebro.load_note(path)
        meta['status_lancamento'] = 'lancado'
        self.assertFalse(meta['horas_lancadas'])
        cerebro.save_note(path, meta, body)
        self.invoke('export')
        self.assertEqual([], self.exported_rows())
        current, _ = cerebro.load_note(path)
        self.assertEqual('lancado', current['status_lancamento'])
        self.assertFalse(current['horas_lancadas'])


if __name__ == '__main__':
    unittest.main()
