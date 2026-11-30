"""CPU simulada: despacho, troca de contexto, preempção e execução de passos."""
from simulador.processos import Estado


class ResultadoPasso:
    """Resultado da execução de um passo."""
    CONCLUIDO = "CONCLUIDO"
    CONSUMIR_CPU = "CONSUMIR_CPU"
    BLOQUEOU = "BLOQUEOU"

    def __init__(self, tipo, unidades=0, avancar_pc=True):
        """
        Args:
            tipo: CONCLUIDO, CONSUMIR_CPU ou BLOQUEOU
            unidades: número de unidades de CPU (para CONSUMIR_CPU)
            avancar_pc: se True, avança o contador de programa após o passo
        """
        self.tipo = tipo
        self.unidades = unidades
        self.avancar_pc = avancar_pc


class CPU:
    """Executa uma thread por vez, escolhida pelo escalonador.

    Os passos são delegados a tratadores registrados por tipo. Os registradores
    são: R0 = resultado da última operação de arquivo (-1 em erro), R1 = último
    endereço físico, R2 = unidades de CPU usadas, R3 = quantidade de bloqueios.
    """

    def __init__(self, simulacao, escalonador, custo_troca, ao_finalizar_processo):
        """
        Args:
            simulacao: instância de Simulacao
            escalonador: instância de Escalonador
            custo_troca: duração da troca de contexto, em u.t.
            ao_finalizar_processo: callable(processo), chamado quando a última
                thread do processo termina, antes de encerrá-lo
        """
        self.simulacao = simulacao
        self.escalonador = escalonador
        self.custo_troca = custo_troca
        self._ao_finalizar_processo = ao_finalizar_processo
        self._tratadores = {}

        self.em_execucao = None
        self.trocando = False
        self.ultima_thread = None
        self.registradores = {}

        self._inicio_fatia = 0
        self._quantum_restante = None
        self._evento_fim_fatia = None

        # Despachos pedidos enquanto passos são executados ficam pendentes,
        # para que bloqueios em cadeia não virem recursão.
        self._despacho_pendente = False
        self._adiar_despacho = False

        self.trocas_contexto = 0
        self.tempo_troca_total = 0

    def registrar_tratador(self, tipo, funcao):
        """Registra o tratador de um tipo de passo.

        Args:
            tipo: string (ex: "CPU", "IO")
            funcao: callable(tcb, passo) -> ResultadoPasso
        """
        self._tratadores[tipo] = funcao

    # --- Interface usada pelos demais módulos ---

    def reavaliar(self):
        """Despacha ou preempta depois que uma thread ficou pronta."""
        if self.em_execucao is None:
            if not self.trocando:
                self._despachar()
            return
        proxima = self.escalonador.espiar_proximo()
        if proxima and self.escalonador.deve_preemptar(self.em_execucao, proxima):
            self._preemptar_por_prioridade()

    def bloquear(self, tcb, causa):
        """Bloqueia a thread em execução e libera a CPU."""
        tcb.mudar_estado(Estado.BLOQUEADO, causa, self._agora, self.simulacao.log)

        # A chamada em andamento fica na pilha até o desbloqueio
        tcb.pilha.append({"causa": causa, "contador_programa": tcb.contador_programa})
        self.registradores["R3"] += 1
        self._salvar_contexto(tcb)

        self._registrar("BLOQUEIO", f"thread={tcb.nome}", causa)
        self._liberar()
        tcb.processo.sincronizar_estado_pcb(self._agora, self.simulacao.log)
        self._despachar()

    def desbloquear(self, tcb, causa):
        """Devolve uma thread bloqueada à fila de prontos."""
        self.escalonador.tornar_pronto(tcb, self._agora, self.simulacao.log, causa)
        tcb.pilha.pop()
        self._registrar("DESBLOQUEIO", f"thread={tcb.nome}", causa)
        tcb.processo.sincronizar_estado_pcb(self._agora, self.simulacao.log)
        self.reavaliar()

    # --- Despacho e troca de contexto ---

    def _despachar(self):
        """Pede um despacho, feito agora ou ao fim dos passos em andamento."""
        self._despacho_pendente = True
        self._atender_despachos()

    def _atender_despachos(self):
        """Atende os despachos pendentes, se não houver passos em andamento."""
        if self._adiar_despacho:
            return
        self._adiar_despacho = True
        try:
            while self._despacho_pendente:
                self._despacho_pendente = False
                self._despachar_proxima()
        finally:
            self._adiar_despacho = False

    def _despachar_proxima(self):
        """Escolhe a próxima thread e inicia a troca ou a execução."""
        if not self.escalonador.ha_prontos():
            return  # CPU ociosa

        tcb = self.escalonador.escolher_proximo()
        mudou_thread = self.ultima_thread is not None and self.ultima_thread != tcb
        if mudou_thread:
            self.trocas_contexto += 1

        if mudou_thread and self.custo_troca > 0:
            self._iniciar_troca(tcb)
        else:
            # Mesma thread, primeira execução ou troca sem custo
            self._iniciar_execucao(tcb)

    def _iniciar_troca(self, tcb):
        """Ocupa a CPU com a troca de contexto para a thread."""
        self._registrar(
            "TROCA_INICIO", f"de={self.ultima_thread.nome} para={tcb.nome}",
            "troca de contexto comecando"
        )
        self.trocando = True
        self.tempo_troca_total += self.custo_troca
        self.simulacao.agendar_em(
            self.custo_troca, "TROCA_FIM",
            lambda: self._evento_troca_fim(tcb),
            f"troca para {tcb.nome} termina"
        )

    def _evento_troca_fim(self, tcb):
        """Handler do evento TROCA_FIM."""
        self._registrar(
            "TROCA_FIM", f"thread={tcb.nome}", f"troca para {tcb.nome} concluida"
        )
        self.trocando = False

        # Alguém mais prioritário pode ter ficado pronto durante a troca
        proxima = self.escalonador.espiar_proximo()
        if proxima and self.escalonador.deve_preemptar(tcb, proxima):
            self.escalonador.tornar_pronto(
                tcb, self._agora, self.simulacao.log, "preempcao apos troca",
                ja_pronto=True
            )
            self._despachar()
        else:
            self._iniciar_execucao(tcb)

    def _iniciar_execucao(self, tcb):
        """Inicia a execução de uma thread."""
        tcb.mudar_estado(
            Estado.EXECUTANDO, "despacho", self._agora, self.simulacao.log
        )
        self._registrar("DESPACHO", f"thread={tcb.nome}", f"{tcb.nome} despachada")

        if tcb.instante_primeira_cpu is None:
            tcb.instante_primeira_cpu = self._agora

        self._quantum_restante = self.escalonador.quantum()
        self.ultima_thread = tcb
        self.em_execucao = tcb
        self.registradores = dict(tcb.registradores)

        tcb.processo.sincronizar_estado_pcb(self._agora, self.simulacao.log)
        self._executar_passos(tcb)

    def _salvar_contexto(self, tcb):
        """Guarda o contexto da CPU no TCB e o último contexto no PCB."""
        tcb.registradores = dict(self.registradores)
        tcb.pcb.registradores = dict(self.registradores)
        tcb.pcb.contador_programa = tcb.contador_programa

    def _liberar(self):
        """Deixa a CPU sem thread e cancela o fim de fatia agendado."""
        self.em_execucao = None
        if self._evento_fim_fatia is not None:
            self.simulacao.fila_eventos.cancelar(self._evento_fim_fatia)
            self._evento_fim_fatia = None

    # --- Execução de passos ---

    def _executar_passos(self, tcb):
        """Executa passos até a thread consumir CPU, bloquear ou finalizar."""
        adiar_anterior = self._adiar_despacho
        self._adiar_despacho = True
        try:
            while self._avancar_passo(tcb):
                pass
        finally:
            self._adiar_despacho = adiar_anterior
        if self._despacho_pendente:
            self._atender_despachos()

    def _avancar_passo(self, tcb):
        """Executa um passo; devolve True se o próximo já pode ser executado."""
        if tcb.contador_programa >= len(tcb.passos):
            self._finalizar(tcb)
            return False

        # Passo de CPU interrompido: continua de onde parou
        if tcb.restante_passo_atual > 0:
            self._consumir(tcb, tcb.restante_passo_atual)
            return False

        passo = tcb.passos[tcb.contador_programa]
        if passo["tipo"] not in self._tratadores:
            raise NotImplementedError(f"passo {passo['tipo']} ainda nao suportado")
        resultado = self._tratadores[passo["tipo"]](tcb, passo)

        if resultado.tipo == ResultadoPasso.CONSUMIR_CPU:
            self._consumir(tcb, resultado.unidades)
            return False

        if resultado.avancar_pc:
            tcb.contador_programa += 1
            tcb.pcb.contador_programa = tcb.contador_programa
        return resultado.tipo == ResultadoPasso.CONCLUIDO

    def _consumir(self, tcb, unidades):
        """Agenda o fim da fatia: o passo inteiro ou o que resta do quantum."""
        fatia = unidades
        if self._quantum_restante is not None:
            fatia = min(unidades, self._quantum_restante)

        tcb.restante_passo_atual = unidades
        self._inicio_fatia = self._agora
        self._evento_fim_fatia = self.simulacao.agendar_em(
            fatia, "FIM_FATIA",
            lambda: self._fim_da_fatia(fatia),
            f"fatia de {fatia} para {tcb.nome}"
        )

    def _contabilizar(self, tcb, unidades):
        """Soma a CPU usada e avança o contador se o passo terminou."""
        tcb.tempo_cpu_util += unidades
        self.registradores["R2"] += unidades
        tcb.restante_passo_atual -= unidades
        if tcb.restante_passo_atual == 0:
            tcb.contador_programa += 1

    def _fim_da_fatia(self, fatia):
        """Handler do evento FIM_FATIA."""
        tcb = self.em_execucao
        self._contabilizar(tcb, fatia)

        if self._quantum_restante is not None:
            self._quantum_restante -= fatia
            if self._quantum_restante == 0 and tcb.contador_programa < len(tcb.passos):
                self._registrar(
                    "QUANTUM_FIM", f"thread={tcb.nome}",
                    f"quantum expirado para {tcb.nome}"
                )
                if self.escalonador.ha_prontos():
                    self._preemptar("fim de quantum")
                    return
                self._quantum_restante = self.escalonador.quantum()

        self._executar_passos(tcb)

    def _preemptar_por_prioridade(self):
        """Interrompe a fatia em andamento em favor de outra thread."""
        tcb = self.em_execucao
        self._contabilizar(tcb, self._agora - self._inicio_fatia)
        if tcb.contador_programa >= len(tcb.passos):
            # A fatia acabou neste mesmo instante e nada resta a executar
            self._finalizar(tcb)
        else:
            self._preemptar("preempcao por prioridade")

    def _preemptar(self, causa):
        """Devolve a thread em execução à fila de prontos."""
        tcb = self.em_execucao
        self._liberar()
        self._salvar_contexto(tcb)
        self._registrar("PREEMPCAO", f"thread={tcb.nome}", causa)

        motivo = f"preempcao ({causa})"
        self.escalonador.tornar_pronto(tcb, self._agora, self.simulacao.log, motivo)
        tcb.processo.sincronizar_estado_pcb(self._agora, self.simulacao.log)
        self._despachar()

    def _finalizar(self, tcb):
        """Finaliza uma thread e, se for a última, o processo."""
        tcb.mudar_estado(
            Estado.FINALIZADO, "fim dos passos", self._agora, self.simulacao.log
        )
        tcb.instante_fim = self._agora
        self._salvar_contexto(tcb)
        self._registrar("FINALIZACAO", f"thread={tcb.nome}", f"{tcb.nome} finalizada")

        if tcb.processo.todas_threads_finalizadas():
            self._ao_finalizar_processo(tcb.processo)
            tcb.processo.encerrar(self._agora, self.simulacao.log)
        else:
            tcb.processo.sincronizar_estado_pcb(self._agora, self.simulacao.log)

        self._liberar()
        self._despachar()

    # --- Atalhos ---

    @property
    def _agora(self):
        return self.simulacao.relogio.agora

    def _registrar(self, tipo, objetos, descricao):
        self.simulacao.log.registrar(self._agora, tipo, objetos, descricao)
