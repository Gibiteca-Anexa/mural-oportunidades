"""Fonte YouTube: feed oficial de vídeos (Atom) de canais que anunciam jams, como o do André Young (Game Jaaj).

O YouTube dá um feed por canal: https://www.youtube.com/feeds/videos.xml?channel_id=UC...
Só entram vídeos dos últimos 60 dias cujo título ou descrição fala de jam, prêmio ou inscrição.
A IA confere depois se há mesmo uma oportunidade com inscrição aberta.
Para incluir um canal: acrescente em CANAIS o nome e o channel_id (começa com UC).
"""
import re
from datetime import timedelta
from comum import HOJE, pegar_html, sem_acento, texto_limpo

NOME = "YouTube"
CANAIS = [("André Young", "UCv29ytb-v_Ph6QZOypGFyEw")]  # confirmado por ele em 18/12/2026 (sadsocket.com/about)
PISTAS = ["jam", "jaaj", "inscric", "inscrev", "premio", "premiacao", "concurso", "desafio", "hackathon", "edital"]
DIAS = 60


def coletar(conhecidos):
    limite = (HOJE - timedelta(days=DIAS)).strftime("%Y-%m-%d")
    itens = []
    for dono, canal in CANAIS:
        xml = pegar_html(f"https://www.youtube.com/feeds/videos.xml?channel_id={canal}", NOME)
        for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
            def campo(tag):
                m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", e, re.S)
                return m[1].strip() if m else ""
            vid, titulo, data = campo("yt:videoId"), texto_limpo(campo("title")), campo("published")[:10]
            desc = texto_limpo(campo("media:description"))
            ident = "yt:" + vid
            if not vid or ident in conhecidos or (data and data < limite):
                continue
            if not any(p in sem_acento(titulo + " " + desc[:1500]) for p in PISTAS):
                continue
            itens.append({"id": ident, "fonte": NOME, "orgao": dono, "esfera": "", "t": titulo[:140],
                          "d": [desc[:300]] if desc else [], "url": f"https://www.youtube.com/watch?v={vid}",
                          "cid": "Online", "km": None, "premio": None, "salario": None, "tipos": [], "cron": [],
                          "publicado": data or None,
                          "texto_aviso": f"Fonte: vídeo do canal {dono} no YouTube.\nTítulo: {titulo}\nDescrição: {desc}"[:6000]})
    print(f"YouTube: {len(itens)} vídeos novos com cara de oportunidade")
    return itens
