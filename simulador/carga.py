"""Carregamento e validação da carga de trabalho em JSON."""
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
    except OSError as e:
        raise ErroCarga(f"nao foi possivel ler {caminho}: {e.strerror}")
    except UnicodeDecodeError:
        raise ErroCarga(f"{caminho} nao esta em UTF-8")
    except json.JSONDecodeError as e:
        raise ErroCarga(f"JSON invalido em {caminho}: {e}")

    _validar_carga(dados)

    return Carga(dados["processos"])


# --- Verificações básicas: levantam ErroCarga, com o local no início ---

def _exigir(condicao, local, mensagem):
    if not condicao:
        raise ErroCarga(f"{local}: {mensagem}" if local else mensagem)


def _exigir_dict(valor, local):
    _exigir(isinstance(valor, dict), local, "nao eh um dicionario")


def _exigir_inteiro(valor, nome, local, minimo=None):
    _exigir(isinstance(valor, int) and not isinstance(valor, bool),
            local, f"{nome} deve ser inteiro")
    if minimo is not None:
        _exigir(valor >= minimo, local, f"{nome} deve ser >= {minimo}")


def _obter(objeto, chave, local):
    _exigir(chave in objeto, local, f"chave '{chave}' nao encontrada")
    return objeto[chave]


def _obter_inteiro(objeto, chave, local, minimo=None):
    valor = _obter(objeto, chave, local)
    _exigir_inteiro(valor, chave, local, minimo)
    return valor


def _obter_lista(objeto, chave, local, mensagem_vazia):
    valor = _obter(objeto, chave, local)
    _exigir(isinstance(valor, list), local, f"'{chave}' deve ser uma lista")
    _exigir(len(valor) > 0, local, mensagem_vazia)
    return valor


# --- Campos dos passos: cada função valida (valor, nome, local, rotulos) ---

def _inteiro(minimo):
    def validar(valor, nome, local, rotulos):
        _exigir_inteiro(valor, nome, local, minimo)
    return validar


def _opcao(*opcoes):
    textos = [f"'{opcao}'" for opcao in opcoes]
    lista = " ou ".join([", ".join(textos[:-1]), textos[-1]])

    def validar(valor, nome, local, rotulos):
        _exigir(isinstance(valor, str) and valor in opcoes,
                local, f"{nome} deve ser {lista}")
    return validar


def _texto(valor, nome, local, rotulos):
    _exigir(isinstance(valor, str), local, f"{nome} deve ser string")


def _caminho(valor, nome, local, rotulos):
    _texto(valor, nome, local, rotulos)
    _exigir(valor.startswith("/"), local, f"{nome} deve comecar com '/'")


def _rotulo_async(valor, nome, local, rotulos):
    _texto(valor, nome, local, rotulos)
    _exigir(valor in rotulos["async"], local,
            f"rotulo '{valor}' nao foi definido por um IO_ASYNC anterior")


def _rotulo_arquivo(valor, nome, local, rotulos):
    _texto(valor, nome, local, rotulos)
    _exigir(valor in rotulos["arquivo"], local,
            f"rotulo '{valor}' nao foi aberto/declarado por ARQ_ABRIR")


_DISPOSITIVO = _opcao("disco", "terminal")
_TRANSFERENCIA = {"rotulo": _rotulo_arquivo, "bytes": _inteiro(0)}

# Tipo de passo -> campos obrigatórios, na ordem de validação
_CAMPOS = {
    "CPU": {"duracao": _inteiro(1)},
    "MEM": {"endereco": _inteiro(0)},
    "IO": {"dispositivo": _DISPOSITIVO},
    "IO_ASYNC": {"dispositivo": _DISPOSITIVO, "rotulo": _texto},
    "AWAIT": {"rotulo": _rotulo_async},
    "ARQ_CRIAR": {"caminho": _caminho, "arquivo_tipo": _opcao("arquivo", "diretorio")},
    "ARQ_ABRIR": {"caminho": _caminho, "modo": _opcao("r", "w"), "rotulo": _texto},
    "ARQ_ESCREVER": _TRANSFERENCIA,
    "ARQ_LER": _TRANSFERENCIA,
    "ARQ_FECHAR": {"rotulo": _rotulo_arquivo},
    "ARQ_REMOVER": {"caminho": _caminho},
    "ARQ_LISTAR": {"caminho": _caminho},
}

