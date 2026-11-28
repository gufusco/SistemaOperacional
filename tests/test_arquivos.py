import unittest

from simulador.arquivos import (
    CaminhoInvalido,
    OperacaoInvalida,
    PermissaoNegada,
    SistemaArquivos,
)
from simulador.carga import Carga
from simulador.configuracao import Configuracao
from simulador.sistema import Sistema


class TestSistemaArquivos(unittest.TestCase):
    def setUp(self):
        self.fs = SistemaArquivos()

    def test_raiz_e_arvore_hierarquica(self):
        self.fs.criar("/docs", "diretorio")
        self.fs.criar("/docs/a.txt", "arquivo")
        self.assertEqual(self.fs.listar("/docs"), ["a.txt"])

    def test_criar_exige_pai_existente(self):
        with self.assertRaises(CaminhoInvalido):
            self.fs.criar("/ausente/a.txt", "arquivo")

    def test_escrita_aloca_blocos_de_quatro_bytes(self):
        self.fs.criar("/a", "arquivo")
        descritor = self.fs.abrir("/a", "w")
        self.fs.escrever(descritor, 9)
        no = self.fs.localizar("/a")
        self.assertEqual(no.tamanho, 9)
        blocos = self.fs.blocos_do(no)
        self.assertEqual(len(blocos), 3)
        self.assertEqual(
            [self.fs.tabela_blocos[numero].proximo for numero in blocos],
            [blocos[1], blocos[2], None],
        )

    def test_leitura_eh_parcial_e_avanca_cursor(self):
        self.fs.criar("/a", "arquivo")
        descritor = self.fs.abrir("/a", "w")
        self.fs.escrever(descritor, 3)
        self.fs.fechar(descritor)
        descritor = self.fs.abrir("/a", "r")
        self.assertEqual(self.fs.ler(descritor, 10), 3)
        self.assertEqual(self.fs.ler(descritor, 1), 0)

    def test_modo_w_trunca_e_reinicia_cursor(self):
        self.fs.criar("/a", "arquivo")
        d = self.fs.abrir("/a", "w")
        self.fs.escrever(d, 8)
        self.fs.fechar(d)
        d = self.fs.abrir("/a", "w")
        self.assertEqual(d.cursor, 0)
        self.assertEqual(self.fs.localizar("/a").tamanho, 0)

    def test_permissao_incompativel(self):
        self.fs.criar("/a", "arquivo", "r")
        with self.assertRaises(PermissaoNegada):
            self.fs.abrir("/a", "w")

    def test_remocao_respeita_raiz_vazio_e_uso(self):
        self.fs.criar("/p", "diretorio")
        self.fs.criar("/p/a", "arquivo")
        with self.assertRaises(OperacaoInvalida):
            self.fs.remover("/p")
        d = self.fs.abrir("/p/a", "r")
        with self.assertRaises(OperacaoInvalida):
            self.fs.remover("/p/a")
        self.fs.fechar(d)
        self.fs.remover("/p/a")
        self.fs.remover("/p")
        with self.assertRaises(OperacaoInvalida):
            self.fs.remover("/")

    def test_operacoes_arq_usam_disco_pelo_tamanho_efetivo(self):
        carga = Carga([{
            "id": 1, "chegada": 0, "prioridade": 0,
            "threads": [{"id": 1, "passos": [
                {"tipo": "ARQ_CRIAR", "caminho": "/a", "arquivo_tipo": "arquivo"},
                {"tipo": "ARQ_ABRIR", "caminho": "/a", "modo": "w", "rotulo": "f"},
                {"tipo": "ARQ_ESCREVER", "rotulo": "f", "bytes": 9},
                {"tipo": "ARQ_FECHAR", "rotulo": "f"},
            ]}],
        }])
        sistema = Sistema(Configuracao(tempo_disco=2), carga)
        sistema.executar()
        inicio = [l for l in sistema.simulacao.log.linhas() if "IO_INICIO" in l]
        self.assertEqual(len(inicio), 1)
        self.assertIn("duracao=18", inicio[0])

    def test_descritores_sao_compartilhados_entre_threads_do_processo(self):
        carga = Carga([{
            "id": 1, "chegada": 0, "prioridade": 0,
            "threads": [
                {"id": 1, "passos": [
                    {"tipo": "ARQ_CRIAR", "caminho": "/a", "arquivo_tipo": "arquivo"},
                    {"tipo": "ARQ_ABRIR", "caminho": "/a", "modo": "r", "rotulo": "f"},
                ]},
                {"id": 2, "passos": [
                    {"tipo": "ARQ_FECHAR", "rotulo": "f"},
                ]},
            ],
        }])
        sistema = Sistema(Configuracao(), carga)

        sistema.executar()

        self.assertEqual(sistema.processos[1].pcb.tabela_arquivos_abertos, {})
        self.assertEqual(sistema.arquivos.tabela_global_abertos, {})
        log = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("rotulo=f", log)
        self.assertIn("descritor fechado", log)

    def test_finalizacao_fecha_descritores_abertos(self):
        carga = Carga([{
            "id": 1, "chegada": 0, "prioridade": 0,
            "threads": [{"id": 1, "passos": [
                {"tipo": "ARQ_CRIAR", "caminho": "/a", "arquivo_tipo": "arquivo"},
                {"tipo": "ARQ_ABRIR", "caminho": "/a", "modo": "r", "rotulo": "f"},
            ]}],
        }])
        sistema = Sistema(Configuracao(), carga)

        sistema.executar()

        self.assertEqual(sistema.processos[1].pcb.tabela_arquivos_abertos, {})
        self.assertEqual(sistema.arquivos.tabela_global_abertos, {})
        log = "\n".join(sistema.simulacao.log.linhas())
        self.assertIn("automatico=sim", log)

    def test_operacoes_de_arquivo_sao_registradas_no_log(self):
        carga = Carga([{
            "id": 1, "chegada": 0, "prioridade": 0,
            "threads": [{"id": 1, "passos": [
                {"tipo": "ARQ_CRIAR", "caminho": "/p", "arquivo_tipo": "diretorio"},
                {"tipo": "ARQ_CRIAR", "caminho": "/p/a", "arquivo_tipo": "arquivo"},
                {"tipo": "ARQ_ABRIR", "caminho": "/p/a", "modo": "w", "rotulo": "w"},
                {"tipo": "ARQ_ESCREVER", "rotulo": "w", "bytes": 9},
                {"tipo": "ARQ_FECHAR", "rotulo": "w"},
                {"tipo": "ARQ_ABRIR", "caminho": "/p/a", "modo": "r", "rotulo": "r"},
                {"tipo": "ARQ_LER", "rotulo": "r", "bytes": 3},
                {"tipo": "ARQ_FECHAR", "rotulo": "r"},
                {"tipo": "ARQ_LISTAR", "caminho": "/p"},
                {"tipo": "ARQ_REMOVER", "caminho": "/p/a"},
                {"tipo": "ARQ_REMOVER", "caminho": "/p"},
            ]}],
        }])
        sistema = Sistema(Configuracao(tempo_disco=2), carga)

        sistema.executar()

        tipos = {
            linha.split()[1]
            for linha in sistema.simulacao.log.linhas()
            if len(linha.split()) > 1 and linha.split()[1].startswith("ARQ_")
        }
        self.assertEqual(tipos, {
            "ARQ_CRIAR", "ARQ_ABRIR", "ARQ_ESCREVER", "ARQ_LER",
            "ARQ_FECHAR", "ARQ_LISTAR", "ARQ_REMOVER",
        })
        self.assertIn("entradas=['a']", "\n".join(sistema.simulacao.log.linhas()))


if __name__ == "__main__":
    unittest.main()
