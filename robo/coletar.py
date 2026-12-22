"""Robô do Mural de Oportunidades da Gibiteca Anexa.

Roda uma vez por dia no GitHub Actions:
1. Busca as oportunidades em cada fonte (fonte_*.py): PNCP (concursos, modalidade 3), Ministério da Cultura, IF Goiano, Prefeitura de Rio Verde, Funarte, jams do itch.io, hackathons do Devpost e jams da RUN.
2. Separa o que é novo e o que foi atualizado desde a última coleta.
3. Tira, por palavras-chave, o que não é oportunidade (ex.: contrato de gestão).
4. Se a IA estiver ligada, o Claude Haiku lê só o aviso de cada item novo, em lote.
5. Grava tudo em dados/itens.json, que o site lê.
"""
import json, os, re, sys, time
from comum import RAIZ, HOJE, sem_acento, cidade_km
import fonte_pncp, fonte_minc, fonte_ifgoiano, fonte_rioverde, fonte_funarte, fonte_itchio, fonte_devpost, fonte_run, fonte_fapeg, fonte_secultgo, fonte_dou

FONTES = [fonte_pncp, fonte_minc, fonte_ifgoiano, fonte_rioverde, fonte_funarte, fonte_itchio, fonte_devpost,
          fonte_run, fonte_fapeg, fonte_secultgo, fonte_dou]  # para incluir uma fonte: crie robo/fonte_x.py com NOME e coletar(conhecidos)
ARQ_ITENS = os.path.join(RAIZ, "dados", "itens.json")
ARQ_FORA = os.path.join(RAIZ, "dados", "fora-do-filtro.json")
ARQ_REGRAS = os.path.join(RAIZ, "robo", "regras.json")

USAR_IA = os.environ.get("USAR_IA", "nao").lower() in ("sim", "true", "1")
MAX_IA = int(os.environ.get("MAX_IA", "40"))  # teto de itens por rodada (protege os créditos)
# Onde ele mora: exigência de residência nestas cidades (ou em Goiás) não esconde o item.
CIDADES_DELE = ["rio verde", "santa helena de goias"]
UF_DELE = "GO"
# Sem IA, estas frases do aviso já indicam exigência de residência.
RESIDENCIA_FRASES = re.compile(r"moradores? de|residentes? (no|em|de|na)|reside[mn]? (no|em|na)|domicilio (no|em|na)|domiciliad|"
                               r"agentes? culturais? (de|do|da)|propostos por agentes|natural de|titulo de eleitor")


def fora_do_filtro(item, palavras):
    txt = sem_acento(item["texto_aviso"])
    for p in palavras:
        if sem_acento(p) in txt:
            return p
    return None


