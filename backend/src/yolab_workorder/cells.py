import unicodedata


def formula_prefix(value: str) -> bool:
    for char in value:
        if not char.isspace() and not unicodedata.category(char).startswith("C"):
            return char in "=+-@"
    return False
