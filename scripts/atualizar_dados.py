"""Gera data/v2: baixa/monta, valida contra o anterior e escreve relatorio.md + falhas.json.

Sai com codigo 0 sempre que os dados foram gerados (falhas de validacao vao ao relatorio).
ATENCAO: data/v2 e sobrescrito mesmo com falhas. Revise relatorio.md/falhas.json antes de
rodar de novo localmente: uma segunda rodada compara contra os dados ja sobrescritos e
deixaria de reportar as mesmas mudancas.
"""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from pipeline import montar, resumo, validar  # noqa: E402


def principal(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saida", type=Path, default=RAIZ / "data" / "v2")
    ap.add_argument("--sem-rede", action="store_true",
                    help="usa apenas caches em .cache/ (malhas, SIDRA, periodos SIDRA, snapshot do BCB da ultima rodada)")
    ap.add_argument("--relatorio", type=Path, default=Path("relatorio.md"))
    ap.add_argument("--cache", type=Path, default=RAIZ / ".cache")
    args = ap.parse_args(argv)

    alteracoes = json.loads((RAIZ / "data" / "manual" / "cooperativas_alteracoes.json")
                            .read_text(encoding="utf-8"))
    anterior = args.saida if (args.saida / "meta.json").exists() else None
    with tempfile.TemporaryDirectory() as tmp:
        novo = Path(tmp) / "v2"
        falhas = montar.montar(novo, args.cache, sem_rede=args.sem_rede)
        falhas += validar.validar(novo, anterior, alteracoes)
        texto = resumo.resumir(novo, anterior, falhas)
        args.saida.mkdir(parents=True, exist_ok=True)
        for arq in novo.glob("*.json"):
            shutil.copyfile(arq, args.saida / arq.name)

    args.relatorio.parent.mkdir(parents=True, exist_ok=True)
    args.relatorio.write_text(texto, encoding="utf-8")
    (args.relatorio.parent / "falhas.json").write_text(
        json.dumps(falhas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