# ---------------- IA (Claude Haiku, em lote) ----------------
TIPOS = ["concurso", "hackathon", "game jam", "fomento", "contratação", "mostra ou feira", "SENAI"]
SISTEMA = (
    "Você lê o aviso de uma oportunidade pública (concurso, prêmio, edital) para o Mural de Oportunidades da "
    "Gibiteca Anexa: um desenvolvedor de jogos e software em Rio Verde-GO, instrutor do SENAI, com pós-graduação. "
    "Regras: use só o que o texto diz; dado ausente fica nulo. "
    f"Tipos possíveis: {', '.join(TIPOS)}; a lista pode ficar vazia se nenhum servir, não force um tipo. "
    "'concurso' para concurso público ou seleção para cargo público (professor, técnico etc.). "
    "'SENAI' só quando o SENAI aparece como parceiro, vaga ou público. "
    "Valor sempre em reais: se vier em outra moeda, converta por 1 US$ = R$ 5,50 (ou 1 € = R$ 6) e cite o valor "
    "original no resumo. "
    "Valor: o valor por projeto, vaga ou prêmio individual (o maior, se houver vários), nunca o total do edital. "
    "Dinheiro: 'prêmio' para premiação, 'salário' para bolsa ou remuneração mensal, 'sem remuneração' se não houver. "
    "Cronograma: só etapas com data escrita no texto, datas no formato AAAA-MM-DD; 'artigo' é o artigo da etapa "
    "(o, a, os, as). Interessa = true se tiver relação com jogos, software, aplicativos, tecnologia, inovação, "
    "gamificação, educação, SENAI, bolsas, contratação de serviços que ele possa prestar ou concurso para cargo em jogos digitais, design de games ou computação. "
    "Residência: 'municipio' se o texto exige que o participante more, tenha domicílio, sede ou atue num município; "
    "'estado' se exige isso num estado; 'regiao' se for numa região; 'nao' se não exige ou não diz. Tema local "
    "(fotos da cidade, trabalhos sobre o estado) não é exigência de residência. 'local_residencia' = o nome do lugar exigido, "
    "ou vazio. "
    f"Hoje é {HOJE:%Y-%m-%d}: se as inscrições já se encerraram, oportunidade = false. "
    "Oportunidade = true se o texto anuncia algo em que se pode inscrever, concorrer ou submeter (edital, prêmio, "
    "chamada, seleção, bolsa, jam, hackathon) aberto ou que vai abrir; false para notícia institucional, resultado, "
    "balanço, lei aprovada ou evento sem inscrição. Evento ou curso só para servidores ou alunos da própria "
    "instituição também é false, porque ele não pode participar. "
    "Local: a cidade da vaga, do campus ou da sede no formato Cidade-UF (ex.: Ituiutaba-MG); vazio se o texto não diz. "
    "Site: o endereço oficial onde se faz a inscrição ou se lê o edital completo, citado no texto; vazio se não houver. "
    "Num concurso, diga no resumo o cargo, a área, o número de vagas e a formação exigida. "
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
        "residencia": {"type": "string", "enum": ["nao", "municipio", "estado", "regiao"]},
        "local_residencia": {"type": "string"},
        "oportunidade": {"type": "boolean"},
        "local": {"type": "string"},
        "site": {"type": "string"},
    },
    "required": ["oportunidade", "titulo", "resumo", "tipos", "dinheiro", "valor", "cronograma", "interessa", "motivo",
                 "residencia", "local_residencia", "local", "site"],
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
    # no PNCP a primeira etapa é a data oficial e fica sempre; nas outras fontes as datas vêm só da IA
    oficial = item.get("cron_oficial", item.get("fonte") == "PNCP") and item["cron"]
    base = [item["cron"][0]] if oficial else []
    extra = [[e["etapa"], e["inicio"], e["fim"] if e["fim"] and DATA_OK.match(e["fim"]) else None, e["artigo"]]
             for e in ia["cronograma"] if (e["inicio"] or e["fim"]) and DATA_OK.match(e["inicio"] or e["fim"])]
    extra = [e for e in extra if not base or e[1] != base[0][1] or e[2] != base[0][2]]
    item["cron"] = sorted(base + extra, key=lambda e: e[1] or e[2] or "9999")
    item["oportunidade"] = ia["oportunidade"]
    item["residencia"] = ia["residencia"]
    item["local_residencia"] = ia["local_residencia"]
    if item.get("local_da_ia"):  # fontes sem cidade nem link próprio (DOU): a IA diz onde é e o site oficial
        cid, km = cidade_km(ia.get("local"))
        if cid:
            item["cid"], item["km"] = cid, km
        site = (ia.get("site") or "").strip().rstrip(".")
        if re.match(r"^(https?://)?(www\.)?[\w-]+(\.[\w-]+)+(/\S*)?$", site):
            item["url"] = site if site.startswith("http") else "https://" + site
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


def marcar_residencia(item):
    """Tag "exclusivo para residentes": o edital exige morar (ou atuar) em outro lugar que não as cidades dele."""
    tipo = item.get("residencia")
    if tipo is None:  # IA ainda não leu: usa as frases do aviso
        tipo = "municipio" if RESIDENCIA_FRASES.search(sem_acento(item["texto_aviso"])) else "nao"
    cid = sem_acento(item.get("cid", ""))
    uf = item.get("cid", "")[-2:]
    local = sem_acento(item.get("local_residencia") or "")
    dele = any(c in cid or c in local for c in CIDADES_DELE)
    if tipo in ("estado", "regiao") and (uf == UF_DELE or "goias" in local):
        dele = True
    item["exclusivo_residentes"] = tipo != "nao" and not dele


