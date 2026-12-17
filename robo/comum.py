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
