"""Leitura comum das fontes do Governo de Goiás (goias.gov.br, WordPress): FAPEG e Secult GO.

Lê o RSS oficial de notícias (3 páginas, últimos 60 dias) e guarda só as notícias que falam de inscrição,
edital, chamada, prêmio, bolsa etc. Notícias de resultado, habilitados ou selecionados ficam de fora.
A IA confere depois se ainda dá para se inscrever (ela sabe a data de hoje).
Obs.: em 17/12/2026 o goias.gov.br recusou o GitHub (403); em 18/12 abriu normalmente. Se voltar a recusar,
só esta fonte falha e o erro aparece no mural.
"""
from datetime import timedelta
from comum import DIST, HOJE, pegar_html, ler_rss, sem_acento

PISTAS = ["inscric", "inscrev", "edital", "editais", "chamada", "chamamento", "premio", "premia", "bolsa", "selecao",
          "seleciona", "submiss", "convocatoria", "oportunidade", "vagas", "hackathon", "jogos", "games", "oficina gratuita"]
FORA = ["resultado", "habilitad", "selecionad", "homologa", "classificad", "aprovad", "contemplad",
        "recebe premio", "conquista", "celebra"]
DIAS = 60


def coletar_wp(conhecidos, nome, orgao, feed, prefixo):
    limite = (HOJE - timedelta(days=DIAS)).strftime("%Y-%m-%d")
    itens = []
    for pagina in range(1, 4):
        noticias = ler_rss(pegar_html(feed + (f"?paged={pagina}" if pagina > 1 else ""), nome))
        for n in noticias:
            if n["data"] and n["data"] < limite:
                continue
            ident = prefixo + n["link"].rstrip("/").rsplit("/", 1)[-1]
            titulo = sem_acento(n["titulo"])
            txt = sem_acento(n["titulo"] + " " + n["texto"][:800])
            if ident in conhecidos or any(i["id"] == ident for i in itens):
                continue
            if not any(p in txt for p in PISTAS) or any(p in titulo for p in FORA):
                continue
            itens.append({"id": ident, "fonte": nome, "orgao": orgao, "esfera": "estadual",
                          "t": n["titulo"][:140], "d": [n["texto"][:300]] if n["texto"] else [], "url": n["link"],
                          "cid": "Goiânia-GO", "km": DIST.get("5208707"), "premio": None, "salario": None,
                          "tipos": [], "cron": [], "publicado": n["data"],
                          "texto_aviso": f"Fonte: {orgao} (notícia oficial).\nTítulo: {n['titulo']}\nTexto: {n['texto']}"[:6000]})
        if len(noticias) < 10 or (noticias[-1]["data"] or "9") < limite:
            break
    print(f"{nome}: {len(itens)} itens novos")
    return itens
