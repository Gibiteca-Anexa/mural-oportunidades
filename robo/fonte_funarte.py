"""Fonte Funarte: página de chamadas públicas do ano (leitura da página; o gov.br não tem RSS).

O endereço muda a cada ano (chamadas-2026, chamadas-2027): o robô lê o do ano atual e, se já existir, o do próximo.
"""
import re
from comum import HOJE
from fonte_minc import ler_pagina

NOME = "Funarte"
BASE = "https://www.gov.br/funarte/pt-br/fomento/chamadas-{}"


def coletar(conhecidos):
    from comum import pegar_html
    itens, vistas = [], 0
    for ano in (HOJE.year, HOJE.year + 1):
        pagina = BASE.format(ano)
        try:
            h = pegar_html(pagina, NOME, tentativas=1 if ano > HOJE.year else 4)
        except RuntimeError:
            continue  # a página do próximo ano ainda não existe
        links = {}
        for u in re.findall(r'href="(' + re.escape(pagina) + r'/[^"#?]+)"', h):
            if re.search(r"\.(pdf|docx?|xlsx?|odt|zip)$|@@|/view$", u, re.I):
                continue
            links.setdefault(u[len(pagina) + 1:].split("/")[0], u)
        vistas += len(links)
        for pasta, url in links.items():
            ident = f"funarte:{ano}/{pasta}"
            if ident in conhecidos:
                continue
            try:
                titulo, pub, resumo, corpo = ler_pagina(url)
            except RuntimeError as e:
                print(f"  Funarte: pulei {url} ({e})")
                continue
            itens.append({"id": ident, "fonte": NOME, "orgao": "Funarte", "esfera": "federal", "t": titulo[:140],
                          "d": [resumo or corpo[:300]], "url": url, "cid": "Nacional", "km": None,
                          "premio": None, "salario": None, "tipos": [], "cron": [], "publicado": pub,
                          "texto_aviso": f"Fonte: Funarte, chamadas públicas de {ano}.\nTítulo: {titulo}\n"
                                         f"Resumo: {resumo}\nTexto: {corpo}"[:6000]})
    print(f"Funarte: {vistas} chamadas na página, {len(itens)} novas")
    return itens
