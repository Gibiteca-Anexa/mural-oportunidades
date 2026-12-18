"""Fonte FAPEG (Fundação de Amparo à Pesquisa do Estado de Goiás): RSS oficial de notícias. Ver fonte_goias.py."""
from fonte_goias import coletar_wp

NOME = "FAPEG"


def coletar(conhecidos):
    return coletar_wp(conhecidos, NOME, "FAPEG", "https://goias.gov.br/fapeg/feed/", "fapeg:")
