import json
from pathlib import Path


class ErroCarga(Exception):
    """Exceção levantada quando há erro no carregamento ou validação da carga."""
    pass


class Carga:
    """Contém a lista de processos normalizados da carga."""
    
    def __init__(self, processos):
        """Inicializa com lista de processos já normalizados.
        
        Args:
            processos: lista de dicts com chaves id, chegada, prioridade, threads
        """
        self.processos = processos


def carregar_carga(caminho):
    """Carrega e valida uma carga JSON.
    
    Args:
        caminho: string ou Path para arquivo JSON
    
    Returns:
        Carga com processos normalizados
    
    Levanta:
        ErroCarga se arquivo não existe, JSON inválido ou validação falhar
    """
    caminho = Path(caminho)
    
    try:
        with open(caminho, 'r', encoding='utf-8') as f:
            dados = json.load(f)
    except FileNotFoundError:
        raise ErroCarga(f"arquivo nao existe: {caminho}")
    except json.JSONDecodeError as e:
        raise ErroCarga(f"JSON invalido em {caminho}: {e}")
    
    _validar_carga(dados)
    
    return Carga(dados["processos"])


def _validar_carga(dados):
    """Valida a estrutura e conteúdo da carga.
    
    Levanta ErroCarga com mensagem objetiva para cada erro.
    """
    if not isinstance(dados, dict) or "processos" not in dados:
        raise ErroCarga("chave 'processos' nao encontrada")
    
    processos = dados["processos"]
    
    if not isinstance(processos, list):
        raise ErroCarga("'processos' deve ser uma lista")
    
    if len(processos) == 0:
        raise ErroCarga("'processos' nao pode estar vazio")
    
    pids_vistos = set()
    
    for idx_proc, proc in enumerate(processos):
        if not isinstance(proc, dict):
            raise ErroCarga(f"processo {idx_proc}: nao eh um dicionario")
        
        # Validar id
        if "id" not in proc:
            raise ErroCarga(f"processo {idx_proc}: chave 'id' nao encontrada")
        
        pid = proc.get("id")
        if not isinstance(pid, int) or isinstance(pid, bool):
            raise ErroCarga(f"processo {idx_proc}: id deve ser inteiro")
        
        if pid < 1:
            raise ErroCarga(f"processo {idx_proc}: id deve ser >= 1")
        
        if pid in pids_vistos:
            raise ErroCarga(f"processo {idx_proc}: id duplicado {pid}")
        
        pids_vistos.add(pid)
        
        # Validar chegada
        if "chegada" not in proc:
            raise ErroCarga(f"processo {pid}: chave 'chegada' nao encontrada")
        
        chegada = proc.get("chegada")
        if not isinstance(chegada, int) or isinstance(chegada, bool):
            raise ErroCarga(f"processo {pid}: chegada deve ser inteiro")
        
        if chegada < 0:
            raise ErroCarga(f"processo {pid}: chegada deve ser >= 0")
        
        # Validar prioridade
        if "prioridade" not in proc:
            raise ErroCarga(f"processo {pid}: chave 'prioridade' nao encontrada")
        
        prioridade = proc.get("prioridade")
        if not isinstance(prioridade, int) or isinstance(prioridade, bool):
            raise ErroCarga(f"processo {pid}: prioridade deve ser inteiro")
        
        if prioridade < 0:
            raise ErroCarga(f"processo {pid}: prioridade deve ser >= 0")
        
        # Validar threads
        if "threads" not in proc:
            raise ErroCarga(f"processo {pid}: chave 'threads' nao encontrada")
        
        threads = proc.get("threads")
        if not isinstance(threads, list):
            raise ErroCarga(f"processo {pid}: 'threads' deve ser uma lista")
        
        if len(threads) == 0:
            raise ErroCarga(f"processo {pid}: deve ter >= 1 thread")
        
        tids_vistos = set()
        rotulos_io_async = {}
        rotulos_arquivo_no_processo = set()
        for thread_config in threads:
            if not isinstance(thread_config, dict):
                continue
            passos_config = thread_config.get("passos", [])
            if not isinstance(passos_config, list):
                continue
            rotulos_arquivo_no_processo.update(
                passo.get("rotulo")
                for passo in passos_config
                if isinstance(passo, dict)
                and passo.get("tipo") == "ARQ_ABRIR"
                and isinstance(passo.get("rotulo"), str)
            )
        
        for idx_thread, thread in enumerate(threads):
            if not isinstance(thread, dict):
                raise ErroCarga(f"processo {pid}, thread {idx_thread}: nao eh um dicionario")
            
            # Validar id da thread
            if "id" not in thread:
                raise ErroCarga(f"processo {pid}, thread {idx_thread}: chave 'id' nao encontrada")
            
            tid = thread.get("id")
            if not isinstance(tid, int) or isinstance(tid, bool):
                raise ErroCarga(f"processo {pid}, thread {idx_thread}: id deve ser inteiro")
            
            if tid in tids_vistos:
                raise ErroCarga(f"processo {pid}, thread {tid}: id de thread duplicado")
            
            tids_vistos.add(tid)
            
            # Validar passos
            if "passos" not in thread:
                raise ErroCarga(f"processo {pid}, thread {tid}: chave 'passos' nao encontrada")
            
            passos = thread.get("passos")
            if not isinstance(passos, list):
                raise ErroCarga(f"processo {pid}, thread {tid}: 'passos' deve ser uma lista")
            
            if len(passos) == 0:
                raise ErroCarga(f"processo {pid}, thread {tid}: 'passos' nao pode estar vazio")
            
            for idx_passo, passo in enumerate(passos):
                if not isinstance(passo, dict):
                    raise ErroCarga(
                        f"processo {pid}, thread {tid}, passo {idx_passo}: "
                        "nao eh um dicionario"
                    )
                
                if "tipo" not in passo:
                    raise ErroCarga(
                        f"processo {pid}, thread {tid}, passo {idx_passo}: "
                        "chave 'tipo' nao encontrada"
                    )
                
                tipo = passo.get("tipo")
                tipos_validos = {
                    "CPU", "MEM", "IO", "IO_ASYNC", "AWAIT",
                    "ARQ_CRIAR", "ARQ_ABRIR", "ARQ_ESCREVER", "ARQ_LER",
                    "ARQ_FECHAR", "ARQ_REMOVER", "ARQ_LISTAR"
                }
                
                if tipo not in tipos_validos:
                    raise ErroCarga(
                        f"processo {pid}, thread {tid}, passo {idx_passo}: "
                        f"tipo '{tipo}' desconhecido"
                    )
                
                if tipo == "CPU":
                    _validar_cpu(passo, pid, tid, idx_passo)
                elif tipo == "MEM":
                    _validar_mem(passo, pid, tid, idx_passo)
                elif tipo == "IO":
                    _validar_io(passo, pid, tid, idx_passo)
                elif tipo == "IO_ASYNC":
                    _validar_io_async(passo, pid, tid, idx_passo)
                    rotulos_io_async[passo.get("rotulo")] = True
                elif tipo == "AWAIT":
                    _validar_await(passo, rotulos_io_async, pid, tid, idx_passo)
                elif tipo == "ARQ_CRIAR":
                    _validar_arq_criar(passo, pid, tid, idx_passo)
                elif tipo == "ARQ_ABRIR":
                    _validar_arq_abrir(passo, pid, tid, idx_passo)
                    rotulos_arquivo_no_processo.add(passo.get("rotulo"))
                elif tipo == "ARQ_ESCREVER":
                    _validar_arq_escrever(passo, rotulos_arquivo_no_processo, pid, tid, idx_passo)
                elif tipo == "ARQ_LER":
                    _validar_arq_ler(passo, rotulos_arquivo_no_processo, pid, tid, idx_passo)
                elif tipo == "ARQ_FECHAR":
                    _validar_arq_fechar(passo, rotulos_arquivo_no_processo, pid, tid, idx_passo)
                elif tipo == "ARQ_REMOVER":
                    _validar_arq_remover(passo, pid, tid, idx_passo)
                elif tipo == "ARQ_LISTAR":
                    _validar_arq_listar(passo, pid, tid, idx_passo)


