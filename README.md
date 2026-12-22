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

- **v1** é o mural como estava em 22/12/2026, no commit `1a46537`. Ele fica na `main`, que é a única publicada.
- A **nova versão** (melhorias de UX/UI) é feita no branch `claude/project-thread-gpshvr` e só vai ao ar quando entrar na `main`.
- Para voltar o site à v1 sem perder as coletas do robô, restaure só a pasta `site/`: `git checkout 1a46537 -- site/`, depois commit e push na `main`.
- As marcações (bandeiras, tags, coração) não ficam no Git, e sim no navegador. O backup delas é o botão "Meus dados" do mural.
