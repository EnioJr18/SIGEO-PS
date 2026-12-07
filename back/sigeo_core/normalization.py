import re


def normalize_string_list(values, *, max_items, max_length):
    if not isinstance(values, list):
        raise ValueError("Informe uma lista de textos.")
    if len(values) > max_items:
        raise ValueError(f"Informe no máximo {max_items} itens.")

    normalized = []
    seen = set()
    for value in values:
        if not isinstance(value, str):
            raise ValueError("Todos os itens precisam ser textos.")
        item = re.sub(r"\s+", " ", value).strip()
        if not item:
            raise ValueError("Os itens não podem ficar vazios.")
        if len(item) > max_length:
            raise ValueError(f"Cada item pode ter no máximo {max_length} caracteres.")
        folded = item.casefold()
        if folded not in seen:
            seen.add(folded)
            normalized.append(item)
    return normalized