def _validar_cpu(passo, pid, tid, idx_passo):
    """Valida um passo CPU."""
    if "duracao" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "CPU requer 'duracao'"
        )
    
    duracao = passo.get("duracao")
    if not isinstance(duracao, int) or isinstance(duracao, bool):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "duracao deve ser inteiro"
        )
    
    if duracao < 1:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "duracao deve ser >= 1"
        )


def _validar_mem(passo, pid, tid, idx_passo):
    """Valida um passo MEM."""
    if "endereco" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "MEM requer 'endereco'"
        )
    
    endereco = passo.get("endereco")
    if not isinstance(endereco, int) or isinstance(endereco, bool):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "endereco deve ser inteiro"
        )
    
    if endereco < 0:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "endereco deve ser >= 0"
        )


def _validar_io(passo, pid, tid, idx_passo):
    """Valida um passo IO."""
    if "dispositivo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "IO requer 'dispositivo'"
        )
    
    dispositivo = passo.get("dispositivo")
    if dispositivo not in {"disco", "terminal"}:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "dispositivo deve ser 'disco' ou 'terminal'"
        )
    
    # tamanho é opcional, default 1
    if "tamanho" in passo:
        tamanho = passo.get("tamanho")
        if not isinstance(tamanho, int) or isinstance(tamanho, bool):
            raise ErroCarga(
                f"processo {pid}, thread {tid}, passo {idx_passo}: "
                "tamanho deve ser inteiro"
            )
        if tamanho < 1:
            raise ErroCarga(
                f"processo {pid}, thread {tid}, passo {idx_passo}: "
                "tamanho deve ser >= 1"
            )


