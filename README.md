# mural-oportunidades
Mural diário de editais, prêmios e eventos para desenvolvimento de jogos e software, a partir de fontes oficiais.

## Primeira versão do mural

- `robo/coletar.py`: robô diário. Busca no PNCP os concursos (modalidade 3) com inscrição aberta, tira os itens com as palavras de `robo/regras.json` e, se a IA estiver ligada, pede ao Claude Haiku (em lote) título, resumo, tipos, valor por projeto e cronograma lendo só o aviso.
- `dados/itens.json`: o que o robô encontrou. `dados/fora-do-filtro.json`: o que as palavras-chave tiraram.
- `site/index.html`: o mural. Lê `dados/itens.json`; as suas marcações (bandeiras, tags, coração) ficam só no seu navegador.
- `.github/workflows/robo.yml`: roda todo dia às 6h de Brasília e publica o site no GitHub Pages.
- IA: ligada na rodada diária (decisão de 15/12/2026). Para desligar, crie a variável do repositório `IA_DIARIA` com `nao`. Na rodada manual, escolha `sim` no botão. `MAX_IA` limita quantos itens a IA lê por rodada (padrão 40).
- Distâncias: em linha reta a partir de Rio Verde, calculadas com as coordenadas dos municípios (kelvins/municipios-brasileiros).

## Versões e backup

- **v2** (melhorias de UX/UI) está na `main` desde 22/12/2026 (PR 15).
- **v1** é o mural como estava antes, no commit `1a46537`.
- Para voltar o site à v1 sem perder as coletas do robô, restaure só a pasta `site/`: `git checkout 1a46537 -- site/`, depois commit e push na `main`.
- As marcações (bandeiras, tags, coração) não ficam no Git, e sim no navegador. O backup delas é o botão "Meus dados" do mural.

## Crie o seu próprio mural

Você pode copiar este projeto e adaptar para a sua cidade e a sua área. Tudo é feito pelo site do GitHub, menos o recálculo das distâncias (passo 5), que precisa do Python.

1. **Copie o projeto.** Clique em **Fork**, no alto desta página, e deixe a cópia pública (o GitHub Pages grátis exige repositório público).
2. **Ligue o robô.** Na sua cópia, abra a aba **Actions** e aceite ativar os workflows. Depois abra **Robô do mural** na lista e, se aparecer o botão **Enable workflow**, clique nele: em um fork, o agendamento diário vem desligado.
3. **Ligue o site.** Em **Settings > Pages**, no campo **Source**, escolha **GitHub Actions**.
4. **Escolha se vai usar a IA e o Diário Oficial.** Em **Settings > Secrets and variables > Actions**:

   | Nome | Onde criar | Para que serve |
   |---|---|---|
   | `ANTHROPIC_API_KEY` | Secrets | Sua chave da [API da Anthropic](https://platform.claude.com/), que é paga. A IA escreve o resumo, os tipos, o valor e o cronograma de cada item. |
   | `INLABS_EMAIL` e `INLABS_SENHA` | Secrets | Seu cadastro gratuito no [INLABS](https://inlabs.in.gov.br/), para ler o Diário Oficial da União. Sem eles, essa fonte é pulada. |
   | `IA_DIARIA` | Variables | **Sem chave da Anthropic, crie com o valor `nao`.** Se não criar, a rodada diária tenta usar a IA e falha. |
   | `MAX_IA` | Variables | Opcional. Máximo de itens que a IA lê por rodada (padrão 40). |

   Nunca escreva chaves ou senhas nos arquivos: o repositório é público.
5. **Troque o que é local:**

   | O quê | Onde |
   |---|---|
   | Nome do mural e o texto "a partir de Rio Verde" | `site/index.html` |
   | Suas cidades e seu estado, usados na regra de residência | `CIDADES_DELE` e `UF_DELE` em `robo/coletar.py`, e a palavra `"goias"` na função `marcar_residencia` |
   | Seu perfil, que a IA usa para dizer se o item interessa | `SISTEMA` em `robo/coletar.py` |
   | Endereço do seu site, enviado às fontes | `UA` em `robo/comum.py` |
   | Palavras que tiram um item do mural | `robo/regras.json` |
   | Prêmios que se repetem todo ano | `dados/recorrentes.json` |
   | Fontes. As de Goiás são IF Goiano, Rio Verde, FAPEG e Secult GO | Lista `FONTES` em `robo/coletar.py` (para tirar uma, apague o nome dela da lista) |
   | Distâncias até a sua cidade | `robo/distancias.json`, com o código abaixo |

   Para recalcular as distâncias, troque `ORIGEM` pelo código IBGE da sua cidade (coluna `codigo_ibge` [desta lista](https://github.com/kelvins/municipios-brasileiros/blob/main/csv/municipios.csv)) e rode com Python 3 na pasta do projeto:

   ```python
   import csv, io, json, math, urllib.request
   ORIGEM = "5218805"  # código IBGE da sua cidade
   URL = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv"
   linhas = list(csv.DictReader(io.StringIO(urllib.request.urlopen(URL).read().decode("utf-8-sig"))))
   pos = {m["codigo_ibge"]: (math.radians(float(m["latitude"])), math.radians(float(m["longitude"]))) for m in linhas}
   la, lo = pos[ORIGEM]
   def km(a, o):
       h = math.sin((a - la) / 2) ** 2 + math.cos(a) * math.cos(la) * math.sin((o - lo) / 2) ** 2
       return round(2 * 6371 * math.asin(math.sqrt(h)) / 10) * 10
   json.dump({c: km(*p) for c, p in pos.items()}, open("robo/distancias.json", "w"), separators=(",", ":"))
   ```
6. **Comece com o mural vazio.** Troque todo o conteúdo destes arquivos: `dados/itens.json` por `[]`, `dados/fora-do-filtro.json` por `{}` e `dados/dou-lidos.json` por `[]`.
7. **Faça a primeira coleta.** Em **Actions > Robô do mural > Run workflow**, escolha se quer usar a IA e confirme. No fim, o endereço do site aparece na própria rodada e em **Settings > Pages**. Depois disso, o robô roda sozinho todo dia às 6h de Brasília.

## Licença

O código é livre sob a [licença MIT](LICENSE), a mesma da Godot: você pode usar, modificar, distribuir e vender, desde que mantenha o aviso de direitos autorais e o texto da licença. Crédito: Gibiteca Anexa.

A licença não cobre o que é de terceiros:

- **Logotipos e marcas das fontes** (`site/fonte-*`, menos `fonte-calendario.svg`): pertencem a cada órgão ou empresa e aparecem só para identificar a origem do item.
- **Textos dos editais e avisos** em `dados/`: pertencem a quem os publicou. Confira sempre a fonte oficial.
- **Nome Gibiteca Anexa:** ao publicar a sua versão, use o seu próprio nome no mural.

As distâncias foram calculadas com as coordenadas de [kelvins/municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros) (MIT, Copyright (c) 2016 Kelvin S. do Prado).
