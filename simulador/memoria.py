"""Gerenciamento de memoria paginada com politica de substituicao plugavel."""
from abc import ABC, abstractmethod
from collections import deque


class TabelaPaginas:
    """Tabela de paginas de um processo (pagina logica para quadro)."""

    def __init__(self):
        self._paginas = {}

    def quadro(self, pagina):
        return self._paginas.get(pagina, -1)

    def definir(self, pagina, quadro):
        self._paginas[pagina] = quadro


class PoliticaSubstituicao(ABC):
    """Decide qual quadro ocupado sera substituido."""

    nome = "base"

    @abstractmethod
    def registrar_carga(self, quadro):
        """Informa que uma pagina foi carregada no quadro."""

    @abstractmethod
    def remover(self, quadro):
        """Informa que o quadro deixou de conter uma pagina."""

    @abstractmethod
    def escolher_vitima(self, fixados):
        """Devolve o quadro a substituir, fora de `fixados`, ou None."""


class PoliticaFIFO(PoliticaSubstituicao):
    """Escolhe o quadro carregado ha mais tempo."""

    nome = "FIFO"

    def __init__(self):
        self._fila = deque()

    def registrar_carga(self, quadro):
        self._fila.append(quadro)

    def remover(self, quadro):
        self._fila.remove(quadro)

    def escolher_vitima(self, fixados):
        for quadro in self._fila:
            if quadro not in fixados:
                return quadro
        return None


class GerenciadorMemoria:
    """Coordena referencias, faltas, cargas e enderecos fisicos.

    Uma pagina recem-carregada fica fixada ate que as threads que esperavam por
    ela refacam a referencia. Sem isso, a pagina poderia ser substituida antes
    do primeiro uso e as threads trocariam faltas indefinidamente.
    """

    def __init__(self, sistema, tamanho_pagina, molduras, tempo_falta,
                 politica=None):
        if not isinstance(molduras, int) or molduras < 1:
            raise ValueError("molduras deve ser inteiro >= 1")
        self.sistema = sistema
        self.tamanho_pagina = tamanho_pagina
        self.molduras = molduras
        self.tempo_falta = tempo_falta
        self.politica = politica if politica is not None else PoliticaFIFO()
        self.quadros = {}  # quadro -> (pid, pagina)
        self.pendentes = {}  # (pid, pagina) -> threads aguardando a carga
        self.fixadas = {}  # (pid, pagina) -> threads que ainda nao a usaram
        self._cargas_adiadas = deque()
        self.referencias_totais = 0
        self.faltas_pagina = 0

    def registrar_pcb(self, pcb):
        pcb.espaco_enderecamento = TabelaPaginas()

    def referenciar(self, tcb, endereco):
        """Traduz o endereco. Devolve o endereco fisico ou None se houve falta."""
        pagina, deslocamento = divmod(endereco, self.tamanho_pagina)
        identidade = (tcb.pcb.pid, pagina)

        # A referencia refeita apos uma falta ja foi contabilizada.
        refeita = tcb in self.fixadas.get(identidade, ())
        if not refeita:
            self.referencias_totais += 1

        quadro = tcb.pcb.espaco_enderecamento.quadro(pagina)
        if quadro != -1:
            fisico = quadro * self.tamanho_pagina + deslocamento
            self._registrar(
                "ACERTO_PAGINA",
                f"thread={tcb.nome} pagina={pagina} endereco={endereco} quadro={quadro}",
                f"referencia atendida (endereco_fisico={fisico})"
            )
            if refeita:
                self._desafixar(identidade, tcb)
            return fisico

        self.faltas_pagina += 1
        espera = self.pendentes.setdefault(identidade, [])
        primeira_pendente = not espera
        espera.append(tcb)
        if primeira_pendente:
            self.sistema.simulacao.agendar_em(
                self.tempo_falta, "FIM_FALTA_PAGINA",
                lambda: self._concluir_falta(identidade),
                f"conclusao da carga da pagina {pagina} do processo {tcb.pcb.pid}"
            )
        self._registrar(
            "FALTA_PAGINA",
            f"thread={tcb.nome} pagina={pagina} endereco={endereco}",
            "pagina ausente; thread bloqueada"
        )
        self.sistema.bloquear(tcb, f"falta de pagina {pagina}")
        return None

    def liberar_processo(self, pid):
        """Devolve os quadros de um processo finalizado."""
        for quadro, (dono, pagina) in sorted(self.quadros.items()):
            if dono != pid:
                continue
            self._esvaziar(quadro)
            self._registrar(
                "QUADRO_LIBERADO",
                f"processo={pid} pagina={pagina} quadro={quadro}",
                "quadro devolvido na finalizacao do processo"
            )
            self._retomar_carga_adiada()

    def _concluir_falta(self, identidade):
        pid, pagina = identidade
        quadro = self._obter_quadro(identidade)
        if quadro is None:
            self._cargas_adiadas.append(identidade)
            self._registrar(
                "CARGA_ADIADA", f"processo={pid} pagina={pagina}",
                "todos os quadros aguardam o primeiro uso"
            )
            return

        self.quadros[quadro] = identidade
        self.politica.registrar_carga(quadro)
        self._tabela(pid).definir(pagina, quadro)
        self._registrar(
            "PAGINA_CARREGADA",
            f"processo={pid} pagina={pagina} quadro={quadro}",
            "pagina instalada"
        )
        self._registrar(
            "INTERRUPCAO",
            f"processo={pid} pagina={pagina}",
            "fim do tratamento de falta de pagina"
        )
        esperando = self.pendentes.pop(identidade)
        self.fixadas[identidade] = set(esperando)
        for tcb in esperando:
            self.sistema.desbloquear(tcb, f"pagina {pagina} carregada")

    def _obter_quadro(self, identidade):
        """Devolve um quadro vazio, substituindo uma pagina se preciso."""
        for quadro in range(self.molduras):
            if quadro not in self.quadros:
                return quadro
        fixados = {q for q, i in self.quadros.items() if i in self.fixadas}
        vitima = self.politica.escolher_vitima(fixados)
        if vitima is None:
            return None
        antigo_pid, antiga_pagina = self.quadros[vitima]
        self._esvaziar(vitima)
        self._registrar(
            "PAGINA_SUBSTITUIDA",
            f"quadro={vitima} antiga=P{antigo_pid}:{antiga_pagina} "
            f"nova=P{identidade[0]}:{identidade[1]}",
            f"substituicao {self.politica.nome} global"
        )
        return vitima

    def _esvaziar(self, quadro):
        pid, pagina = self.quadros.pop(quadro)
        self.politica.remover(quadro)
        self._tabela(pid).definir(pagina, -1)

    def _desafixar(self, identidade, tcb):
        self.fixadas[identidade].discard(tcb)
        if not self.fixadas[identidade]:
            del self.fixadas[identidade]
            self._retomar_carga_adiada()

    def _retomar_carga_adiada(self):
        if self._cargas_adiadas:
            identidade = self._cargas_adiadas.popleft()
            self.sistema.simulacao.agendar_em(
                0, "FIM_FALTA_PAGINA",
                lambda: self._concluir_falta(identidade),
                f"retomada da carga da pagina {identidade[1]} "
                f"do processo {identidade[0]}"
            )

    def _tabela(self, pid):
        return self.sistema.processos[pid].pcb.espaco_enderecamento

    def _registrar(self, tipo, objetos, descricao):
        self.sistema.simulacao.log.registrar(
            self.sistema.simulacao.relogio.agora, tipo, objetos, descricao
        )