def _validar_io_async(passo, pid, tid, idx_passo):
    """Valida um passo IO_ASYNC."""
    if "dispositivo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "IO_ASYNC requer 'dispositivo'"
        )
    
    dispositivo = passo.get("dispositivo")
    if dispositivo not in {"disco", "terminal"}:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "dispositivo deve ser 'disco' ou 'terminal'"
        )
    
    if "rotulo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "IO_ASYNC requer 'rotulo'"
        )
    
    rotulo = passo.get("rotulo")
    if not isinstance(rotulo, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "rotulo deve ser string"
        )


def _validar_await(passo, rotulos_io_async, pid, tid, idx_passo):
    """Valida um passo AWAIT."""
    if "rotulo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "AWAIT requer 'rotulo'"
        )
    
    rotulo = passo.get("rotulo")
    if not isinstance(rotulo, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "rotulo deve ser string"
        )
    
    if rotulo not in rotulos_io_async:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            f"rotulo '{rotulo}' nao foi definido por um IO_ASYNC anterior"
        )


def _validar_arq_criar(passo, pid, tid, idx_passo):
    """Valida um passo ARQ_CRIAR."""
    if "caminho" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_CRIAR requer 'caminho'"
        )
    
    caminho = passo.get("caminho")
    if not isinstance(caminho, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "caminho deve ser string"
        )
    
    if not caminho.startswith("/"):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "caminho deve comecar com '/'"
        )
    
    if "arquivo_tipo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_CRIAR requer 'arquivo_tipo'"
        )
    
    arquivo_tipo = passo.get("arquivo_tipo")
    if not isinstance(arquivo_tipo, str) or arquivo_tipo not in {"arquivo", "diretorio"}:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "arquivo_tipo deve ser 'arquivo' ou 'diretorio'"
        )

    permissoes = passo.get("permissoes", "rw")
    if not isinstance(permissoes, str) or permissoes not in {"r", "w", "rw"}:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "permissoes deve ser 'r', 'w' ou 'rw'"
        )


