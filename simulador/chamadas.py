"""Tratadores dos passos da carga, agrupados por subsistema."""
from abc import ABC, abstractmethod

from simulador.arquivos import ErroSistemaArquivos, OperacaoInvalida
from simulador.cpu import ResultadoPasso


class GrupoChamadas(ABC):
    """Conjunto de tratadores de passos de um subsistema."""

    def __init__(self, sistema):
        self.sistema = sistema

    @abstractmethod
    def tratadores(self):
        """Devolve um dicionário tipo de passo -> callable(tcb, passo)."""

    def _es_bloqueante(self, tcb, dispositivo, tamanho, causa, rotulo=None):
        """Submete ao dispositivo e bloqueia a thread até a conclusão."""
        self.sistema.dispositivos[dispositivo].submeter({
            "thread": tcb, "rotulo": rotulo, "tamanho": tamanho,
            "sistema": self.sistema,
            "ao_concluir": lambda: self.sistema.desbloquear(
                tcb, f"E/S em {dispositivo} concluida"
            ),
        })
        self.sistema.bloquear(tcb, causa)
        return ResultadoPasso(ResultadoPasso.BLOQUEOU)


class ChamadasProcessamento(GrupoChamadas):
    """Passos CPU e MEM."""

    def tratadores(self):
        return {"CPU": self._cpu, "MEM": self._mem}

    def _cpu(self, tcb, passo):
        return ResultadoPasso(ResultadoPasso.CONSUMIR_CPU, unidades=passo["duracao"])

    def _mem(self, tcb, passo):
        """Referência à memória: acerto consome 1 u.t.; falta bloqueia."""
        fisico = self.sistema.memoria.referenciar(tcb, passo["endereco"])
        if fisico is None:
            # A referência é refeita após a carga da página
            return ResultadoPasso(ResultadoPasso.BLOQUEOU, avancar_pc=False)
        self.sistema.cpu.registradores["R1"] = fisico
        return ResultadoPasso(ResultadoPasso.CONSUMIR_CPU, unidades=1)


class ChamadasES(GrupoChamadas):
    """Passos IO, IO_ASYNC e AWAIT."""

    def __init__(self, sistema):
        super().__init__(sistema)
        # (tcb, rotulo) -> operações IO_ASYNC ainda não concluídas
        self._pendentes = {}
        self._aguardando = set()

    def tratadores(self):
        return {"IO": self._io, "IO_ASYNC": self._io_async, "AWAIT": self._await}

    def _io(self, tcb, passo):
        """E/S bloqueante."""
        nome = passo["dispositivo"]
        return self._es_bloqueante(
            tcb, nome, passo.get("tamanho", 1), f"E/S bloqueante em {nome}"
        )

    def _io_async(self, tcb, passo):
        """E/S não bloqueante: submete e prossegue."""
        chave = (tcb, passo["rotulo"])
        self._pendentes[chave] = self._pendentes.get(chave, 0) + 1
        self.sistema.dispositivos[passo["dispositivo"]].submeter({
            "thread": tcb, "rotulo": passo["rotulo"], "tamanho": 1,
            "sistema": self.sistema,
            "ao_concluir": lambda: self._concluir_async(chave),
        })
        return ResultadoPasso(ResultadoPasso.CONCLUIDO)

    def _await(self, tcb, passo):
        """Espera, sem polling, todas as operações pendentes do rótulo."""
        chave = (tcb, passo["rotulo"])
        if chave not in self._pendentes:
            raise ValueError(f"rotulo nao declarado em IO_ASYNC: {passo['rotulo']}")
        if self._pendentes[chave] == 0:
            return ResultadoPasso(ResultadoPasso.CONCLUIDO)
        self._aguardando.add(chave)
        self.sistema.bloquear(tcb, f"AWAIT em {passo['rotulo']}")
        return ResultadoPasso(ResultadoPasso.BLOQUEOU, avancar_pc=False)

    def _concluir_async(self, chave):
        self._pendentes[chave] -= 1
        if self._pendentes[chave] == 0 and chave in self._aguardando:
            self._aguardando.remove(chave)
            tcb, rotulo = chave
            self.sistema.desbloquear(tcb, f"AWAIT em {rotulo} concluido")


