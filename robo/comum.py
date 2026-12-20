"""Funções que todas as fontes do robô usam."""
import html, json, os, re, time, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = json.load(open(os.path.join(RAIZ, "robo", "distancias.json")))
BRT = timezone(timedelta(hours=-3))
HOJE = datetime.now(BRT)
UA = "Mozilla/5.0 (compatible; mural-oportunidades/1.0; +https://gibiteca-anexa.github.io/mural-oportunidades/)"

# O GitHub tenta IPv6 primeiro e o gov.br não responde por IPv6: força IPv4.
import socket
_getaddrinfo = socket.getaddrinfo
socket.getaddrinfo = lambda host, *a, **k: [r for r in _getaddrinfo(host, *a, **k) if r[0] == socket.AF_INET] or _getaddrinfo(host, *a, **k)


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


def baixar(url, tentativas=4, aceitar="*/*", nome="fonte"):
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": aceitar})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # sites públicos às vezes caem; espera e tenta de novo
            print(f"  aviso ({nome}): {e} (tentativa {n + 1})")
            time.sleep(15 * (n + 1))
    raise RuntimeError(f"{nome} não respondeu: {url}")


def pegar_json(url, nome="fonte", tentativas=5):
    corpo = baixar(url, tentativas, "application/json", nome)
    return json.loads(corpo) if corpo.strip() else {}


def pegar_html(url, nome="fonte", tentativas=4):
    return baixar(url, tentativas, "text/html", nome).decode("utf-8", "replace")


def texto_limpo(trecho):
    """HTML -> texto simples, com quebras de parágrafo."""
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", trecho)
    t = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def data_br(s):
    """'07/12/2026' -> '2026-12-07'"""
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", s or "")
    return f"{m[3]}-{m[2]}-{m[1]}" if m else None


def texto_pdf(url, nome="fonte", limite=8000):
    """Primeiras páginas de um PDF como texto (para a IA ler o edital). Vazio se não der."""
    try:
        import io
        from pypdf import PdfReader
        leitor = PdfReader(io.BytesIO(baixar(url, 2, "application/pdf", nome)))
        partes = []
        for pg in leitor.pages[:6]:
            partes.append(pg.extract_text() or "")
            if sum(map(len, partes)) > limite:
                break
        return re.sub(r"\s+\n", "\n", "\n".join(partes))[:limite]
    except Exception as e:
        print(f"  aviso ({nome}): não li o PDF {url} ({e})")
        return ""


def ler_rss(xml):
    """[{titulo, link, data (AAAA-MM-DD), texto, categorias}] de um feed RSS do WordPress."""
    from email.utils import parsedate_to_datetime
    saida = []
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        def campo(tag):
            m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", it, re.S)
            return re.sub(r"^<!\[CDATA\[|\]\]>$", "", m[1].strip()) if m else ""
        try:
            data = parsedate_to_datetime(campo("pubDate")).astimezone(BRT).strftime("%Y-%m-%d")
        except Exception:
            data = None
        saida.append({"titulo": texto_limpo(campo("title")), "link": campo("link"), "data": data,
                      "texto": texto_limpo(campo("content:encoded") or campo("description")),
                      "categorias": re.findall(r"<category><!\[CDATA\[(.*?)\]\]>", it)})
    return saida


_MUNICIPIOS = None


def cidade_km(local):
    """'Ituiutaba-MG' (ou 'Ituiutaba/MG', 'Ituiutaba (MG)') -> ('Ituiutaba-MG', km de Rio Verde). Usa a lista do IBGE."""
    global _MUNICIPIOS
    m = re.match(r"\s*(.+?)\s*[-/(,]\s*([A-Za-z]{2})\)?\s*$", local or "")
    if not m:
        return None, None
    if _MUNICIPIOS is None:
        try:
            lista = pegar_json("https://servicodados.ibge.gov.br/api/v1/localidades/municipios", "IBGE", 2)
            _MUNICIPIOS = {}
            for x in lista:
                uf = ((x.get("microrregiao") or {}).get("mesorregiao") or {}).get("UF") or \
                     ((x.get("regiao-imediata") or {}).get("regiao-intermediaria") or {}).get("UF") or {}
                _MUNICIPIOS[(sem_acento(x["nome"]), (uf.get("sigla") or "").upper())] = str(x["id"])
        except Exception as e:
            print(f"  aviso (IBGE): {e}")
            _MUNICIPIOS = {}
    nome, uf = m[1].strip(), m[2].upper()
    ibge = _MUNICIPIOS.get((sem_acento(nome), uf))
    return f"{nome}-{uf}", DIST.get(ibge) if ibge else None
