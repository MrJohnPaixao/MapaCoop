"""Acrescenta uma falha a falhas.json e ao relatorio.md (usado pelo workflow mensal).

Qualquer entrada em falhas.json faz o PR mensal ser aberto como rascunho.
Uso: python scripts/registrar_falha.py REGRA DETALHE [--relatorio relatorio.md] [--log arquivo]
"""
import argparse
import json
import sys
from pathlib import Path

LINHAS_LOG = 60


def registrar(regra: str, detalhe: str, relatorio: Path, log: Path | None = None) -> None:
    relatorio = Path(relatorio)
    arq_falhas = relatorio.parent / "falhas.json"
    falhas = json.loads(arq_falhas.read_text(encoding="utf-8")) if arq_falhas.exists() else []
    falhas.append({"regra": regra, "detalhe": detalhe})
    arq_falhas.write_text(json.dumps(falhas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    texto = relatorio.read_text(encoding="utf-8") if relatorio.exists() else ""
    linhas = texto.splitlines()
    aviso = f"> ⚠️ Validação encontrou {len(falhas)} problema(s)"
    if linhas and linhas[0].startswith("> ⚠️"):
        linhas[0] = aviso
    else:
        linhas = [aviso, ""] + linhas
    linhas += ["", f"## Falha: {regra}", "", detalhe]
    if log is not None and Path(log).exists():
        fim = Path(log).read_text(encoding="utf-8", errors="replace").splitlines()[-LINHAS_LOG:]
        linhas += ["", "```", *fim, "```"]
    relatorio.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("regra")
    ap.add_argument("detalhe")
    ap.add_argument("--relatorio", type=Path, default=Path("relatorio.md"))
    ap.add_argument("--log", type=Path)
    args = ap.parse_args(argv)
    registrar(args.regra, args.detalhe, args.relatorio, args.log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