_CAMPOS_OPCIONAIS = {
    "IO": {"tamanho": _inteiro(1)},
    "ARQ_CRIAR": {"permissoes": _opcao("r", "w", "rw")},
}


# --- Estrutura da carga ---

def _validar_carga(dados):
    """Valida a estrutura e conteúdo da carga.

    Levanta ErroCarga com mensagem objetiva para cada erro.
    """
    _exigir(isinstance(dados, dict) and "processos" in dados,
            "", "chave 'processos' nao encontrada")
    processos = _obter_lista(dados, "processos", "",
                             "'processos' nao pode estar vazio")
    pids_vistos = set()
    for indice, processo in enumerate(processos):
        _validar_processo(processo, f"processo {indice}", pids_vistos)


def _validar_processo(processo, local, pids_vistos):
    _exigir_dict(processo, local)
    pid = _obter_inteiro(processo, "id", local, minimo=1)
    _exigir(pid not in pids_vistos, local, f"id duplicado {pid}")
    pids_vistos.add(pid)

    local = f"processo {pid}"
    _obter_inteiro(processo, "chegada", local, minimo=0)
    _obter_inteiro(processo, "prioridade", local, minimo=0)
    threads = _obter_lista(processo, "threads", local, "deve ter >= 1 thread")

    # Descritores pertencem ao processo: o rótulo vale em todas as threads
    rotulos_arquivo = _rotulos_de_arquivo(threads)
    tids_vistos = set()
    for indice, thread in enumerate(threads):
        _validar_thread(thread, pid, indice, tids_vistos, rotulos_arquivo)


def _rotulos_de_arquivo(threads):
    """Rótulos declarados por ARQ_ABRIR em qualquer thread do processo."""
    rotulos = set()
    for thread in threads:
        passos = thread.get("passos") if isinstance(thread, dict) else None
        for passo in passos if isinstance(passos, list) else ():
            if isinstance(passo, dict) and passo.get("tipo") == "ARQ_ABRIR":
                if isinstance(passo.get("rotulo"), str):
                    rotulos.add(passo["rotulo"])
    return rotulos


def _validar_thread(thread, pid, indice, tids_vistos, rotulos_arquivo):
    local = f"processo {pid}, thread {indice}"
    _exigir_dict(thread, local)
    tid = _obter_inteiro(thread, "id", local)

    local = f"processo {pid}, thread {tid}"
    _exigir(tid not in tids_vistos, local, "id de thread duplicado")
    tids_vistos.add(tid)
    passos = _obter_lista(thread, "passos", local, "'passos' nao pode estar vazio")

    # Rótulos de IO_ASYNC valem apenas dentro da própria thread
    rotulos = {"async": set(), "arquivo": rotulos_arquivo}
    for indice_passo, passo in enumerate(passos):
        _validar_passo(passo, f"{local}, passo {indice_passo}", rotulos)


def _validar_passo(passo, local, rotulos):
    _exigir_dict(passo, local)
    tipo = _obter(passo, "tipo", local)
    _exigir(isinstance(tipo, str) and tipo in _CAMPOS,
            local, f"tipo '{tipo}' desconhecido")

    for nome, validar in _CAMPOS[tipo].items():
        _exigir(nome in passo, local, f"{tipo} requer '{nome}'")
        validar(passo[nome], nome, local, rotulos)
    for nome, validar in _CAMPOS_OPCIONAIS.get(tipo, {}).items():
        if nome in passo:
            validar(passo[nome], nome, local, rotulos)

    if tipo == "IO_ASYNC":
        rotulos["async"].add(passo["rotulo"])
