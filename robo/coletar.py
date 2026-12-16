"""Robô do Mural de Oportunidades da Gibiteca Anexa.

Roda uma vez por dia no GitHub Actions:
1. Busca no PNCP os concursos (modalidade 3) com envio de propostas aberto.
2. Separa o que é novo e o que foi atualizado desde a última coleta.
3. Tira, por palavras-chave, o que não é oportunidade (ex.: contrato de gestão).
4. Se a IA estiver ligada, o Claude Haiku lê só o aviso de cada item novo, em lote.
5. Grava tudo em dados/itens.json, que o site lê.
"""
import json, os, re, sys, time, urllib.request, urllib.parse, unicodedata
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ_ITENS = os.path.join(RAIZ, "dados", "itens.json")
ARQ_FORA = os.path.join(RAIZ, "dados", "fora-do-filtro.json")
ARQ_REGRAS = os.path.join(RAIZ, "robo", "regras.json")
DIST = json.load(open(os.path.join(RAIZ, "robo", "distancias.json")))
BRT = timezone(timedelta(hours=-3))
HOJE = datetime.now(BRT)
API = "https://pncp.gov.br/api/consulta/v1/contratacoes/proposta"

USAR_IA = os.environ.get("USAR_IA", "nao").lower() in ("sim", "true", "1")
MAX_IA = int(os.environ.get("MAX_IA", "40"))  # teto de itens por rodada (protege os créditos)


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


def pegar(url, tentativas=4):
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "mural-oportunidades/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                corpo = r.read()
                return json.loads(corpo) if corpo.strip() else {}
        except Exception as e:  # a API do PNCP às vezes cai; espera e tenta de novo
            print(f"  aviso: {e} (tentativa {n + 1})")
            time.sleep(5 * (n + 1))
    raise RuntimeError(f"PNCP não respondeu: {url}")


def coletar_pncp():
    fim = (HOJE + timedelta(days=730)).strftime("%Y%m%d")
    itens, pagina = [], 1
    while True:
        q = urllib.parse.urlencode({"dataFinal": fim, "codigoModalidadeContratacao": 3, "pagina": pagina, "tamanhoPagina": 50})
        d = pegar(f"{API}?{q}")
        lote = d.get("data") or []
        itens += lote
        print(f"PNCP página {pagina}: {len(lote)} itens (total informado {d.get('totalRegistros')})")
        if not lote or pagina >= (d.get("totalPaginas") or 1):
            break
        pagina += 1
    return itens


def dia(s):
    return s[:10] if s else None


def montar(c):
    """Transforma o cadastro do PNCP num item do mural (sem IA)."""
    org = c.get("orgaoEntidade") or {}
    uni = c.get("unidadeOrgao") or {}
    cid = f"{uni.get('municipioNome', '')}-{uni.get('ufSigla', '')}".strip("-") or "Sem cidade"
    ibge = str(uni.get("codigoIbge") or "")
    cnpj, ano, seq = org.get("cnpj", ""), c.get("anoCompra"), c.get("sequencialCompra")
    objeto = (c.get("objetoCompra") or "").strip()
    compl = (c.get("informacaoComplementar") or "").strip()
    v = c.get("valorTotalEstimado") or 0
    total = f"Valor total estimado no PNCP: R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if v > 1 else ""
    return {
        "id": c["numeroControlePNCP"],
        "fonte": "PNCP",
        "orgao": org.get("razaoSocial", ""),
        "esfera": {"F": "federal", "E": "estadual", "M": "municipal", "D": "distrital"}.get(org.get("esferaId"), ""),
        "t": objeto[:140] + ("…" if len(objeto) > 140 else ""),
        "d": [x for x in (objeto if len(objeto) > 140 else "", compl, total) if x] or [objeto],
        "url": f"https://pncp.gov.br/app/editais/{cnpj}/{ano}/{seq}",
        "link_origem": c.get("linkSistemaOrigem"),
        "cid": cid,
        "km": DIST.get(ibge),
        "valor_total": c.get("valorTotalEstimado"),
        "premio": None, "salario": None, "tipos": [],
        "cron": [["envio das propostas", dia(c.get("dataAberturaProposta")), dia(c.get("dataEncerramentoProposta")), "o"]],
        "publicado": dia(c.get("dataPublicacaoPncp")),
        "pncp_atualizado": c.get("dataAtualizacaoGlobal") or c.get("dataAtualizacao"),
        "texto_aviso": f"Órgão: {org.get('razaoSocial', '')} ({cid}).\nObjeto: {objeto}\nInformações complementares: {compl}"[:6000],
    }


def fora_do_filtro(item, palavras):
    txt = sem_acento(item["texto_aviso"])
    for p in palavras:
        if sem_acento(p) in txt:
            return p
    return None


