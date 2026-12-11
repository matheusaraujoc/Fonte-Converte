"""Conjuntos de caracteres padrao usados na deteccao e na associacao."""

UPPER = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
LOWER = list("abcdefghijklmnopqrstuvwxyz")
DIGITS = list("0123456789")
# Acentos e pontuacao comuns no portugues.
PT_EXTRA = list("ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ")
PT_EXTRA_LOWER = list("áàâãäéèêëíìîïóòôõöúùûüçñ")
PUNCT = list(".,;:!?-_'\"()[]{}/@#$%&*+=")

# Ordem padrao sugerida ao preencher automaticamente.
DEFAULT_ORDER = UPPER + LOWER + DIGITS + PUNCT + PT_EXTRA + PT_EXTRA_LOWER


def suggest_fill(count: int) -> list[str]:
    """Sugere uma lista de caracteres para `count` glifos detectados."""
    seq = DEFAULT_ORDER
    if count <= len(seq):
        return seq[:count]
    # Se houver mais glifos que caracteres conhecidos, completa com vazio.
    return seq + [""] * (count - len(seq))


def char_label(ch: str) -> str:
    """Nome legivel de um caractere (para a interface)."""
    names = {
        " ": "espaço",
        ".": "ponto",
        ",": "vírgula",
    }
    return names.get(ch, ch)
