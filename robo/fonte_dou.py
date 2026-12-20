"""Fonte Diário Oficial da União (DOU), seção 3: concursos públicos da área de jogos.

Por que o INLABS: desde 25/11/2026 o site de busca do DOU (in.gov.br) redireciona tudo para a página da Imprensa
Nacional, então a busca não funciona para robôs. O INLABS (inlabs.in.gov.br) é o serviço oficial e gratuito da
Imprensa Nacional para baixar as edições completas em XML; pede só um cadastro (e-mail e senha), guardados nos
segredos do repositório INLABS_EMAIL e INLABS_SENHA. Exemplo oficial: github.com/Imprensa-Nacional/inlabs

Como funciona:
1. Baixa o XML da seção 3 (onde saem os editais de concurso) e da edição extra de cada dia ainda não lido.
   Na primeira vez lê os últimos DIAS_INICIO dias; depois, só os dias novos.
2. Fica com as matérias que falam de concurso público E de jogos (jogos digitais, design de games...).
3. Manda para a IA só um trecho do edital: o começo e as partes em volta das palavras de jogos e das inscrições.
   A IA tira cargo, vagas, salário, prazos, cidade e o site oficial de inscrição (que vira o link do item).
Os dias já lidos ficam em dados/dou-lidos.json.
"""
import io, json, os, re, zipfile, html
import urllib.request, urllib.parse, urllib.error, http.cookiejar
from datetime import timedelta
from comum import RAIZ, HOJE, UA, sem_acento, texto_limpo

NOME = "DOU"  # Diário Oficial da União
LOGIN = "https://inlabs.in.gov.br/logar.php"
BAIXAR = "https://inlabs.in.gov.br/index.php?p={d}&dl={d}-{s}.zip"
SECOES = ["DO3", "DO3E"]  # seção 3 e edição extra da seção 3
ARQ_LIDOS = os.path.join(RAIZ, "dados", "dou-lidos.json")
DIAS_INICIO = 45   # primeira leitura: o INLABS guarda os últimos 4 meses
DIAS_ATRAS = 10    # depois: confere os últimos 10 dias (pega edição atrasada ou dia que falhou)

CONCURSO = ["concurso publico", "concurso de provas"]
JOGOS = ["jogos digitais", "jogos eletronicos", "design de games", "design de jogos", "game design", "desenvolvimento de jogos",
         "programacao de jogos", "producao de jogos", "games"]
FORA = ["homologa", "resultado", "convocacao", "nomea", "prorroga"]  # no título: não é abertura de inscrição


def _abrir(opener, url, dados=None):
    req = urllib.request.Request(url, data=dados, headers={"User-Agent": UA,
                                 "Content-Type": "application/x-www-form-urlencoded", "origem": "736372697074"})
    with opener.open(req, timeout=180) as r:
        return r.status, r.read()


def entrar():
    email, senha = os.environ.get("INLABS_EMAIL"), os.environ.get("INLABS_SENHA")
    if not email or not senha:
        return None
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    _abrir(opener, LOGIN, urllib.parse.urlencode({"email": email, "password": senha}).encode())
    if not any(c.name == "inlabs_session_cookie" for c in jar):
        raise RuntimeError("INLABS recusou o login: confira os segredos INLABS_EMAIL e INLABS_SENHA")
    return opener


