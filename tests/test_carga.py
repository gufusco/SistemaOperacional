import unittest
import json
import tempfile
from pathlib import Path
from simulador.carga import ErroCarga, Carga, carregar_carga


class TestCargaValida(unittest.TestCase):
    """Testa carregamento de carga JSON válida."""
    
    def test_carga_minima_valida(self):
        """Testa carga válida mínima."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [
                        {
                            "id": 1,
                            "passos": [
                                {"tipo": "CPU", "duracao": 1}
                            ]
                        }
                    ]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            carga = carregar_carga(caminho)
            self.assertIsInstance(carga, Carga)
            self.assertEqual(len(carga.processos), 1)
            self.assertEqual(carga.processos[0]["id"], 1)
        finally:
            Path(caminho).unlink()
    
    def test_carga_multiplos_processos(self):
        """Testa carga com múltiplos processos."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                },
                {
                    "id": 2,
                    "chegada": 5,
                    "prioridade": 1,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 2}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            carga = carregar_carga(caminho)
            self.assertEqual(len(carga.processos), 2)
        finally:
            Path(caminho).unlink()


class TestArquivoNaoExiste(unittest.TestCase):
    """Testa erro quando arquivo não existe."""
    
    def test_arquivo_inexistente(self):
        """Levanta ErroCarga se arquivo não existe."""
        with self.assertRaises(ErroCarga) as ctx:
            carregar_carga("/inexistente/caminho/arquivo.json")
        self.assertIn("arquivo nao existe", str(ctx.exception))
        self.assertIn("arquivo.json", str(ctx.exception))


