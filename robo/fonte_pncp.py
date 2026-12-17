"""Fonte PNCP: API oficial de dados abertos, só a modalidade Concurso (3)."""
import urllib.parse
from datetime import timedelta
from comum import DIST, HOJE, pegar_json

NOME = "PNCP"
API = "https://pncp.gov.br/api/consulta/v1/contratacoes/proposta"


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
        "fonte": NOME,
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
        # a primeira etapa vem do PNCP e é a oficial: a IA não a substitui
        "cron": [["envio das propostas", dia(c.get("dataAberturaProposta")), dia(c.get("dataEncerramentoProposta")), "o"]],
        "cron_oficial": True,
        "publicado": dia(c.get("dataPublicacaoPncp")),
        "pncp_atualizado": c.get("dataAtualizacaoGlobal") or c.get("dataAtualizacao"),
        "texto_aviso": f"Órgão: {org.get('razaoSocial', '')} ({cid}).\nObjeto: {objeto}\nInformações complementares: {compl}"[:6000],
    }


def coletar(conhecidos):
    fim = (HOJE + timedelta(days=730)).strftime("%Y%m%d")
    itens, pagina = [], 1
    while True:
        q = urllib.parse.urlencode({"dataFinal": fim, "codigoModalidadeContratacao": 3, "pagina": pagina, "tamanhoPagina": 50})
        d = pegar_json(f"{API}?{q}", NOME)
        lote = d.get("data") or []
        itens += [montar(c) for c in lote]
        print(f"PNCP página {pagina}: {len(lote)} itens (total informado {d.get('totalRegistros')})")
        if not lote or pagina >= (d.get("totalPaginas") or 1):
            break
        pagina += 1
    return itens


def atualizar(velho, novo):
    """O PNCP avisa quando o cadastro muda: atualiza as datas oficiais. Devolve o texto da atualização ou None."""
    v = novo.get("pncp_atualizado")
    if not v or v == velho.get("pncp_atualizado"):
        return None
    velho["pncp_atualizado"] = v
    velho["cron"][0][1:3] = novo["cron"][0][1:3]  # datas oficiais podem ter mudado
    return f"O PNCP registra uma atualização em {v[8:10]}/{v[5:7]}/{v[:4]} (o que mudou ainda não foi lido)."
