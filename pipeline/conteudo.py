"""Conteudo de data/v2 sem carimbos: comparacao e hash deterministico.

Mesma regra em todo lugar (versao_dados, resumo do PR, scripts/dados_mudaram.py):
os campos de IGNORAR nao contam como mudanca de dados.
"""
import hashlib
import json
import re
from datetime import date

IGNORAR = {"versao_dados", "gerado_em", "consultado_em"}
RE_VERSAO = re.compile(r"^\d{4}-\d{2}-\d{2}\.[0-9a-f]{6}$")


def limpar(o):
    """Copia de `o` sem as chaves de IGNORAR (em qualquer profundidade)."""
    if isinstance(o, dict):
        return {k: limpar(v) for k, v in o.items() if k not in IGNORAR}
    if isinstance(o, list):
        return [limpar(v) for v in o]
    return o


def hash_conteudo(arquivos: dict) -> str:
    """Hash hex (sha256) de {nome: corpo}, sem carimbos e independente da ordem das chaves."""
    texto = json.dumps(limpar(arquivos), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def versao_dados(dia: date, arquivos: dict) -> str:
    """"AAAA-MM-DD.<6 hex>": dois conjuntos diferentes no mesmo dia nunca coincidem."""
    return f"{dia.isoformat()}.{hash_conteudo(arquivos)[:6]}"
