"""Fonte IF Goiano: portal de eventos (leitura da página). Só eventos com inscrição em andamento, campus por campus."""
import re
from comum import DIST, data_br, pegar_html, texto_limpo

NOME = "IF Goiano"
SITE = "https://eventos.ifgoiano.edu.br"
# campus -> (cidade, código IBGE para a distância até Rio Verde)
CAMPI = {
    "REITORIA": ("Goiânia", "5208707"), "CMPRV": ("Rio Verde", "5218805"), "CMPURT": ("Urutaí", "5221809"),
    "CMPTRI": ("Trindade", "5221403"), "CMPPOS": ("Posse", "5218300"), "CMPMHOS": ("Morrinhos", "5213806"),
    "CMPIPR": ("Iporá", "5210208"), "CMPCRIS": ("Cristalina", "5206206"), "CMPCE": ("Ceres", "5205406"),
    "CMPCBE": ("Campos Belos", "5204904"), "CMPIPA": ("Ipameri", "5210000"), "CMPHID": ("Hidrolândia", "5209705"),
    "CMPACAT": ("Catalão", "5205109"), "CMPCAT": ("Catalão", "5205109"), "CMPPGT": ("Porangatu", "5218003"),
}


def ler_listagem(h):
    """[(caminho, título, início, fim)] dos cartões de evento."""
    saida = []
    for m in re.finditer(r'<a href="(/[^"]*)">\s*<div class="evento">(.*?)</a>', h, re.S):
        tit = re.search(r"<h5>(.*?)</h5>", m[2], re.S)
        datas = re.findall(r"\d{2}/\d{2}/\d{4}", m[2])
        saida.append((m[1].rstrip("/"), texto_limpo(tit[1]) if tit else m[1],
                      data_br(datas[0]) if datas else None, data_br(datas[1]) if len(datas) > 1 else None))
    return saida


def coletar(conhecidos):
    itens, vistos = [], 0
    for sigla, (cidade, ibge) in CAMPI.items():
        if sigla == "CMPACAT":  # Catalão aparece duas vezes no portal; a outra sigla já cobre
            continue
        for pag in range(1, 4):
            lista = ler_listagem(pegar_html(f"{SITE}/eventos/?campus={sigla}&status=andamento&busca=&page={pag}", NOME))
            vistos += len(lista)
            for caminho, titulo, ini, fim in lista:
                ident = "ifgoiano:" + caminho.strip("/")
                if ident in conhecidos or any(i["id"] == ident for i in itens):
                    continue
                url = SITE + caminho + "/"
                h = pegar_html(url, NOME)
                t = re.search(r"<title>(.*?)</title>", h, re.S)
                corpo = texto_limpo(h)
                corpo = corpo[corpo.find("APRESENTAÇÃO"):] if "APRESENTAÇÃO" in corpo else corpo
                titulo = texto_limpo(t[1]) if t else titulo
                itens.append({
                    "id": ident, "fonte": NOME, "orgao": f"IF Goiano ({'Reitoria' if sigla == 'REITORIA' else 'Campus ' + cidade})",
                    "esfera": "federal", "t": titulo[:140], "d": [corpo[:300]], "url": url,
                    "cid": f"{cidade}-GO", "km": DIST.get(ibge),
                    "premio": None, "salario": None, "tipos": [],
                    "cron": [["inscrições", ini, fim, "as"]] if ini or fim else [], "cron_oficial": bool(ini or fim),
                    "publicado": ini,
                    "texto_aviso": f"Fonte: portal de eventos do IF Goiano, {cidade}-GO.\nTítulo: {titulo}\n"
                                   f"Inscrições: {ini} a {fim}\nTexto: {corpo}"[:6000],
                })
            if len(lista) < 20:
                break
    print(f"IF Goiano: {vistos} eventos com inscrição em andamento, {len(itens)} novos")
    return itens
