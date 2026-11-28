"""Gerenciamento de memoria paginada com substituicao FIFO global."""
from collections import deque


class TabelaPaginas:
    """Tabela de paginas de um processo (pagina logica para quadro)."""

    def __init__(self):
        self._paginas = {}

    def quadro(self, pagina):
        return self._paginas.get(pagina, -1)

    def definir(self, pagina, quadro):
        self._paginas[pagina] = quadro

    def __getitem__(self, pagina):
        return self.quadro(pagina)

    def __contains__(self, pagina):
        return self.quadro(pagina) != -1

    def como_dict(self):
        return dict(self._paginas)


class PoliticaFIFO:
    """Fila FIFO de paginas residentes em molduras compartilhadas."""

    def __init__(self, molduras):
        if not isinstance(molduras, int) or molduras < 1:
            raise ValueError("molduras deve ser inteiro >= 1")
        self.molduras = molduras
        self._fila = deque()
        self._por_quadro = {}

    def quadro_livre(self):
        for quadro in range(self.molduras):
            if quadro not in self._por_quadro:
                return quadro
        return None

    def residente(self, identidade):
        for quadro, atual in self._por_quadro.items():
            if atual == identidade:
                return quadro
        return -1

    def instalar(self, identidade):
        existente = self.residente(identidade)
        if existente != -1:
            return existente, None
        quadro = self.quadro_livre()
        vitima = None
        if quadro is None:
            vitima = self._fila.popleft()
            quadro = vitima[2]
            del self._por_quadro[quadro]
        self._por_quadro[quadro] = identidade
        self._fila.append((identidade[0], identidade[1], quadro))
        return quadro, vitima

    def estado(self):
        return dict(self._por_quadro)


class GerenciadorMemoria:
    """Coordena referencias, faltas, cargas e enderecos fisicos."""

    def __init__(self, sistema, tamanho_pagina, molduras, tempo_falta):
        self.sistema = sistema
        self.tamanho_pagina = tamanho_pagina
        self.tempo_falta = tempo_falta
        self.fifo = PoliticaFIFO(molduras)
        self.pendentes = {}
        self._referencias_contabilizadas = set()
        self._faltas_contabilizadas = set()
        self.referencias_totais = 0
        self.faltas_pagina = 0

    def registrar_pcb(self, pcb):
        pcb.espaco_enderecamento = TabelaPaginas()

    def referenciar(self, tcb, endereco):
        pagina, deslocamento = divmod(endereco, self.tamanho_pagina)
        identidade = (tcb.pcb.pid, pagina)
        chave_referencia = (id(tcb), tcb.contador_programa)
        primeira_referencia = chave_referencia not in self._referencias_contabilizadas
        if primeira_referencia:
            self._referencias_contabilizadas.add(chave_referencia)
            self.referencias_totais += 1

        quadro = tcb.pcb.espaco_enderecamento.quadro(pagina)
        if quadro != -1:
            fisico = quadro * self.tamanho_pagina + deslocamento
            self.sistema.simulacao.log.registrar(
                self.sistema.simulacao.relogio.agora, "ACERTO_PAGINA",
                f"thread={tcb.nome} pagina={pagina} endereco={endereco} quadro={quadro}",
                f"referencia atendida (endereco_fisico={fisico})"
            )
            return True

        if chave_referencia not in self._faltas_contabilizadas:
            self._faltas_contabilizadas.add(chave_referencia)
            self.faltas_pagina += 1

        espera = self.pendentes.setdefault(identidade, [])
        primeira_pendente = not espera
        if tcb not in espera:
            espera.append(tcb)
        if primeira_pendente:
            self.sistema.simulacao.agendar_em(
                self.tempo_falta, "FIM_FALTA_PAGINA",
                lambda i=identidade: self._concluir_falta(i),
                f"conclusao da carga da pagina {pagina} do processo {tcb.pcb.pid}"
            )
        self.sistema.simulacao.log.registrar(
            self.sistema.simulacao.relogio.agora, "FALTA_PAGINA",
            f"thread={tcb.nome} pagina={pagina} endereco={endereco}",
            "pagina ausente; thread bloqueada"
        )
        self.sistema.bloquear(tcb, f"falta de pagina {pagina}")
        return False

    def _concluir_falta(self, identidade):
        pid, pagina = identidade
        processo = self.sistema.processos[pid]
        quadro, vitima = self.fifo.instalar(identidade)
        if vitima is not None:
            antigo_pid, antiga_pagina, antigo_quadro = vitima
            antigo = self.sistema.processos[antigo_pid].pcb.espaco_enderecamento
            antigo.definir(antiga_pagina, -1)
            self.sistema.simulacao.log.registrar(
                self.sistema.simulacao.relogio.agora, "PAGINA_SUBSTITUIDA",
                f"quadro={antigo_quadro} antiga=P{antigo_pid}:{antiga_pagina} nova=P{pid}:{pagina}",
                "substituicao FIFO global"
            )
        processo.pcb.espaco_enderecamento.definir(pagina, quadro)
        self.sistema.simulacao.log.registrar(
            self.sistema.simulacao.relogio.agora, "PAGINA_CARREGADA",
            f"processo={pid} pagina={pagina} quadro={quadro}",
            "pagina instalada"
        )
        self.sistema.simulacao.log.registrar(
            self.sistema.simulacao.relogio.agora, "INTERRUPCAO",
            f"processo={pid} pagina={pagina}",
            "fim do tratamento de falta de pagina"
        )
        esperando = self.pendentes.pop(identidade, [])
        for tcb in esperando:
            self.sistema.desbloquear(tcb, f"pagina {pagina} carregada")