class TestJSONInvalido(unittest.TestCase):
    """Testa erro com JSON inválido."""
    
    def test_json_invalido(self):
        """Levanta ErroCarga se JSON é inválido."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{ invalid json }")
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("JSON invalido", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestChaveProcessosAusente(unittest.TestCase):
    """Testa validação: chave 'processos' obrigatória."""
    
    def test_chave_processos_ausente(self):
        """Levanta ErroCarga se 'processos' está ausente."""
        dados = {}
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("'processos'", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestProcessosVazio(unittest.TestCase):
    """Testa validação: 'processos' não pode estar vazio."""
    
    def test_processos_vazio(self):
        """Levanta ErroCarga se 'processos' é vazio."""
        dados = {"processos": []}
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("nao pode estar vazio", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestIDProcessoInvalido(unittest.TestCase):
    """Testa validação: id de processo deve ser inteiro >= 1."""
    
    def test_id_nao_inteiro(self):
        """Levanta ErroCarga se id não é inteiro."""
        dados = {
            "processos": [
                {
                    "id": "abc",
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("id deve ser inteiro", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_id_zero(self):
        """Levanta ErroCarga se id é 0."""
        dados = {
            "processos": [
                {
                    "id": 0,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("id deve ser >= 1", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_id_negativo(self):
        """Levanta ErroCarga se id é negativo."""
        dados = {
            "processos": [
                {
                    "id": -1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("id deve ser >= 1", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_id_duplicado(self):
        """Levanta ErroCarga se ids de processo são duplicados."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                },
                {
                    "id": 1,
                    "chegada": 5,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("duplicado", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_id_booleano(self):
        """Levanta ErroCarga se id é booleano."""
        dados = {
            "processos": [
                {
                    "id": True,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("id deve ser inteiro", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestChegadaInvalida(unittest.TestCase):
    """Testa validação: chegada deve ser inteiro >= 0."""
    
    def test_chegada_nao_inteiro(self):
        """Levanta ErroCarga se chegada não é inteiro."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": "abc",
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("chegada deve ser inteiro", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_chegada_negativa(self):
        """Levanta ErroCarga se chegada é negativa."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": -1,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("chegada deve ser >= 0", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestPrioridadeInvalida(unittest.TestCase):
    """Testa validação: prioridade deve ser inteiro >= 0."""
    
    def test_prioridade_nao_inteiro(self):
        """Levanta ErroCarga se prioridade não é inteiro."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": "abc",
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("prioridade deve ser inteiro", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_prioridade_negativa(self):
        """Levanta ErroCarga se prioridade é negativa."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": -1,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("prioridade deve ser >= 0", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestThreadsValidas(unittest.TestCase):
    """Testa validação de threads."""
    
    def test_threads_vazio(self):
        """Levanta ErroCarga se threads está vazio."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": []
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("deve ter >= 1 thread", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_thread_id_duplicado(self):
        """Levanta ErroCarga se ids de thread são duplicados."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [
                        {"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]},
                        {"id": 1, "passos": [{"tipo": "CPU", "duracao": 1}]}
                    ]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("duplicado", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestPassosCPU(unittest.TestCase):
    """Testa validação de passos CPU."""
    
    def test_passo_cpu_duracao_invalida(self):
        """Levanta ErroCarga se duracao não é inteiro >= 1."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "CPU", "duracao": 0}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("duracao deve ser >= 1", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestPassosMEM(unittest.TestCase):
    """Testa validação de passos MEM."""
    
    def test_passo_mem_endereco_invalido(self):
        """Levanta ErroCarga se endereco não é inteiro >= 0."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "MEM", "endereco": -1}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("endereco deve ser >= 0", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestPassosIO(unittest.TestCase):
    """Testa validação de passos IO."""
    
    def test_passo_io_dispositivo_invalido(self):
        """Levanta ErroCarga se dispositivo inválido."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "IO", "dispositivo": "impressora"}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("dispositivo", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_passo_io_tamanho_opciona_default(self):
        """IO com tamanho opcional, default 1."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [
                        {"id": 1, "passos": [
                            {"tipo": "IO", "dispositivo": "disco"}
                        ]}
                    ]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            carga = carregar_carga(caminho)
            self.assertEqual(len(carga.processos), 1)
        finally:
            Path(caminho).unlink()


class TestPassosIOAsync(unittest.TestCase):
    """Testa validação de passos IO_ASYNC."""
    
    def test_passo_io_async_requer_rotulo(self):
        """Levanta ErroCarga se IO_ASYNC sem rotulo."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "IO_ASYNC", "dispositivo": "disco"}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("rotulo", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestPassosAWAIT(unittest.TestCase):
    """Testa validação de passos AWAIT."""
    
    def test_passo_await_rotulo_indefinido(self):
        """Levanta ErroCarga se AWAIT referencia rotulo indefinido."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [{"id": 1, "passos": [{"tipo": "AWAIT", "rotulo": "x"}]}]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("nao foi definido", str(ctx.exception))
        finally:
            Path(caminho).unlink()


class TestPassosArquivos(unittest.TestCase):
    """Testa validação de passos de arquivo."""
    
    def test_passo_arq_criar_caminho_invalido(self):
        """Levanta ErroCarga se caminho não começa com '/'."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [
                        {"id": 1, "passos": [
                            {"tipo": "ARQ_CRIAR", "caminho": "relativo.txt", "arquivo_tipo": "arquivo"}
                        ]}
                    ]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("caminho deve comecar com '/'", str(ctx.exception))
        finally:
            Path(caminho).unlink()
    
    def test_passo_arq_abrir_rotulo_unico(self):
        """ARQ_ABRIR requer rotulo string único."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [
                        {"id": 1, "passos": [
                            {"tipo": "ARQ_ABRIR", "caminho": "/a.txt", "modo": "r", "rotulo": "f"}
                        ]}
                    ]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            carga = carregar_carga(caminho)
            self.assertEqual(len(carga.processos), 1)
        finally:
            Path(caminho).unlink()
    
    def test_passo_arq_escrever_rotulo_nao_aberto(self):
        """Levanta ErroCarga se ARQ_ESCREVER usa rotulo não aberto."""
        dados = {
            "processos": [
                {
                    "id": 1,
                    "chegada": 0,
                    "prioridade": 0,
                    "threads": [
                        {"id": 1, "passos": [
                            {"tipo": "ARQ_ESCREVER", "rotulo": "f", "bytes": 10}
                        ]}
                    ]
                }
            ]
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name
        
        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("nao foi aberto", str(ctx.exception))
        finally:
            Path(caminho).unlink()

    def test_permissoes_de_criacao_com_tipo_invalido(self):
        dados = {
            "processos": [{
                "id": 1, "chegada": 0, "prioridade": 0,
                "threads": [{"id": 1, "passos": [{
                    "tipo": "ARQ_CRIAR", "caminho": "/a",
                    "arquivo_tipo": "arquivo", "permissoes": [],
                }]}],
            }]
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name

        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("permissoes deve ser", str(ctx.exception))
        finally:
            Path(caminho).unlink()

    def test_descritor_pode_ser_referenciado_por_outra_thread_do_processo(self):
        dados = {
            "processos": [{
                "id": 1, "chegada": 0, "prioridade": 0,
                "threads": [
                    {"id": 1, "passos": [{
                        "tipo": "ARQ_ABRIR", "caminho": "/a",
                        "modo": "r", "rotulo": "f",
                    }]},
                    {"id": 2, "passos": [{
                        "tipo": "ARQ_FECHAR", "rotulo": "f",
                    }]},
                ],
            }]
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name

        try:
            carga = carregar_carga(caminho)
            self.assertEqual(len(carga.processos), 1)
        finally:
            Path(caminho).unlink()

    def test_thread_invalida_gera_erro_carga_objetivo(self):
        dados = {
            "processos": [{
                "id": 1, "chegada": 0, "prioridade": 0,
                "threads": ["invalida"],
            }]
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(dados, f)
            caminho = f.name

        try:
            with self.assertRaises(ErroCarga) as ctx:
                carregar_carga(caminho)
            self.assertIn("nao eh um dicionario", str(ctx.exception))
        finally:
            Path(caminho).unlink()


if __name__ == '__main__':
    unittest.main()