def materias(zip_bytes):
    """Cada XML do zip é uma matéria: devolve dicts com os atributos e o texto."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        for nome in z.namelist():
            if not nome.lower().endswith(".xml"):
                continue
            x = z.read(nome).decode("utf-8", "replace")
            x = re.sub(r"<!\[CDATA\[(.*?)\]\]>", lambda c: html.escape(c[1], quote=False) if "<" not in c[1] else c[1], x, flags=re.S)
            art = re.search(r"<article\b([^>]*)>", x)
            if not art:
                continue
            at = {k: html.unescape(v) for k, v in re.findall(r'(\w+)="([^"]*)"', art[1])}
            ident = re.search(r"(?is)<Identifica>(.*?)</Identifica>", x)
            texto = re.search(r"(?is)<Texto>(.*?)</Texto>", x)
            corpo = texto_limpo(html.unescape(texto[1])) if texto else ""
            yield {"id": at.get("idMateria") or at.get("id") or nome, "tipo": at.get("artType", ""),
                   "orgao": at.get("artCategory", ""), "data": at.get("pubDate", ""), "pdf": at.get("pdfPage", ""),
                   "titulo": texto_limpo(html.unescape(ident[1])) if ident else at.get("name", ""), "texto": corpo}


def interessa(m):
    t = sem_acento(m["texto"])
    if not any(p in t for p in CONCURSO):
        return False
    if any(p in sem_acento(m["titulo"]) for p in FORA):
        return False
    return any(re.search(r"\b" + p + r"\b", t) for p in JOGOS)


def trecho(m, limite=7000):
    """Começo do edital + janelas em volta das palavras de jogos e de inscrição (o edital inteiro é longo demais)."""
    t = m["texto"]
    st = sem_acento(t)
    janelas = [(0, 1800)]
    for palavras, n, lado in ((JOGOS, 3, 1200), (["inscric"], 2, 700), (["remunera", "vencimento"], 1, 500)):
        achou = 0
        for p in palavras:
            for a in re.finditer(r"\b" + p, st):
                janelas.append((max(0, a.start() - lado), a.end() + lado))
                achou += 1
                if achou >= n:
                    break
            if achou >= n:
                break
    janelas.sort()
    juntas = []
    for a, b in janelas:
        if juntas and a <= juntas[-1][1]:
            juntas[-1] = (juntas[-1][0], max(b, juntas[-1][1]))
        else:
            juntas.append((a, b))
    return "\n[...]\n".join(t[a:b] for a, b in juntas)[:limite]


def coletar(conhecidos):
    opener = entrar()
    if opener is None:
        print("DOU: sem cadastro no INLABS (segredos INLABS_EMAIL e INLABS_SENHA); fonte pulada")
        return []
    lidos = json.load(open(ARQ_LIDOS)) if os.path.exists(ARQ_LIDOS) else []
    dias = DIAS_INICIO if not lidos else DIAS_ATRAS
    datas = [(HOJE - timedelta(days=n)).strftime("%Y-%m-%d") for n in range(dias, -1, -1)]
    datas = [d for d in datas if d not in lidos and HOJE.strptime(d, "%Y-%m-%d").weekday() < 5]  # DOU sai em dia útil
    hoje = HOJE.strftime("%Y-%m-%d")
    itens, vistas, baixados = [], 0, 0
    for d in datas:
        achou_dia = falhou = False
        for s in SECOES:
            try:
                status, corpo = _abrir(opener, BAIXAR.format(d=d, s=s))
            except urllib.error.HTTPError as e:
                if e.code != 404:  # 404 = não houve edição
                    print(f"  DOU {d} {s}: {e}")
                    falhou = True
                continue
            except Exception as e:
                print(f"  DOU {d} {s}: {e}")
                falhou = True
                continue
            if not corpo.startswith(b"PK"):
                # sem zip e sem 404: sessão caiu ou edição sem arquivo; o dia fica para a próxima rodada
                # (feriado repete umas poucas consultas por 10 dias, sem custo)
                if s == "DO3":
                    falhou = True
                continue
            achou_dia = True
            baixados += 1
            for m in materias(corpo):
                vistas += 1
                ident = f"dou:{m['id']}"
                if ident in conhecidos or not interessa(m):
                    continue
                orgao = m["orgao"].split("/")[-1].strip() or m["orgao"]
                itens.append({"id": ident, "fonte": NOME, "orgao": orgao, "esfera": "federal",
                              "t": f"{m['titulo'][:90]} – {orgao}"[:140], "d": [m["texto"][:300]],
                              "url": m["pdf"] or "https://inlabs.in.gov.br/", "cid": "Nacional", "km": None,
                              "premio": None, "salario": None, "tipos": ["concurso"], "cron": [],
                              "publicado": (m["data"][6:10] + "-" + m["data"][3:5] + "-" + m["data"][:2]) if len(m["data"]) == 10 else d,
                              "local_da_ia": True,
                              "texto_aviso": f"Fonte: Diário Oficial da União, seção 3, {d}.\nÓrgão: {m['orgao']}\n"
                                             f"Tipo: {m['tipo']}\nTítulo: {m['titulo']}\nTrecho do edital:\n{trecho(m)}"})
        if not falhou and (achou_dia or d < hoje):
            lidos.append(d)  # o dia de hoje só conta como lido se a edição já saiu; dia com erro é tentado de novo
    json.dump(sorted(set(lidos))[-150:], open(ARQ_LIDOS, "w"))
    print(f"DOU: {len(datas)} dias, {baixados} arquivos, {vistas} matérias, {len(itens)} concursos de jogos novos")
    return itens
