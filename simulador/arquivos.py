"""Sistema de arquivos didatico, com metadados e alocacao encadeada."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil
from posixpath import normpath


class ErroSistemaArquivos(Exception):
    """Erro especifico de uma operacao invalida no sistema de arquivos."""


class CaminhoInvalido(ErroSistemaArquivos):
    """Caminho nao absoluto ou inexistente."""


class OperacaoInvalida(ErroSistemaArquivos):
    """Operacao incompatível com o tipo ou estado do objeto."""


class PermissaoNegada(ErroSistemaArquivos):
    """Permissao necessaria ausente."""


@dataclass
class NoArquivo:
    nome: str
    tipo: str
    pai: NoArquivo | None = None
    permissoes: str = "rw"
    tamanho: int = 0
    criacao: int = 0
    modificacao: int = 0
    primeiro_bloco: int | None = None
    ultimo_bloco: int | None = None
    quantidade_blocos: int = 0
    filhos: dict[str, NoArquivo] = field(default_factory=dict)


@dataclass
class Bloco:
    numero: int
    proximo: int | None = None


@dataclass
class DescritorArquivo:
    no: NoArquivo
    modo: str
    cursor: int = 0
    aberto: bool = True


class SistemaArquivos:
    """Arvore de nos e tabela global simplificada de arquivos abertos."""

    TAMANHO_BLOCO = 4

    def __init__(self):
        self.raiz = NoArquivo("/", "diretorio")
        self.tabela_global_abertos = {}
        self.tabela_blocos = {}
        self._blocos_livres = []
        self._proximo_bloco = 0

    def _caminho(self, caminho):
        if not isinstance(caminho, str) or not caminho.startswith("/"):
            raise CaminhoInvalido("caminho deve ser absoluto")
        normalizado = normpath(caminho)
        return "/" + normalizado.lstrip("/")

    def localizar(self, caminho):
        caminho = self._caminho(caminho)
        if caminho == "/":
            return self.raiz
        atual = self.raiz
        for parte in caminho.strip("/").split("/"):
            if atual.tipo != "diretorio" or parte not in atual.filhos:
                raise CaminhoInvalido(f"caminho inexistente: {caminho}")
            atual = atual.filhos[parte]
        return atual

    def caminho_de(self, no):
        partes = []
        atual = no
        while atual is not self.raiz:
            partes.append(atual.nome)
            atual = atual.pai
        return "/" + "/".join(reversed(partes))

    def _pai_e_nome(self, caminho):
        caminho = self._caminho(caminho)
        if caminho == "/":
            raise OperacaoInvalida("a raiz nao pode ser criada ou removida")
        partes = caminho.strip("/").split("/")
        pai = self.localizar("/" + "/".join(partes[:-1])) if len(partes) > 1 else self.raiz
        return pai, partes[-1]

    def criar(self, caminho, tipo, permissoes="rw", instante=0):
        if not isinstance(tipo, str) or tipo not in {"arquivo", "diretorio"}:
            raise OperacaoInvalida("tipo deve ser arquivo ou diretorio")
        if not isinstance(permissoes, str) or permissoes not in {"r", "w", "rw"}:
            raise PermissaoNegada("permissoes devem ser r, w ou rw")
        pai, nome = self._pai_e_nome(caminho)
        if pai.tipo != "diretorio":
            raise OperacaoInvalida("diretorio pai invalido")
        if nome in pai.filhos:
            raise OperacaoInvalida(f"objeto ja existe: {caminho}")
        no = NoArquivo(nome, tipo, pai, permissoes, criacao=instante, modificacao=instante)
        pai.filhos[nome] = no
        return no

    def abrir(self, caminho, modo, instante=0):
        if not isinstance(modo, str) or modo not in {"r", "w"}:
            raise OperacaoInvalida("modo deve ser r ou w")
        no = self.localizar(caminho)
        if no.tipo != "arquivo":
            raise OperacaoInvalida("somente arquivos podem ser abertos")
        permissao = "r" if modo == "r" else "w"
        if permissao not in no.permissoes:
            raise PermissaoNegada(f"arquivo sem permissao de {permissao}")
        if modo == "w":
            self._liberar_blocos(no)
            no.tamanho = 0
            no.modificacao = instante
        descritor = DescritorArquivo(no, modo)
        self.tabela_global_abertos.setdefault(id(no), []).append(descritor)
        return descritor

    def fechar(self, descritor):
        self._validar_descritor(descritor)
        descritor.aberto = False
        abertos = self.tabela_global_abertos.get(id(descritor.no), [])
        if descritor in abertos:
            abertos.remove(descritor)
        if not abertos:
            self.tabela_global_abertos.pop(id(descritor.no), None)

    def ler(self, descritor, quantidade, instante=0):
        self._validar_descritor(descritor)
        if descritor.modo != "r" or "r" not in descritor.no.permissoes:
            raise PermissaoNegada("descritor nao permite leitura")
        efetivo = min(quantidade, max(0, descritor.no.tamanho - descritor.cursor))
        descritor.cursor += efetivo
        return efetivo

    def escrever(self, descritor, quantidade, instante=0):
        self._validar_descritor(descritor)
        if descritor.modo != "w" or "w" not in descritor.no.permissoes:
            raise PermissaoNegada("descritor nao permite escrita")
        descritor.cursor += quantidade
        if descritor.cursor > descritor.no.tamanho:
            descritor.no.tamanho = descritor.cursor
        self._alocar_blocos(descritor.no)
        descritor.no.modificacao = instante
        return quantidade

    def remover(self, caminho):
        no = self.localizar(caminho)
        if no is self.raiz:
            raise OperacaoInvalida("a raiz nao pode ser removida")
        if no.tipo == "diretorio" and no.filhos:
            raise OperacaoInvalida("diretorio nao esta vazio")
        if id(no) in self.tabela_global_abertos:
            raise OperacaoInvalida("arquivo esta em uso")
        no.pai.filhos.pop(no.nome)
        self._liberar_blocos(no)

    def listar(self, caminho):
        no = self.localizar(caminho)
        if no.tipo != "diretorio":
            raise OperacaoInvalida("LIST exige diretorio")
        return sorted(no.filhos)

    def _validar_descritor(self, descritor):
        if not isinstance(descritor, DescritorArquivo) or not descritor.aberto:
            raise OperacaoInvalida("descritor fechado ou invalido")

    def _alocar_blocos(self, no):
        necessario = ceil(no.tamanho / self.TAMANHO_BLOCO) if no.tamanho else 0
        while no.quantidade_blocos < necessario:
            numero = self._blocos_livres.pop() if self._blocos_livres else self._novo_bloco()
            self.tabela_blocos[numero] = Bloco(numero)
            if no.ultimo_bloco is None:
                no.primeiro_bloco = numero
            else:
                self.tabela_blocos[no.ultimo_bloco].proximo = numero
            no.ultimo_bloco = numero
            no.quantidade_blocos += 1

    def _liberar_blocos(self, no):
        numero = no.primeiro_bloco
        while numero is not None:
            bloco = self.tabela_blocos.pop(numero)
            self._blocos_livres.append(numero)
            numero = bloco.proximo
        no.primeiro_bloco = None
        no.ultimo_bloco = None
        no.quantidade_blocos = 0

    def blocos_do(self, no):
        """Retorna os numeros dos blocos seguindo os ponteiros da cadeia."""
        numeros = []
        numero = no.primeiro_bloco
        while numero is not None:
            numeros.append(numero)
            numero = self.tabela_blocos[numero].proximo
        return numeros

    def _novo_bloco(self):
        bloco = self._proximo_bloco
        self._proximo_bloco += 1
        return bloco
