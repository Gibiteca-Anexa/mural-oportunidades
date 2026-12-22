"""Monta a versão de teste do mural (/nova/): o site deste branch com os dados do dia que estão na main.

Uso: python montar_teste.py <pasta dados da main> <pasta de saída>
Enquanto o robô da main não tem a leitura nova do itch.io, as datas das jams vêm de dados/datas-itchio.json.
Só serve ao teste: sai junto com o /nova/ quando a versão nova entrar na main.
"""
import json, os, shutil, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dados, saida = sys.argv[1], sys.argv[2]
shutil.copytree(os.path.join(RAIZ, "site"), saida, dirs_exist_ok=True)
os.makedirs(os.path.join(saida, "dados"), exist_ok=True)
for nome in ("coleta.json", "recorrentes.json"):
    shutil.copy(os.path.join(dados, nome), os.path.join(saida, "dados", nome))
itens = json.load(open(os.path.join(dados, "itens.json"), encoding="utf-8"))
datas = json.load(open(os.path.join(RAIZ, "dados", "datas-itchio.json"), encoding="utf-8"))
for i in itens:
    if i["id"] in datas and not i.get("cron_oficial"):
        i["cron"], i["cron_oficial"] = [["envio dos jogos", *datas[i["id"]], "o"]], True
json.dump(itens, open(os.path.join(saida, "dados", "itens.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(f"/nova/: {len(itens)} itens, {sum(1 for i in itens if i['id'] in datas)} com a data lida do itch.io")
