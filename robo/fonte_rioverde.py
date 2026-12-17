"""Fonte Prefeitura de Rio Verde: RSS de notícias da prefeitura e as páginas de downloads da Secretaria de Cultura.

- RSS: só notícias que falam de inscrição, edital, prêmio, hackathon etc. (o RSS da Secult está vazio; as
  notícias de cultura saem no RSS geral da prefeitura).
- Downloads da Secult: cada edital é um bloco com título ("Edital de Chamamento Público Nº 004/2026") e PDFs.
  Bloco novo vira item, e a IA lê as primeiras páginas do PDF do edital.
"""
import re
from comum import DIST, pegar_html, ler_rss, sem_acento, texto_limpo, texto_pdf

NOME = "Rio Verde"
FEED = "https://www.rioverde.go.gov.br/feed/"
DOWNLOADS = ["https://www.rioverde.go.gov.br/secult/download/fomento-a-cultura/",
             "https://www.rioverde.go.gov.br/secult/download/lei-aldir-blanc-ciclo-2/"]
PISTAS = ["inscric", "inscrev", "edital de chamamento", "chamamento", "premio", "premia", "hackat", "jam", "concurso cultural",
          "mostra", "festival", "selecao", "seleciona", "oficina", "curso gratuito", "bolsa", "credenciamento"]
FORA = ["eliminacao de documentos", "chamada publica 2027", "transporte publico aos servidores", "resultado"]
CID, KM = "Rio Verde-GO", DIST.get("5218805")


def base(ident, titulo, url, data, texto, tipo):
    return {"id": ident, "fonte": NOME, "orgao": "Prefeitura de Rio Verde", "esfera": "municipal",
            "t": titulo[:140], "d": [texto[:300]] if texto else [], "url": url, "cid": CID, "km": KM,
            "premio": None, "salario": None, "tipos": [], "cron": [], "publicado": data,
            "texto_aviso": f"Fonte: Prefeitura de Rio Verde-GO ({tipo}).\nTítulo: {titulo}\nTexto: {texto}"[:6000]}


def blocos_download(h):
    """[(título do bloco, primeiro PDF)]"""
    saida = []
    for sec in h.split('<section class="download-group')[1:]:
        t = re.search(r"<h3[^>]*>(.*?)</h3>", sec, re.S)
        pdf = re.search(r'href="([^"]+\.pdf)"', sec, re.I)
        if t:
            saida.append((texto_limpo(t[1]), pdf[1] if pdf else None))
    return saida


def coletar(conhecidos):
    itens = []
    for n in ler_rss(pegar_html(FEED, NOME)):
        ident = "rioverde:" + n["link"].rstrip("/").rsplit("/", 1)[-1]
        txt = sem_acento(n["titulo"] + " " + n["texto"][:600])
        if ident in conhecidos or not any(p in txt for p in PISTAS) or any(p in sem_acento(n["titulo"]) for p in FORA):
            continue
        itens.append(base(ident, n["titulo"], n["link"], n["data"], n["texto"], "notícia"))
    primeira_vez = not any(k.startswith("rioverde-dl:") for k in conhecidos)
    for pagina in DOWNLOADS:
        for titulo, pdf in blocos_download(pegar_html(pagina, NOME)):
            st = sem_acento(titulo)
            if not re.search(r"edital|chamamento|concurso", st) or re.search(r"resultado|portaria|errata|retifica|lista", st):
                continue
            ident = "rioverde-dl:" + re.sub(r"[^a-z0-9]+", "-", st).strip("-")[:80]
            if ident in conhecidos or any(i["id"] == ident for i in itens):
                continue
            it = base(ident, titulo, pdf or pagina, None, "", "página de downloads da Secretaria de Cultura")
            if primeira_vez:  # editais que já estavam lá antes do robô: só registra, não vão ao mural
                it["so_registrar"] = "já publicado antes de o robô vigiar a página"
            elif pdf:
                it["texto_aviso"] += "\nEdital (primeiras páginas):\n" + texto_pdf(pdf, NOME)
                it["texto_aviso"] = it["texto_aviso"][:9000]
            itens.append(it)
    print(f"Rio Verde: {len(itens)} itens novos" + (" (primeira leitura dos downloads: só registro)" if primeira_vez else ""))
    return itens
