# Before Retry

[Experimente no navegador](https://ewertonlealbr.github.io/before-retry/#pt) · [English](README.md) · [Leia a skill](SKILL.md) · [MIT](LICENSE)

**A aba fechou logo depois do clique em Enviar. Será que chegou?**

Ao retomar a tarefa, o agente encontra o pedido de integração #42 na branch certa, com o commit esperado. O envio terminou. A revisão ainda está pendente. Repetir o envio daria trabalho extra para outra pessoa.

Before Retry é uma skill portátil para conferir ações interrompidas no Codex e no Claude Code. Use em envios de arquivos, mensagens, publicações, tarefas em fila e alterações de código. Ela distingue o que se pretendia fazer, o recibo de envio e a confirmação no destino.

## Experimente offline

Na pasta do projeto, execute o verificador opcional com Python 3.10 ou superior. Ele usa a biblioteca padrão e cinco situações inventadas.

```sh
python before_retry.py --demo
```

| Situação | Decisão | Próxima ação |
|---|---|---|
| Pedido de integração encontrado na branch certa, com a revisão esperada | `confirmed` | Guarde a referência e aguarde a revisão do mantenedor. |
| Post com apenas um recibo | `verify` | Consulte a publicação no destino. |
| Arquivo em outra pasta | `inspect` | Confira a pasta e o identificador antes de fazer alterações. |
| Renderização na fila | `pending` | Acompanhe a tarefa existente. |
| Tentativa falhou e uma consulta completa não encontrou o item | `review` | Confira a autorização e a proteção contra duplicações. |

## Instale em um projeto

Para uma instalação pequena, extraia o ZIP da skill em [Releases](https://github.com/EwertonLealBR/before-retry/releases). Copie a pasta `before-retry` para `.agents/skills/` no Codex ou `.claude/skills/` no Claude Code. Antes, confira se já existe uma pasta com esse nome.

Para trabalhar no código, use um dos comandos na raiz do projeto em que vai usar a skill. O clone cria um repositório aninhado. Mantenha-o fora dos commits do projeto principal.

```sh
# Codex
git clone --depth 1 https://github.com/EwertonLealBR/before-retry.git .agents/skills/before-retry

# Claude Code
git clone --depth 1 https://github.com/EwertonLealBR/before-retry.git .claude/skills/before-retry
```

Se quiser versionar a skill dentro de outro repositório, copie `SKILL.md`, `before_retry.py`, `LICENSE` e, opcionalmente, `agents/openai.yaml` para a pasta indicada. Mantenha o nome `before-retry`. Leia os arquivos antes de ativá-los.

No [Codex](https://developers.openai.com/codex/skills/), chame `$before-retry`. No [Claude Code](https://code.claude.com/docs/en/skills), experimente `/before-retry`. Outros aplicativos que adotam [Agent Skills](https://agentskills.io/specification) têm suas próprias regras de descoberta. Também é possível seguir as orientações manualmente.

> Perdi a resposta ao enviar a revisão 3. Confira a pasta de destino e a versão. Diga o que chegou e o que continua incerto. Não envie nada.

## Compare várias ações

```sh
python before_retry.py --sample
python before_retry.py --sample | python before_retry.py --file - --json
```

O segundo comando usa dados fictícios com horários recentes. Ele sai com código **1** porque quatro ações ainda precisam de atenção. Para trabalhar com casos próprios, mantenha o JSON em UTF-8 em um local reservado, fora de repositórios, e passe o caminho após `--file`. Use apelidos curtos. Não cole mensagens reais, credenciais, URLs ou identificadores pessoais.

- A entrada tem `version` igual ao inteiro 1, uma lista não vazia `plans` e uma lista `observations`. Toda linha requer `id`, `action`, `account`, `target`, `revision` e `at`. Maiúsculas e minúsculas fazem diferença. Os rótulos começam com uma letra ou número ASCII e aceitam letras e números ASCII, pontos, traços e sublinhados, até 96 caracteres.
- Cada plano usa um `id` exclusivo e representa uma operação pretendida. Informe `attempt` como `planned`, `submitted`, `failed` ou `unknown`. Use a hora do planejamento ou da última tentativa. Se não souber, use `null`. Planos repetidos e dados divergentes exigem conferência.
- Cada observação repete o ID do plano e informa o que foi **observado**. Use `source` igual a `receipt` ou `destination`. Para `state`, use `present` ou `pending` com um apelido em `ref`, ou `absent` ou `unknown` com `ref: null`. Uma pesquisa parcial é inconclusiva. Registre horários reais em UTC, por exemplo `2026-01-15T13:00:00Z`. Sem horário da consulta, não dá para garantir que ela seja recente.
- A consulta ao destino precisa acontecer a partir da hora do plano e até o presente, dentro de 900 segundos por padrão. Use `--max-age` de 1 a 86400 segundos. Referências diferentes no destino ou estados recentes incompatíveis exigem inspeção. Esclareça as divergências fora do verificador.
- Os limites são 1 MiB e mil linhas por lista. A opção `--json` informa os números de linha a partir de 1 e códigos fixos. Com arquivo, o código **0** indica que todas as linhas foram confirmadas, **1** indica pendências e **2** indica entrada inválida. A demonstração e a amostra retornam 0 quando funcionam.

**Limites.** O verificador compara rótulos e horários fornecidos por você. Ele não autentica evidências, não pesquisa contas, não comprova a ausência de um item, não garante entrega única e não autoriza novas tentativas. Não faz chamadas a serviços nem grava o histórico. A pessoa ou o agente que opera o destino deve conferir a autorização e o resultado.

## Teste e contribua

Rode `python -m unittest discover -v`. Se houver Node, a suíte também compara as decisões das 180 combinações da demonstração com o Python. A página usa dados fictícios e uma observação por ação. A fonte [Newsreader](https://fonts.google.com/specimen/Newsreader) vem com a [SIL Open Font License](NEWSREADER-OFL.txt).

Um relato útil inclui uma sequência curta de fatos inventados, a decisão esperada e o resultado obtido. Preserve recibos reais, capturas de contas privadas, arquivos de clientes e credenciais fora das discussões.

Os primeiros exemplos vieram de envios interrompidos e da necessidade de reconstruir o trabalho ao trocar de sessão. Há relatos semelhantes no [OpenBot](https://github.com/openbot-hub/openbot/issues/11175) e no [OpenCode Fife](https://github.com/DeputyFifeofMayberry/opencode_fife/issues/23). Essas referências ilustram o problema e não implicam endosso.
