import re
import unicodedata


def normalizar(s: str) -> str:
    """Minusculas, sem acento, '-' e apostrofos viram espaco, espacos colapsados."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[-'\u2019`]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()