def motivos_de_descarte():
    """Motivos que ele digitou no mural e confirmou no GitHub: cada anotação aberta com título
    "Descarte: ..." vira palavras de exclusão (separadas por vírgula). Fechar a anotação desfaz."""
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repo or not token:
        return []
    palavras, pagina = [], 1
    while True:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{repo}/issues?state=open&per_page=100&page={pagina}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            lote = json.loads(r.read())
        for i in lote:
            t = i.get("title", "")
            if "pull_request" not in i and sem_acento(t).startswith("descarte:"):
                palavras += [p.strip(" .\"'") for p in re.split(r"[,;\n]", t.split(":", 1)[1]) if len(p.strip()) >= 4]
        if len(lote) < 100:
            break
        pagina += 1
    print(f"Motivos de descarte ativos: {palavras or 'nenhum'}")
    return palavras


# ---------------- IA (Claude Haiku, em lote) ----------------
TIPOS = ["hackathon", "game jam", "fomento", "contratação", "mostra ou feira", "SENAI"]
SISTEMA = (
    "Você lê o aviso de uma oportunidade pública (concurso, prêmio, edital) para o Mural de Oportunidades da "
    "Gibiteca Anexa: um desenvolvedor de jogos e software em Rio Verde-GO, instrutor do SENAI, com pós-graduação. "
    "Regras: use só o que o texto diz; dado ausente fica nulo. "
    f"Tipos possíveis: {', '.join(TIPOS)}; a lista pode ficar vazia se nenhum servir, não force um tipo. "
    "'SENAI' só quando o SENAI aparece como parceiro, vaga ou público. "
    "Valor: o valor por projeto, vaga ou prêmio individual (o maior, se houver vários), nunca o total do edital. "
    "Dinheiro: 'prêmio' para premiação, 'salário' para bolsa ou remuneração mensal, 'sem remuneração' se não houver. "
    "Cronograma: só etapas com data escrita no texto, datas no formato AAAA-MM-DD; 'artigo' é o artigo da etapa "
    "(o, a, os, as). Interessa = true se tiver relação com jogos, software, aplicativos, tecnologia, inovação, "
    "gamificação, educação, SENAI, bolsas ou contratação de serviços que ele possa prestar. "
    "Título curto e claro em até 90 caracteres. Resumo em até 300 caracteres, em português simples."
)
SCHEMA = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string"},
        "resumo": {"type": "string"},
        "tipos": {"type": "array", "items": {"type": "string", "enum": TIPOS}},
        "dinheiro": {"type": "string", "enum": ["prêmio", "salário", "sem remuneração"]},
        "valor": {"type": ["integer", "null"]},
        "cronograma": {"type": "array", "items": {"type": "object", "properties": {
            "etapa": {"type": "string"}, "inicio": {"type": ["string", "null"]}, "fim": {"type": ["string", "null"]},
            "artigo": {"type": "string", "enum": ["o", "a", "os", "as"]}},
            "required": ["etapa", "inicio", "fim", "artigo"], "additionalProperties": False}},
        "interessa": {"type": "boolean"},
        "motivo": {"type": "string"},
    },
    "required": ["titulo", "resumo", "tipos", "dinheiro", "valor", "cronograma", "interessa", "motivo"],
    "additionalProperties": False,
}
DATA_OK = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def aplicar_ia(item, ia):
    item["t"] = ia["titulo"] or item["t"]
    total = [x for x in item["d"] if x.startswith("Valor total")]
    item["d"] = [ia["resumo"], ("Por que interessa: " if ia["interessa"] else "Fora do perfil: ") + ia["motivo"]] + total
    item["tipos"] = ia["tipos"]
    if ia["dinheiro"] == "prêmio":
        item["premio"] = ia["valor"]
    elif ia["dinheiro"] == "salário":
        item["salario"] = ia["valor"]
    item["interessa"] = ia["interessa"]
    base = item["cron"][0]  # as datas de envio do PNCP são as oficiais e ficam sempre
    extra = [[e["etapa"], e["inicio"], e["fim"] if e["fim"] and DATA_OK.match(e["fim"]) else None, e["artigo"]]
             for e in ia["cronograma"] if e["inicio"] and DATA_OK.match(e["inicio"])]
    extra = [e for e in extra if e[1] != base[1] or e[2] != base[2]]
    item["cron"] = sorted([base] + extra, key=lambda e: e[1] or "9999")
    item["ia"] = "claude-haiku-5-5"