class ChamadasArquivos(GrupoChamadas):
    """Passos ARQ_*."""

    def tratadores(self):
        operacoes = {
            "ARQ_CRIAR": self._criar,
            "ARQ_ABRIR": self._abrir,
            "ARQ_ESCREVER": self._escrever,
            "ARQ_LER": self._ler,
            "ARQ_FECHAR": self._fechar,
            "ARQ_REMOVER": self._remover,
            "ARQ_LISTAR": self._listar,
        }
        return {
            tipo: lambda tcb, passo, operacao=operacao:
                self._executar(operacao, tcb, passo)
            for tipo, operacao in operacoes.items()
        }

    def fechar_abertos(self, processo):
        """Fecha os descritores que o processo deixou abertos."""
        tabela = processo.pcb.tabela_arquivos_abertos
        for rotulo, descritor in tabela.items():
            self._arquivos.fechar(descritor)
            self._registrar(
                "ARQ_FECHAR",
                f"arquivo={self._caminho(descritor)}, rotulo={rotulo}, automatico=sim",
                "descritor fechado na finalizacao do processo"
            )
        tabela.clear()

    def _executar(self, operacao, tcb, passo):
        """Executa a operação; se inválida, devolve o erro à thread em R0."""
        registradores = self.sistema.cpu.registradores
        registradores["R0"] = 0
        try:
            resultado = operacao(tcb, passo)
        except ErroSistemaArquivos as erro:
            alvo = passo.get("caminho", passo.get("rotulo"))
            registradores["R0"] = -1
            self._registrar(
                "ARQ_ERRO",
                f"thread={tcb.nome}, operacao={passo['tipo']}, alvo={alvo}",
                f"{type(erro).__name__}: {erro}"
            )
            resultado = None
        return resultado or ResultadoPasso(ResultadoPasso.CONCLUIDO)

    def _criar(self, tcb, passo):
        no = self._arquivos.criar(
            passo["caminho"], passo["arquivo_tipo"],
            passo.get("permissoes", "rw"), self._agora
        )
        self._registrar(
            "ARQ_CRIAR",
            f"arquivo={self._arquivos.caminho_de(no)}, tipo={no.tipo}, "
            f"permissoes={no.permissoes}",
            "objeto criado"
        )

    def _abrir(self, tcb, passo):
        rotulo = passo["rotulo"]
        tabela = tcb.pcb.tabela_arquivos_abertos
        if rotulo in tabela:
            raise OperacaoInvalida(f"rotulo de arquivo ja aberto: {rotulo}")
        descritor = self._arquivos.abrir(passo["caminho"], passo["modo"], self._agora)
        tabela[rotulo] = descritor
        self._registrar(
            "ARQ_ABRIR",
            f"arquivo={self._caminho(descritor)}, rotulo={rotulo}, modo={descritor.modo}",
            "descritor aberto"
        )

    def _escrever(self, tcb, passo):
        return self._transferir(tcb, passo, self._arquivos.escrever)

    def _ler(self, tcb, passo):
        return self._transferir(tcb, passo, self._arquivos.ler)

    def _transferir(self, tcb, passo, operacao):
        """Lê ou escreve e, se houver bytes, bloqueia a thread no disco."""
        tipo, rotulo = passo["tipo"], passo["rotulo"]
        descritor = self._descritor(tcb, rotulo)
        efetivo = operacao(descritor, passo["bytes"], self._agora)
        self._registrar(
            tipo,
            f"arquivo={self._caminho(descritor)}, rotulo={rotulo}, bytes={efetivo}",
            f"operacao solicitada ({efetivo} bytes)"
        )
        self.sistema.cpu.registradores["R0"] = efetivo
        if efetivo == 0:
            return None
        return self._es_bloqueante(
            tcb, "disco", efetivo, f"E/S de {tipo} em disco", rotulo
        )

    def _fechar(self, tcb, passo):
        descritor = self._descritor(tcb, passo["rotulo"])
        del tcb.pcb.tabela_arquivos_abertos[passo["rotulo"]]
        self._arquivos.fechar(descritor)
        self._registrar(
            "ARQ_FECHAR",
            f"arquivo={self._caminho(descritor)}, rotulo={passo['rotulo']}",
            "descritor fechado"
        )

    def _remover(self, tcb, passo):
        self._arquivos.remover(passo["caminho"])
        self._registrar("ARQ_REMOVER", f"caminho={passo['caminho']}", "objeto removido")

    def _listar(self, tcb, passo):
        nomes = self._arquivos.listar(passo["caminho"])
        self.sistema.cpu.registradores["R0"] = len(nomes)
        self._registrar(
            "ARQ_LISTAR", f"caminho={passo['caminho']}, entradas={nomes}",
            f"{len(nomes)} entrada(s)"
        )

    def _descritor(self, tcb, rotulo):
        """Descritor local ao processo associado ao rótulo."""
        if rotulo not in tcb.pcb.tabela_arquivos_abertos:
            raise OperacaoInvalida(f"rotulo de arquivo nao aberto: {rotulo}")
        return tcb.pcb.tabela_arquivos_abertos[rotulo]

    def _caminho(self, descritor):
        return self._arquivos.caminho_de(descritor.no)

    @property
    def _arquivos(self):
        return self.sistema.arquivos

    @property
    def _agora(self):
        return self.sistema.simulacao.relogio.agora

    def _registrar(self, tipo, objetos, descricao):
        self.sistema.simulacao.log.registrar(self._agora, tipo, objetos, descricao)
