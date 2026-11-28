import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from simulador.cli import main


class TestCLI(unittest.TestCase):
    """Testes da interface de linha de comando."""
    
    def test_execucao_ok_fcfs(self):
        """Testa execução bem-sucedida com FCFS."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main(['--carga', 'cargas/verificacao_fcfs.json', '--politica', 'fcfs'])
        
        self.assertEqual(codigo, 0)
        output = stdout.getvalue()
        self.assertIn('Tempo total', output)
        self.assertIn('RELATÓRIO DE MÉTRICAS', output)
    
    def test_execucao_ok_rr(self):
        """Testa execução bem-sucedida com RR."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([
                '--carga', 'cargas/verificacao_fcfs.json',
                '--politica', 'rr',
                '--quantum', '2'
            ])
        
        self.assertEqual(codigo, 0)
        output = stdout.getvalue()
        self.assertIn('Tempo total', output)
    
    def test_execucao_ok_prioridade(self):
        """Testa execução bem-sucedida com política de prioridade."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([
                '--carga', 'cargas/verificacao_fcfs.json',
                '--politica', 'prioridade'
            ])
        
        self.assertEqual(codigo, 0)
        output = stdout.getvalue()
        self.assertIn('Tempo total', output)
    
    def test_rr_sem_quantum(self):
        """Testa RR sem quantum -> erro 2."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([
                '--carga', 'cargas/verificacao_fcfs.json',
                '--politica', 'rr'
            ])
        
        self.assertEqual(codigo, 2)
        err = stderr.getvalue()
        self.assertIn('erro:', err)
        self.assertIn('quantum', err)
    
    def test_politica_invalida(self):
        """Testa política inválida -> erro 2."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([
                '--carga', 'cargas/verificacao_fcfs.json',
                '--politica', 'invalida'
            ])
        
        self.assertEqual(codigo, 2)
        err = stderr.getvalue()
        # argparse pode imprimir "error:" (em inglês) ou nossa mensagem "erro:"
        self.assertTrue('error:' in err or 'erro:' in err)
    
    def test_carga_inexistente(self):
        """Testa arquivo de carga inexistente -> erro 2."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([
                '--carga', 'cargas/nao_existe.json',
                '--politica', 'fcfs'
            ])
        
        self.assertEqual(codigo, 2)
        err = stderr.getvalue()
        self.assertIn('erro:', err)
    
    def test_quantum_zero(self):
        """Testa quantum = 0 -> erro 2."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([
                '--carga', 'cargas/verificacao_fcfs.json',
                '--politica', 'rr',
                '--quantum', '0'
            ])
        
        self.assertEqual(codigo, 2)
        err = stderr.getvalue()
        self.assertIn('erro:', err)
    
    def test_log_criado(self):
        """Testa criação de arquivo de log."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / 'teste.log'
            stdout = io.StringIO()
            stderr = io.StringIO()
            
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                codigo = main([
                    '--carga', 'cargas/verificacao_fcfs.json',
                    '--politica', 'fcfs',
                    '--log', str(log_path)
                ])
            
            self.assertEqual(codigo, 0)
            self.assertTrue(log_path.exists())
            
            # Log está no arquivo
            with open(log_path, 'r') as f:
                log_content = f.read()
            self.assertIn('CONFIG', log_content)
            
            # Stdout não contém log (só métricas)
            output = stdout.getvalue()
            self.assertNotIn('[t=', output)
            self.assertIn('RELATÓRIO DE MÉTRICAS', output)
    
    def test_metricas_json_valido(self):
        """Testa geração de JSON de métricas válido."""
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / 'metricas.json'
            stdout = io.StringIO()
            stderr = io.StringIO()
            
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                codigo = main([
                    '--carga', 'cargas/verificacao_fcfs.json',
                    '--politica', 'fcfs',
                    '--metricas-json', str(json_path)
                ])
            
            self.assertEqual(codigo, 0)
            self.assertTrue(json_path.exists())
            
            # JSON é válido
            with open(json_path, 'r') as f:
                data = json.load(f)
            
            self.assertIn('tempo_total', data)
            self.assertIn('utilizacao_cpu', data)
            self.assertIn('metricas_processos', data)
    
    def test_determinismo(self):
        """Testa que duas execuções iguais geram mesmo log."""
        stdout1 = io.StringIO()
        stderr1 = io.StringIO()
        
        with contextlib.redirect_stdout(stdout1), contextlib.redirect_stderr(stderr1):
            codigo1 = main([
                '--carga', 'cargas/verificacao_fcfs.json',
                '--politica', 'fcfs',
                '--semente', '42'
            ])
        
        stdout2 = io.StringIO()
        stderr2 = io.StringIO()
        
        with contextlib.redirect_stdout(stdout2), contextlib.redirect_stderr(stderr2):
            codigo2 = main([
                '--carga', 'cargas/verificacao_fcfs.json',
                '--politica', 'fcfs',
                '--semente', '42'
            ])
        
        self.assertEqual(codigo1, 0)
        self.assertEqual(codigo2, 0)
        self.assertEqual(stdout1.getvalue(), stdout2.getvalue())
    
    def test_config_no_log(self):
        """Testa que CONFIG aparece no início do log."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / 'teste.log'
            stdout = io.StringIO()
            stderr = io.StringIO()
            
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                codigo = main([
                    '--carga', 'cargas/verificacao_fcfs.json',
                    '--politica', 'fcfs',
                    '--log', str(log_path),
                    '--semente', '123'
                ])
            
            self.assertEqual(codigo, 0)
            
            with open(log_path, 'r') as f:
                lines = f.readlines()
            
            # Procura o bloco CONFIG
            config_encontrado = False
            for line in lines:
                if 'CONFIG' in line:
                    config_encontrado = True
                    break
            
            self.assertTrue(config_encontrado)
            # CONFIG deve estar no início (primeiras 50 linhas)
            self.assertTrue(any('CONFIG' in l for l in lines[:50]))
    
    def test_verificacao_fcfs_retorno(self):
        """Testa valores de retorno da carga verificacao_fcfs com FCFS."""
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / 'metricas.json'
            stdout = io.StringIO()
            stderr = io.StringIO()
            
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                codigo = main([
                    '--carga', 'cargas/verificacao_fcfs.json',
                    '--politica', 'fcfs',
                    '--metricas-json', str(json_path)
                ])
            
            self.assertEqual(codigo, 0)
            
            with open(json_path, 'r') as f:
                data = json.load(f)
            
            # Processa em FCFS: P1 (5 ut), P2 (3 ut)
            # Processo 1: chegada 0, sai em 5, retorno = 5
            # Processo 2: chegada 1, espera 4, sai em 8, retorno = 7
            metricas_proc = data['metricas_processos']
            
            # Verifica retorno do processo 1 = 5 (chave é string no JSON)
            self.assertEqual(metricas_proc['1']['retorno'], 5)
            # Verifica retorno do processo 2 = 7 (chave é string no JSON)
            self.assertEqual(metricas_proc['2']['retorno'], 7)
    
    def test_threads_carregadas(self):
        """Testa carregamento de carga com múltiplas threads."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([
                '--carga', 'cargas/verificacao_threads.json',
                '--politica', 'fcfs'
            ])
        
        self.assertEqual(codigo, 0)
        output = stdout.getvalue()
        self.assertIn('Tempo total', output)
    
    def test_cpu_bound_carregada(self):
        """Testa carregamento de carga CPU-bound."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([
                '--carga', 'cargas/cpu_bound.json',
                '--politica', 'rr',
                '--quantum', '5'
            ])
        
        self.assertEqual(codigo, 0)
        output = stdout.getvalue()
        self.assertIn('Tempo total', output)
    
    def test_criacao_diretorio_log(self):
        """Testa criação automática de diretórios pais."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / 'a' / 'b' / 'c' / 'teste.log'
            stdout = io.StringIO()
            stderr = io.StringIO()
            
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                codigo = main([
                    '--carga', 'cargas/verificacao_fcfs.json',
                    '--politica', 'fcfs',
                    '--log', str(log_path)
                ])
            
            self.assertEqual(codigo, 0)
            self.assertTrue(log_path.exists())
    
    def test_criacao_diretorio_json(self):
        """Testa criação automática de diretórios pais para JSON."""
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / 'x' / 'y' / 'metricas.json'
            stdout = io.StringIO()
            stderr = io.StringIO()
            
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                codigo = main([
                    '--carga', 'cargas/verificacao_fcfs.json',
                    '--politica', 'fcfs',
                    '--metricas-json', str(json_path)
                ])
            
            self.assertEqual(codigo, 0)
            self.assertTrue(json_path.exists())


if __name__ == '__main__':
    unittest.main()
