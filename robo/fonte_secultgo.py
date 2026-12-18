"""Fonte Secult GO (Secretaria de Estado da Cultura de Goiás, inclui a PNAB estadual): RSS oficial. Ver fonte_goias.py."""
from fonte_goias import coletar_wp

NOME = "Secult GO"


def coletar(conhecidos):
    return coletar_wp(conhecidos, NOME, "Secretaria de Estado da Cultura de Goiás", "https://goias.gov.br/cultura/feed/", "secultgo:")