def _validar_arq_abrir(passo, pid, tid, idx_passo):
    """Valida um passo ARQ_ABRIR."""
    if "caminho" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_ABRIR requer 'caminho'"
        )
    
    caminho = passo.get("caminho")
    if not isinstance(caminho, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "caminho deve ser string"
        )
    
    if not caminho.startswith("/"):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "caminho deve comecar com '/'"
        )
    
    if "modo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_ABRIR requer 'modo'"
        )
    
    modo = passo.get("modo")
    if not isinstance(modo, str) or modo not in {"r", "w"}:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "modo deve ser 'r' ou 'w'"
        )
    
    if "rotulo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_ABRIR requer 'rotulo'"
        )
    
    rotulo = passo.get("rotulo")
    if not isinstance(rotulo, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "rotulo deve ser string"
        )


def _validar_arq_escrever(passo, rotulos_abertos, pid, tid, idx_passo):
    """Valida um passo ARQ_ESCREVER."""
    if "rotulo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_ESCREVER requer 'rotulo'"
        )
    
    rotulo = passo.get("rotulo")
    if not isinstance(rotulo, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "rotulo deve ser string"
        )
    if rotulo not in rotulos_abertos:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            f"rotulo '{rotulo}' nao foi aberto/declarado por ARQ_ABRIR"
        )
    
    if "bytes" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_ESCREVER requer 'bytes'"
        )
    
    bytes_val = passo.get("bytes")
    if not isinstance(bytes_val, int) or isinstance(bytes_val, bool):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "bytes deve ser inteiro"
        )
    
    if bytes_val < 0:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "bytes deve ser >= 1"
        )


def _validar_arq_ler(passo, rotulos_abertos, pid, tid, idx_passo):
    """Valida um passo ARQ_LER."""
    if "rotulo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_LER requer 'rotulo'"
        )
    
    rotulo = passo.get("rotulo")
    if not isinstance(rotulo, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "rotulo deve ser string"
        )
    if rotulo not in rotulos_abertos:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            f"rotulo '{rotulo}' nao foi aberto/declarado por ARQ_ABRIR"
        )
    
    if "bytes" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_LER requer 'bytes'"
        )
    
    bytes_val = passo.get("bytes")
    if not isinstance(bytes_val, int) or isinstance(bytes_val, bool):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "bytes deve ser inteiro"
        )
    
    if bytes_val < 0:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "bytes deve ser >= 1"
        )


def _validar_arq_fechar(passo, rotulos_abertos, pid, tid, idx_passo):
    """Valida um passo ARQ_FECHAR."""
    if "rotulo" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_FECHAR requer 'rotulo'"
        )
    
    rotulo = passo.get("rotulo")
    if not isinstance(rotulo, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "rotulo deve ser string"
        )
    if rotulo not in rotulos_abertos:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            f"rotulo '{rotulo}' nao foi aberto/declarado por ARQ_ABRIR"
        )


def _validar_arq_remover(passo, pid, tid, idx_passo):
    """Valida um passo ARQ_REMOVER."""
    if "caminho" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_REMOVER requer 'caminho'"
        )
    
    caminho = passo.get("caminho")
    if not isinstance(caminho, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "caminho deve ser string"
        )
    
    if not caminho.startswith("/"):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "caminho deve comecar com '/'"
        )


def _validar_arq_listar(passo, pid, tid, idx_passo):
    """Valida um passo ARQ_LISTAR."""
    if "caminho" not in passo:
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "ARQ_LISTAR requer 'caminho'"
        )
    
    caminho = passo.get("caminho")
    if not isinstance(caminho, str):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "caminho deve ser string"
        )
    
    if not caminho.startswith("/"):
        raise ErroCarga(
            f"processo {pid}, thread {tid}, passo {idx_passo}: "
            "caminho deve comecar com '/'"
        )