def main():
    regras = json.load(open(ARQ_REGRAS, encoding="utf-8"))
    antigos = {i["id"]: i for i in json.load(open(ARQ_ITENS, encoding="utf-8"))} if os.path.exists(ARQ_ITENS) else {}
    fora = json.load(open(ARQ_FORA, encoding="utf-8")) if os.path.exists(ARQ_FORA) else {}
    agora = HOJE.strftime("%Y-%m-%dT%H:%M")
    novos = atualizados = filtrados = 0
    seus = regras["excluir"]
    # palavra tirada das regras: o item volta ao mural com tudo que já tinha
    for k in [k for k, v in fora.items() if v.get("item") and not fora_do_filtro(v["item"], seus)]:
        antigos[k] = fora.pop(k)["item"]
        print(f"Voltou ao mural: {antigos[k]['t'][:70]}")
    # palavra nova nas regras: tira do mural os itens que já estavam lá
    for k in list(antigos):
        p = fora_do_filtro(antigos[k], seus)
        if p:
            it = antigos.pop(k)
            fora[k] = {"t": it["t"], "cid": it["cid"], "url": it["url"], "palavra": p, "em": agora, "item": it}
            filtrados += 1
    # registros sem item (só "já vi") com mais de 1 ano saem, para o arquivo não crescer sem fim
    limite = (HOJE.replace(year=HOJE.year - 1)).strftime("%Y-%m-%dT%H:%M")
    for k in [k for k, v in fora.items() if "item" not in v and v.get("em", "") < limite]:
        del fora[k]
    erros = []
    conhecidos = set(antigos) | set(fora)
    for fonte in FONTES:
        try:
            coletados = fonte.coletar(conhecidos)
        except Exception as e:  # uma fonte fora do ar não derruba as outras: o mural mantém os itens de ontem
            erros.append(f"{fonte.NOME} não respondeu nesta coleta; o mural mostra os itens dela da coleta anterior.")
            print(f"AVISO: {fonte.NOME}: {e}")
            continue
        for it in coletados:
            if it["id"] in fora:
                continue
            if it.get("so_registrar"):  # visto e descartado pela própria fonte: guarda só a referência
                fora[it["id"]] = {"t": it["t"], "cid": it["cid"], "url": it["url"], "palavra": it["so_registrar"], "em": agora}
                continue
            motivo = fora_do_filtro(it, seus)
            if motivo:
                fora[it["id"]] = {"t": it["t"], "cid": it["cid"], "url": it["url"], "palavra": motivo, "em": agora, "item": it}
                filtrados += 1
                continue
            velho = antigos.get(it["id"])
            if not velho:
                it["entrou"] = agora
                it["atualizado"] = agora
                it["upd"] = f"Item novo no mural (coleta de {HOJE:%d/%m/%Y})."
                antigos[it["id"]] = it
                novos += 1
            elif hasattr(fonte, "atualizar"):
                texto = fonte.atualizar(velho, it)
                if texto:
                    velho["atualizado"] = agora
                    velho["upd"] = texto
                    atualizados += 1
    print(f"Novos: {novos} | atualizados: {atualizados} | fora do filtro: {filtrados}")

    # itens lidos antes da pergunta sobre residência são lidos de novo uma vez
    pendentes = [i for i in antigos.values() if not i.get("ia") or "residencia" not in i]
    if pendentes and USAR_IA:
        if len(pendentes) > MAX_IA:
            print(f"IA: {len(pendentes)} itens sem classificação; esta rodada lê só {MAX_IA} (teto de segurança)")
        rodar_ia(sorted(pendentes, key=lambda i: i.get("entrou", ""), reverse=True)[:MAX_IA])
    elif pendentes:
        print(f"IA desligada: {len(pendentes)} itens aparecem com os dados brutos da fonte")

    # a IA disse que não é oportunidade com inscrição (ex.: notícia institucional): sai do mural
    for k in [k for k, v in antigos.items() if v.get("oportunidade") is False]:
        it = antigos.pop(k)
        fora[k] = {"t": it["t"], "cid": it["cid"], "url": it["url"], "palavra": "IA: não é oportunidade com inscrição", "em": agora, "item": it}
        filtrados += 1
    fonte_itchio.completar_datas(antigos.values())  # jams guardadas sem a data oficial de envio
    for i in antigos.values():
        completar_valor(i)
        marcar_residencia(i)
    lista = sorted(antigos.values(), key=lambda i: i.get("entrou", ""), reverse=True)
    os.makedirs(os.path.dirname(ARQ_ITENS), exist_ok=True)
    json.dump(lista, open(ARQ_ITENS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(fora, open(ARQ_FORA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    arq_coleta = os.path.join(RAIZ, "dados", "coleta.json")
    if len(erros) == len(FONTES) and os.path.exists(arq_coleta):  # nenhuma fonte respondeu: guarda a data da última coleta boa
        agora = json.load(open(arq_coleta)).get("coleta", agora)
    json.dump({"coleta": agora, "itens": len(lista), "fontes": [f.NOME for f in FONTES], **({"erro": " ".join(erros)} if erros else {})},
              open(arq_coleta, "w"), ensure_ascii=False)


if __name__ == "__main__":
    sys.exit(main())
