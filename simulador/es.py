"""Modulo de entrada-saida: dispositivos bloco e caractere com filas FCFS."""


class Dispositivo:
    """Classe base para dispositivos de E/S."""

    def __init__(self, nome, tempo_base):
        """Inicializa um dispositivo.

        Args:
            nome: string (ex: 'disco', 'terminal')
            tempo_base: unidade de tempo para servir requisicao de tamanho 1
        """
        self.nome = nome
        self.tempo_base = tempo_base
        self.fila = []
        self.em_servico = None
        self.tempo_ocupado = 0
        self.evento_fim_servico = None

    def submeter(self, requisicao):
        """Submete uma requisicao a este dispositivo.

        Args:
            requisicao: dict com chaves: thread (TCB), rotulo (str ou None),
                       tamanho (int >= 1), sistema (Sistema)
        """
        self.fila.append(requisicao)
        self._processar_fila()

    def _processar_fila(self):
        """Se nao ha servico em andamento e ha fila, comeca servico FCFS."""
        if self.em_servico is not None or not self.fila:
            return

        requisicao = self.fila.pop(0)
        self.em_servico = requisicao

        tamanho = requisicao.get("tamanho", 1)
        duracao = self.tempo_base * tamanho
        sistema = requisicao["sistema"]
        clock = sistema.simulacao.relogio.agora
        tcb = requisicao["thread"]

        # Log IO_INICIO
        rotulo_texto = f", rotulo={requisicao['rotulo']}" if requisicao["rotulo"] else ""
        sistema.simulacao.log.registrar(
            clock,
            "IO_INICIO",
            f"dispositivo={self.nome}, thread={tcb.nome}{rotulo_texto}, duracao={duracao}",
            f"E/S em {self.nome} comecada"
        )

        # Agenda evento de fim de servico
        self.evento_fim_servico = sistema.simulacao.agendar_em(
            duracao,
            "IO_FIM",
            lambda s=sistema, r=requisicao, d=duracao: self._evento_fim_servico(s, r, d),
            f"fim de servico em {self.nome} para {tcb.nome}"
        )

    def _evento_fim_servico(self, sistema, requisicao, duracao):
        """Handler do evento de fim de servico."""
        clock = sistema.simulacao.relogio.agora
        tcb = requisicao["thread"]

        self.tempo_ocupado += duracao
        self.em_servico = None
        self.evento_fim_servico = None

        # Log IO_FIM
        rotulo_texto = f", rotulo={requisicao['rotulo']}" if requisicao["rotulo"] else ""
        sistema.simulacao.log.registrar(
            clock,
            "IO_FIM",
            f"dispositivo={self.nome}, thread={tcb.nome}{rotulo_texto}",
            f"E/S em {self.nome} concluida"
        )

        tcb_aguardando = None
        if requisicao["tipo"] == "IO_ASYNC":
            chave_flag = (tcb, requisicao["rotulo"])
            if chave_flag in sistema.flags_async:
                sistema.flags_async[chave_flag]["completo"] = True
            if chave_flag in sistema.aguardando_async:
                tcb_aguardando = sistema.aguardando_async[chave_flag]
                del sistema.aguardando_async[chave_flag]

        sistema.simulacao.log.registrar(
            clock,
            "INTERRUPCAO",
            f"dispositivo={self.nome}, thread={tcb.nome}",
            f"conclusao de E/S notificada"
        )

        # Preserve a ordem FCFS antes de o desbloqueio executar mais passos.
        self._processar_fila()

        if requisicao["tipo"] == "IO":
            sistema.desbloquear(tcb, f"E/S em {self.nome} concluida")
        elif tcb_aguardando is not None:
            sistema.desbloquear(
                tcb_aguardando,
                f"AWAIT em {requisicao['rotulo']} concluido"
            )


class DispositivoBloco(Dispositivo):
    """Dispositivo de bloco (disco)."""

    def __init__(self, tempo_base):
        super().__init__("disco", tempo_base)


class DispositivoCaractere(Dispositivo):
    """Dispositivo de caractere (terminal)."""

    def __init__(self, tempo_base):
        super().__init__("terminal", tempo_base)
