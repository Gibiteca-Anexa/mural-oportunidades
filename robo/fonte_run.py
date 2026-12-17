"""Fonte RUN (events.run.world): jams gratuitas, todas com prêmio em dinheiro (leitura da página).

A página lista também jams passadas: a IA lê cada evento novo uma vez e tira as que já encerraram.
"""
import re, time
from comum import pegar_html, texto_limpo

NOME = "RUN"
SITE = "https://events.run.world/"


def coletar(conhecidos):
    h = pegar_html(SITE, NOME)
    # os links vêm no HTML (relativos ou absolutos) e na lista de dados estruturados (JSON-LD)
    slugs = re.findall(r'href="(?:https://events\.run\.world)?/events/([a-z0-9-]+)/?"', h)
    slugs += re.findall(r'events\.run\.world/events/([a-z0-9-]+)', h)
    links = sorted({SITE + "events/" + m + "/" for m in slugs})
    itens = []
    for url in links:
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        ident = "run:" + slug
        if ident in conhecidos:
            continue
        time.sleep(1)
        try:
            p = pegar_html(url, NOME, tentativas=2)
        except RuntimeError:
            continue
        t = re.search(r"<title>(.*?)</title>", p, re.S)
        titulo = texto_limpo(t[1]).split(" | ")[0] if t else slug
        ini = p.find("<main")
        texto = texto_limpo(p[ini if ini > 0 else 0:][:40000])
        itens.append({"id": ident, "fonte": NOME, "orgao": "RUN", "esfera": "", "t": titulo[:140], "d": [texto[:300]],
                      "url": url, "cid": "Online", "km": None, "premio": None, "salario": None, "tipos": ["game jam"],
                      "cron": [], "publicado": None,
                      "texto_aviso": f"Fonte: RUN (plataforma de game jams com prêmio em dinheiro).\nTítulo: {titulo}\n"
                                     f"Texto: {texto}"[:6000]})
    print(f"RUN: {len(links)} eventos na página, {len(itens)} novos")
    return itens