def rodar_ia(pendentes):
    import anthropic
    client = anthropic.Anthropic()
    reqs = [{"custom_id": re.sub(r"[^a-zA-Z0-9_-]", "_", it["id"])[:64], "params": {
        "model": "claude-haiku-5-5", "max_tokens": 1500,
        "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        "system": SISTEMA, "messages": [{"role": "user", "content": it["texto_aviso"]}]}} for it in pendentes]
    por_id = {r["custom_id"]: it for r, it in zip(reqs, pendentes)}
    lote = client.messages.batches.create(requests=reqs)
    print(f"IA: lote {lote.id} com {len(reqs)} itens enviado")
    limite = time.time() + 25 * 60
    while lote.processing_status != "ended" and time.time() < limite:
        time.sleep(20)
        lote = client.messages.batches.retrieve(lote.id)
    if lote.processing_status != "ended":
        print("IA: o lote não terminou em 25 minutos; os itens ficam para a próxima rodada")
        client.messages.batches.cancel(lote.id)
        return
    ent = sai = ok = 0
    for r in client.messages.batches.results(lote.id):
        if r.result.type != "succeeded":
            print(f"IA: {r.custom_id} falhou ({r.result.type})")
            continue
        m = r.result.message
        ent += m.usage.input_tokens
        sai += m.usage.output_tokens
        try:
            aplicar_ia(por_id[r.custom_id], json.loads(next(b.text for b in m.content if b.type == "text")))
            ok += 1
        except Exception as e:
            print(f"IA: {r.custom_id} resposta inválida ({e})")
    custo = (ent / 1e6 * 0.10 + sai / 1e6 * 0.50) / 2  # lote = metade do preço
    print(f"IA: {ok} itens classificados; tokens entrada {ent}, saída {sai}; custo aprox. US$ {custo:.4f}")


def completar_valor(item):
    """Se o aviso não traz o valor por projeto, usa o valor total do PNCP (o texto do item avisa que é o total)."""
    if not item.get("premio") and not item.get("salario") and (item.get("valor_total") or 0) > 1:
        item["premio"] = int(round(item["valor_total"]))
        item["valor_e_total"] = True


def main():
    regras = json.load(open(ARQ_REGRAS, encoding="utf-8"))
    antigos = {i["id"]: i for i in json.load(open(ARQ_ITENS, encoding="utf-8"))} if os.path.exists(ARQ_ITENS) else {}
    fora = json.load(open(ARQ_FORA, encoding="utf-8")) if os.path.exists(ARQ_FORA) else {}
    agora = HOJE.strftime("%Y-%m-%dT%H:%M")
    novos = atualizados = filtrados = 0
    seus = motivos_de_descarte()
    # motivo desfeito (anotação fechada): o item volta ao mural com tudo que já tinha
    for k in [k for k, v in fora.items() if v.get("item") and not fora_do_filtro(v["item"], seus)]:
        antigos[k] = fora.pop(k)["item"]
        print(f"Voltou ao mural: {antigos[k]['t'][:70]}")
    # motivo novo: tira do mural os itens que já estavam lá
    for k in list(antigos):
        p = fora_do_filtro(antigos[k], seus)
        if p:
            it = antigos.pop(k)
            fora[k] = {"t": it["t"], "cid": it["cid"], "url": it["url"], "palavra": p, "origem": "seu descarte", "em": agora, "item": it}
            filtrados += 1
    for c in coletar_pncp():
        it = montar(c)
        if it["id"] in fora:
            continue
        motivo = fora_do_filtro(it, regras["excluir"] + seus)
        if motivo:
            fora[it["id"]] = {"t": it["t"], "cid": it["cid"], "url": it["url"], "palavra": motivo, "em": agora}
            if motivo in seus:
                fora[it["id"]].update(origem="seu descarte", item=it)
            filtrados += 1
            continue
        velho = antigos.get(it["id"])
        if not velho:
            it["entrou"] = agora
            it["atualizado"] = agora
            it["upd"] = f"Item novo no mural (coleta de {HOJE:%d/%m/%Y})."
            antigos[it["id"]] = it
            novos += 1
        elif it["pncp_atualizado"] and it["pncp_atualizado"] != velho.get("pncp_atualizado"):
            velho["pncp_atualizado"] = it["pncp_atualizado"]
            velho["cron"][0][1:3] = it["cron"][0][1:3]  # datas oficiais podem ter mudado
            velho["atualizado"] = agora
            velho["upd"] = f"O PNCP registra uma atualização em {it['pncp_atualizado'][8:10]}/{it['pncp_atualizado'][5:7]}/{it['pncp_atualizado'][:4]} (o que mudou ainda não foi lido)."
            atualizados += 1
    print(f"Novos: {novos} | atualizados: {atualizados} | fora do filtro: {filtrados}")

    pendentes = [i for i in antigos.values() if not i.get("ia")]
    if pendentes and USAR_IA:
        if len(pendentes) > MAX_IA:
            print(f"IA: {len(pendentes)} itens sem classificação; esta rodada lê só {MAX_IA} (teto de segurança)")
        rodar_ia(sorted(pendentes, key=lambda i: i.get("entrou", ""), reverse=True)[:MAX_IA])
    elif pendentes:
        print(f"IA desligada: {len(pendentes)} itens aparecem com os dados brutos do PNCP")

    for i in antigos.values():
        completar_valor(i)
    lista = sorted(antigos.values(), key=lambda i: i.get("entrou", ""), reverse=True)
    os.makedirs(os.path.dirname(ARQ_ITENS), exist_ok=True)
    json.dump(lista, open(ARQ_ITENS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(fora, open(ARQ_FORA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"coleta": agora, "itens": len(lista)}, open(os.path.join(RAIZ, "dados", "coleta.json"), "w"))


if __name__ == "__main__":
    sys.exit(main())
