"""Composição do sistema: liga CPU, memória, dispositivos, arquivos e processos."""
from simulador.arquivos import SistemaArquivos
from simulador.chamadas import ChamadasArquivos, ChamadasES, ChamadasProcessamento
from simulador.cpu import CPU, ResultadoPasso
from simulador.es import DispositivoBloco, DispositivoCaractere
from simulador.escalonamento import Escalonador, criar_politica
from simulador.memoria import GerenciadorMemoria
from simulador.metricas import Metricas
from simulador.nucleo import ErroSimulacao, Simulacao
from simulador.processos import Estado, Processo

__all__ = ["ResultadoPasso", "Sistema", "ThreadNaoFinalizada"]


class ThreadNaoFinalizada(ErroSimulacao, RuntimeError):
    """A simulação acabou com alguma thread não finalizada."""


class Sistema:
    """Cria os componentes, admite os processos da carga e roda a simulação."""

    def __init__(self, configuracao, carga):
        """Inicializa o sistema.

        Args:
            configuracao: instância de Configuracao validada
            carga: instância de Carga
        """
        self.configuracao = configuracao
        self.carga = carga
        self.simulacao = Simulacao()
        self.simulacao.log.registrar_config(configuracao.como_dict())

        self.escalonador = Escalonador(
            criar_politica(configuracao.politica, configuracao.quantum)
        )
        self.cpu = CPU(
            self.simulacao, self.escalonador, configuracao.troca_contexto,
            self._liberar_recursos
        )
        self.memoria = GerenciadorMemoria(
            self, configuracao.tamanho_pagina, configuracao.molduras,
            configuracao.tempo_falta_pagina
        )
        self.dispositivos = {
            "disco": DispositivoBloco(configuracao.tempo_disco),
            "terminal": DispositivoCaractere(configuracao.tempo_terminal),
        }
        self.arquivos = SistemaArquivos()

        self._chamadas_arquivos = ChamadasArquivos(self)
        for grupo in (ChamadasProcessamento(self), ChamadasES(self),
                      self._chamadas_arquivos):
            for tipo, tratador in grupo.tratadores().items():
                self.registrar_tratador(tipo, tratador)

        self.processos = {}  # pid -> Processo
        for config in carga.processos:
            self._criar_processo(config)

    def registrar_tratador(self, tipo, funcao):
        """Registra um tratador para um tipo de passo (ver CPU)."""
        self.cpu.registrar_tratador(tipo, funcao)

    def bloquear(self, tcb, causa):
        """Bloqueia a thread em execução."""
        self.cpu.bloquear(tcb, causa)

    def desbloquear(self, tcb, causa):
        """Devolve uma thread bloqueada à fila de prontos."""
        self.cpu.desbloquear(tcb, causa)

    def executar(self):
        """Executa a simulação.

        Returns:
            Metricas calculadas ao final

        Levanta:
            ThreadNaoFinalizada se houver thread travada no final
        """
        self.simulacao.executar()

        for pid, processo in self.processos.items():
            for tcb in processo.pcb.threads:
                if tcb.estado != Estado.FINALIZADO:
                    raise ThreadNaoFinalizada(
                        f"{tcb.nome} do processo {pid} nao finalizou "
                        f"(estado: {tcb.estado.value})"
                    )

        return Metricas(self)

    def _criar_processo(self, config):
        """Cria um processo da carga e agenda sua chegada."""
        pid = config["id"]
        processo = Processo(
            pid, config["chegada"], config["prioridade"], config["threads"],
            self.simulacao.relogio.agora, self.simulacao.log
        )
        self.processos[pid] = processo
        self.memoria.registrar_pcb(processo.pcb)
        self.simulacao.agendar_em_instante(
            config["chegada"], "CHEGADA",
            lambda: self._evento_chegada(processo),
            f"chegada do processo {pid}"
        )

    def _evento_chegada(self, processo):
        """Handler do evento CHEGADA: admite o processo e suas threads."""
        clock = self.simulacao.relogio.agora
        log = self.simulacao.log
        pid = processo.pcb.pid

        log.registrar(clock, "CHEGADA", f"processo={pid}", f"processo {pid} chegou")
        processo.admitir(clock, log)
        log.registrar(clock, "ADMISSAO", f"processo={pid}", f"processo {pid} admitido")

        for tcb in processo.pcb.threads:
            self.escalonador.tornar_pronto(
                tcb, clock, log, "chegada do processo", ja_pronto=True
            )
        processo.sincronizar_estado_pcb(clock, log)
        self.cpu.reavaliar()

    def _liberar_recursos(self, processo):
        """Fecha arquivos e libera quadros de um processo que terminou."""
        self._chamadas_arquivos.fechar_abertos(processo)
        self.memoria.liberar_processo(processo.pcb.pid)
