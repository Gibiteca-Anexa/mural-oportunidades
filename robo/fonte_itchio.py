"""Fonte itch.io: jams futuras e em andamento (leitura da página; respeita o robots.txt do itch.io).

Cada jam nova é aberta uma vez. Entra no mural se:
- fala de prêmio em dinheiro (US$, R$, cash prize, prêmio...), mesmo que baixo; ou
- é de um organizador da lista ORGANIZADORES (jams brasileiras pequenas, youtubers); ou
- a descrição está em português.
As outras ficam só registradas em fora-do-filtro (sem o texto) para não serem abertas de novo.
"""
import re, time
from comum import pegar_html, sem_acento, texto_limpo

NOME = "itch.io"
LISTAS = ["https://itch.io/jams/upcoming", "https://itch.io/jams/in-progress"]
MAX_PAGINAS = 6        # 50 jams por página
LIMITE_SEG = 10 * 60   # tempo máximo abrindo jams por rodada
MAX_ABERTAS = 30       # jams novas abertas por rodada (o resto fica para amanhã); o itch.io limita o ritmo
# perfis no itch.io de quem organiza jams que interessam (ex.: "https://fulano.itch.io"). Edite à vontade.
ORGANIZADORES = ["https://socketlab.itch.io"]  # André Young (confirmado por ele em 18/12/2026)
# só prêmio em dinheiro: valor com moeda, "cash prize", "prize pool" ou "prêmio em dinheiro"; "prizes" sozinho não conta
PREMIO = re.compile(r"(us\s?\$|r\$|usd|€|£)\s?\d|\$\s?\d|\d\s?(usd|dolares|reais)\b|cash prize|prize pool|"
                    r"premio em dinheiro|premiacao em dinheiro|premios em dinheiro", re.I)
PORTUGUES = re.compile(r"\b(voce|inscricoes|jogos|regras|tema sera|prazo|equipes|premiacao|participantes)\b")


def ler_lista(h):
    """[(caminho, título, organizador)]"""
    saida = []
    for bloco in h.split('<div class="jam">')[1:]:
        a = re.search(r'<h3[^>]*><a href="(/jam/[^"]+)">(.*?)</a>', bloco, re.S)
        host = re.search(r'Hosted by <a href="([^"]+)"', bloco)
        if a:
            saida.append((a[1], texto_limpo(a[2]), host[1].rstrip("/") if host else ""))
    return saida


def coletar(conhecidos):
    vistas, novas = {}, []
    for lista in LISTAS:
        for p in range(1, MAX_PAGINAS + 1):
            jams = ler_lista(pegar_html(f"{lista}?page={p}", NOME))
            for j in jams:
                vistas.setdefault(j[0], j)
            if len(jams) < 50:
                break
            time.sleep(1)
    org = [o.rstrip("/") for o in ORGANIZADORES]
    inicio, falhas = time.time(), 0  # o itch.io às vezes bloqueia (429) por horas: desiste cedo e deixa o resto para amanhã
    # jams dos organizadores da lista vêm primeiro, para não ficarem fora do limite de MAX_ABERTAS
    for caminho, titulo, host in sorted(vistas.values(), key=lambda j: j[2] not in org):
        ident = "itch:" + caminho.split("/jam/")[-1]
        if ident in conhecidos:
            continue
        if len(novas) >= MAX_ABERTAS or falhas >= 3 or time.time() - inicio > LIMITE_SEG:
            break
        time.sleep(6)  # ritmo baixo: o itch.io responde 429 quando o robô vai rápido
        try:
            h = pegar_html("https://itch.io" + caminho, NOME, tentativas=2)
        except RuntimeError:
            falhas += 1
            continue
        falhas = 0
        ini = h.find('class="jam_content')
        texto = texto_limpo(h[ini:ini + 30000]) if ini > 0 else ""
        datas = re.findall(r'class="date_format" title="(\d{4}-\d{2}-\d{2})', h)
        st = sem_acento(titulo + " " + texto)
        motivo = ("organizador da lista" if host in org else "prêmio" if PREMIO.search(st)
                  else "em português" if len(PORTUGUES.findall(st)) >= 3 else None)
        url = "https://itch.io" + caminho
        it = {"id": ident, "fonte": NOME, "orgao": host.replace("https://", ""), "esfera": "", "t": titulo[:140],
              "d": [texto[:300]], "url": url, "cid": "Online", "km": None,
              "premio": None, "salario": None, "tipos": ["game jam"],
              "cron": [["envio dos jogos", datas[0], datas[1] if len(datas) > 1 else None, "o"]] if datas else [],
              "cron_oficial": bool(datas), "publicado": None,
              "texto_aviso": f"Fonte: itch.io, game jam organizada por {host}.\nTítulo: {titulo}\n"
                             f"Envio dos jogos: {datas[:2]}\nTexto: {texto}"[:6000]}
        if not motivo:
            it = {"id": ident, "t": titulo, "cid": "Online", "url": url,
                  "so_registrar": "itch.io: sem prêmio, sem organizador da lista e não está em português"}
        novas.append(it)
    print(f"itch.io: {len(vistas)} jams listadas, {len(novas)} abertas, "
          f"{sum(1 for i in novas if 'so_registrar' not in i)} vão ao mural")
    return novas
