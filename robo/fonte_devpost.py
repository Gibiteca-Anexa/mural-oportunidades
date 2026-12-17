"""Fonte Devpost: hackathons com tema "Gaming" e prêmio em dinheiro (API pública do Devpost)."""
import re
from datetime import datetime
from comum import pegar_json, texto_limpo

NOME = "Devpost"
API = "https://devpost.com/api/hackathons?themes[]=Gaming&status[]=open&status[]=upcoming&page={}"


def datas(periodo):
    """'Nov 17, 2026 - Jan 12, 2027' ou 'Jan 08 - 10, 2027' -> ('2026-11-17', '2027-01-12')"""
    try:
        a, b = [x.strip() for x in periodo.split(" - ")]
        ano_b = re.search(r"\d{4}", b)[0]
        if not re.match(r"[A-Za-z]", b):
            b = a.split()[0] + " " + b          # '10, 2027' -> 'Jan 10, 2027'
        if not re.search(r"\d{4}", a):
            a = f"{a}, {ano_b}"
        f = lambda s: datetime.strptime(s.replace(",", ""), "%b %d %Y").strftime("%Y-%m-%d")
        return f(a), f(b)
    except Exception:
        return None, None


def coletar(conhecidos):
    itens, vistos = [], 0
    for p in range(1, 6):
        lote = pegar_json(API.format(p), NOME).get("hackathons") or []
        vistos += len(lote)
        for h in lote:
            ident = f"devpost:{h['id']}"
            if ident in conhecidos:
                continue
            premio = texto_limpo(h.get("prize_amount") or "")
            if not (h.get("prizes_counts") or {}).get("cash") or h.get("invite_only"):
                itens.append({"id": ident, "t": h["title"], "cid": "Online", "url": h["url"],
                              "so_registrar": "Devpost: sem prêmio em dinheiro ou só para convidados"})
                continue
            local = (h.get("displayed_location") or {}).get("location", "")
            ini, fim = datas(h.get("submission_period_dates", ""))
            temas = ", ".join(t["name"] for t in h.get("themes", []))
            resumo = f"Hackathon de {h.get('organization_name', '')}. Prêmios: {premio} (dólares). Temas: {temas}. Local: {local}."
            itens.append({"id": ident, "fonte": NOME, "orgao": h.get("organization_name", ""), "esfera": "",
                          "t": h["title"][:140], "d": [resumo], "url": h["url"],
                          "cid": "Online" if local == "Online" else local, "km": None,
                          "premio": None, "salario": None, "tipos": ["hackathon"],
                          "cron": [["envio dos projetos", ini, fim, "o"]] if ini else [], "cron_oficial": bool(ini),
                          "publicado": None,
                          "texto_aviso": f"Fonte: Devpost (plataforma de hackathons).\nTítulo: {h['title']}\n{resumo}\n"
                                         f"Envio dos projetos: {h.get('submission_period_dates')}\n"
                                         f"Inscritos: {h.get('registrations_count')}"})
        if len(lote) < 9:
            break
    print(f"Devpost: {vistos} hackathons de jogos abertos ou futuros, {sum(1 for i in itens if 'so_registrar' not in i)} novos com prêmio")
    return itens
