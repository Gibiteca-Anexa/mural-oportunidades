"""Fonte Ministério da Cultura: lê a página de notícias e a de editais abertos (o gov.br não tem RSS).

Notícia só vira candidata se o título ou o resumo falar de inscrição, edital, prêmio etc.
A IA depois lê o texto e decide se é mesmo uma oportunidade com inscrição.
"""
import re
from datetime import timedelta
from comum import HOJE, data_br, pegar_html, sem_acento, texto_limpo

NOME = "MinC"
BASE = "https://www.gov.br/cultura/pt-br/assuntos"
NOTICIAS = BASE + "/noticias"
EDITAIS = BASE + "/editais/inscricoes-abertas"
DIAS = 21          # notícias mais antigas que isso não são lidas
MAX_PAGINAS = 5    # 30 notícias por página
PISTAS = ["inscric", "inscrev", "edital", "editais", "premio", "premia", "chamada", "chamamento", "selecao", "seleciona",
          "concurso", "bolsa", "convocatoria", "oportunidade", "vagas", "hackathon", "jam", "jogos", "games", "submiss"]


def ident(url):
    return "minc:" + url.split("/pt-br/", 1)[-1].strip("/")


def ler_listagem(pagina_html):
    """Devolve [(url, titulo, data, resumo)] da página de notícias."""
    saida = []
    for bloco in pagina_html.split('<div class="conteudo">')[1:]:
        a = re.search(r'<h2 class="titulo">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', bloco, re.S)
        if not a:
            continue
        d = re.search(r'<span class="data">\s*([\d/]+)\s*</span>\s*<span>\s*-\s*</span>(.*?)</span>', bloco, re.S)
        saida.append((a[1], texto_limpo(a[2]), data_br(d[1]) if d else None, texto_limpo(d[2]) if d else ""))
    return saida


def ler_pagina(url):
    """Título, data de publicação e texto principal de uma página do gov.br."""
    h = pegar_html(url, NOME)
    t = re.search(r'<h1[^>]*class="documentFirstHeading"[^>]*>(.*?)</h1>', h, re.S) or re.search(r"<title>(.*?)</title>", h, re.S)
    pub = re.search(r'documentPublished.*?class="value">([^<]+)<', h, re.S)
    ini = h.find('id="content-core"')
    fim = h.find('id="viewlet-below-content"', ini)
    corpo = texto_limpo(h[ini:fim if fim > 0 else ini + 40000]) if ini > 0 else ""
    desc = re.search(r'class="documentDescription"[^>]*>(.*?)</', h, re.S)
    return (texto_limpo(t[1]).split(" — ")[0] if t else url, data_br(pub[1]) if pub else None,
            texto_limpo(desc[1]) if desc else "", corpo)


def montar(url, titulo, publicado, resumo, corpo, tipo):
    return {
        "id": ident(url),
        "fonte": NOME,
        "orgao": "Ministério da Cultura",
        "esfera": "federal",
        "t": titulo[:140],
        "d": [x for x in (resumo,) if x] or [corpo[:300]],
        "url": url,
        "cid": "Nacional",
        "km": None,
        "premio": None, "salario": None, "tipos": [],
        "cron": [],
        "publicado": publicado,
        "texto_aviso": f"Fonte: Ministério da Cultura ({tipo} publicada em {publicado or 'data não informada'}).\n"
                       f"Título: {titulo}\nResumo: {resumo}\nTexto: {corpo}"[:6000],
    }


def coletar(conhecidos):
    limite = (HOJE - timedelta(days=DIAS)).strftime("%Y-%m-%d")
    candidatas, vistas = [], 0
    for p in range(MAX_PAGINAS):
        lista = ler_listagem(pegar_html(f"{NOTICIAS}?b_start:int={30 * p}", NOME))
        vistas += len(lista)
        for url, titulo, data, resumo in lista:
            if data and data < limite:
                continue
            if ident(url) in conhecidos:
                continue
            if any(k in sem_acento(titulo + " " + resumo) for k in PISTAS):
                candidatas.append((url, "notícia"))
        if not lista or all(d and d < limite for _, _, d, _ in lista):
            break
    # página de editais com inscrição aberta: tudo que está lá é candidato
    h = pegar_html(EDITAIS, NOME)
    links = sorted(set(re.findall(r'href="(' + re.escape(EDITAIS) + r'/[^"#?]+)"', h)))
    pastas = {}
    for u in links:
        if re.search(r"\.(pdf|docx?|xlsx?|odt|zip)$|@@|/view$", u, re.I):
            continue
        pasta = u[len(EDITAIS) + 1:].split("/")[0]
        if pasta in ("editais-abertos", "inscricoes-abertas"):  # a própria página de listagem
            continue
        pastas.setdefault(pasta, u)  # um link por edital
    for u in pastas.values():
        if ident(u) not in conhecidos:
            candidatas.append((u, "página de edital"))
    print(f"MinC: {vistas} notícias vistas, {len(pastas)} editais na página de abertos, {len(candidatas)} novas para ler")
    itens = []
    for url, tipo in candidatas:
        try:
            titulo, pub, resumo, corpo = ler_pagina(url)
        except RuntimeError as e:
            print(f"  MinC: pulei {url} ({e})")
            continue
        itens.append(montar(url, titulo, pub, resumo, corpo, tipo))
    return itens
