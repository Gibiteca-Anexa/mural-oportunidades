"""Teste do planejamento: o Claude Haiku 5.5 classifica os 8 itens reais do protótipo
e o resultado é comparado com a classificação feita à mão."""
import json, os, sys
import anthropic

TIPOS = ["hackathon", "game jam", "fomento", "contratação", "mostra ou feira", "SENAI"]
SISTEMA = (
    "Você classifica oportunidades (editais, prêmios, eventos) para o Mural de Oportunidades "
    "da Gibiteca Anexa: um desenvolvedor de jogos e software em Rio Verde-GO, instrutor do SENAI. "
    f"Tipos possíveis: {', '.join(TIPOS)}. 'SENAI' só quando o SENAI aparece como parceiro ou vaga. "
    "Use só o que o texto diz; se um dado não aparece, deixe nulo. Resumo em até 200 caracteres."
)
SCHEMA = {
    "type": "object",
    "properties": {
        "tipos": {"type": "array", "items": {"type": "string", "enum": TIPOS}},
        "dinheiro": {"type": "string", "enum": ["prêmio", "salário", "sem remuneração"]},
        "valor": {"type": ["integer", "null"]},
        "cidade_uf": {"type": ["string", "null"]},
        "online": {"type": "boolean"},
        "cronograma": {"type": "array", "items": {"type": "object", "properties": {
            "etapa": {"type": "string"}, "inicio": {"type": ["string", "null"]},
            "fim": {"type": ["string", "null"]}},
            "required": ["etapa", "inicio", "fim"], "additionalProperties": False}},
        "interessa_dev": {"type": "boolean"},
        "resumo": {"type": "string"},
    },
    "required": ["tipos", "dinheiro", "valor", "cidade_uf", "online", "cronograma", "interessa_dev", "resumo"],
    "additionalProperties": False,
}

client = anthropic.Anthropic()
itens = json.load(open(os.path.join(os.path.dirname(__file__), "itens.json")))
ent = sai = 0
acertos = {"tipos": 0, "dinheiro": 0, "lugar": 0}
for it in itens:
    r = client.messages.create(
        model="claude-haiku-5-5", max_tokens=2000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SISTEMA,
        messages=[{"role": "user", "content": it["texto"]}],
    )
    ent += r.usage.input_tokens; sai += r.usage.output_tokens
    if r.stop_reason != "end_turn":
        print(f"\n## {it['id']}: parou com {r.stop_reason}"); continue
    ia = json.loads(next(b.text for b in r.content if b.type == "text"))
    m = it["manual"]
    din_m = "prêmio" if m["premio"] else "salário" if m["salario"] else "sem remuneração"
    val_m = m["premio"] or m["salario"]
    ok_t = sorted(ia["tipos"]) == sorted(m["tipos"])
    ok_d = ia["dinheiro"] == din_m and ia["valor"] == val_m
    lugar_ia = "Online" if ia["online"] else (ia["cidade_uf"] or "")
    ok_l = lugar_ia.split("-")[0].strip().lower() == m["lugar"].split("-")[0].strip().lower()
    acertos["tipos"] += ok_t; acertos["dinheiro"] += ok_d; acertos["lugar"] += ok_l
    S = lambda b: "igual" if b else "DIFERENTE"
    print(f"\n## {it['id']}")
    print(f"tipos     IA {ia['tipos']} | manual {m['tipos']} -> {S(ok_t)}")
    print(f"dinheiro  IA {ia['dinheiro']} {ia['valor']} | manual {din_m} {val_m} -> {S(ok_d)}")
    print(f"lugar     IA {lugar_ia} | manual {m['lugar']} -> {S(ok_l)}")
    print(f"cronograma IA {[(c['etapa'], c['inicio'], c['fim']) for c in ia['cronograma']]}")
    print(f"           manual {m['cronograma']}")
    print(f"interessa a dev: {ia['interessa_dev']} | resumo: {ia['resumo']}")

n = len(itens)
custo = ent / 1e6 * 0.10 + sai / 1e6 * 0.50
print(f"\nACERTOS: tipos {acertos['tipos']}/{n}, dinheiro {acertos['dinheiro']}/{n}, lugar {acertos['lugar']}/{n}")
print(f"TOKENS: entrada {ent}, saída {sai}. CUSTO: US$ {custo:.4f} (sem desconto de lote)")
