# Job Radar Phone

Um celular Android antigo transformado num servidor Linux de baixo consumo, que coleta e
filtra vagas de emprego o dia todo, avisa o dono pelo Telegram e deixa as vagas prontas
para um agente de IA, escolhido por ele, fazer as candidaturas.

> **Status:** em andamento. Um primeiro protótipo validou a ideia e funcionou. Este
> repositório é a versão mais completa, documentada e fácil de manter.

## Por quê

- **Reaproveitar hardware:** um celular antigo já tem CPU, armazenamento, Wi-Fi e uma
  bateria que funciona como nobreak. Gasta poucos watts, bem menos que um PC ligado o dia
  todo.
- **Parar de procurar vaga na mão:** os sites são consultados em horários fixos, e só as
  vagas que combinam com o perfil chegam ao dono.
- **Aprender colocando em produção:** administração de Linux, agendamento, coleta, filtros,
  bots e APIs num aparelho real, sempre ligado.

## Objetivos

1. Rodar um Linux estável no Android com o [Termux](https://termux.dev/), que sobreviva a
   reinicializações e a longos períodos ligado.
2. Coletar vagas de fontes escolhidas em horários fixos.
3. Filtrar por regras (cargo, senioridade, cidade ou remoto, palavras e empresas a excluir)
   e descartar duplicadas.
4. Avisar sobre as vagas novas por um bot de chat.
5. Oferecer uma API para um agente de IA, escolhido pelo dono, fazer as candidaturas. O
   bot nunca se candidata sozinho.
6. Administrar o servidor pelo mesmo bot: status, logs, reiniciar, pausar e retomar.

## Arquitetura

```text
┌─────────────────────────── Celular Android (Termux) ───────────────────────────┐
│                                                                                │
│   cron ──► Coletores ──► Filtro ──► Histórico (SQLite) ──► Telegram (aviso)    │
│   (8h, 18h)  (um por      (regras,          │                                  │
│               site)        duplicadas)      ▼                                  │
│                                     API do agente (127.0.0.1) ◄── túnel SSH ◄──┼── Agente de IA
└────────────────────────────────────────────────────────────────────────────────┘
```

O código segue arquitetura em camadas, com as dependências apontando para dentro:

- **`domain/`:** as regras, sem nenhuma dependência externa. Vaga, regras de filtro,
  status da candidatura, detecção de possíveis duplicadas e o modelo do texto base.
- **`application/`:** os casos de uso (coletar vagas novas, revisar as vagas coletadas,
  rodar os agentes em ordem) e as interfaces (ports) que eles usam.
- **`infrastructure/`:** os adaptadores que implementam essas interfaces: coletor da
  Gupy, histórico em SQLite, aviso pelo Telegram, API HTTP do agente e agentes de linha
  de comando.

Para trocar uma peça (outro site, outro banco, outro chat, outro agente), basta um novo
adaptador; os casos de uso e o domínio não mudam.

## O que já funciona

- [x] Servidor no celular: Termux, acesso SSH só por chave, wake lock, início no boot
- [x] Coletor da Gupy e histórico em SQLite
- [x] Filtros por cidade, recência e exclusões, sem repetir vagas
- [x] Aviso de cada vaga nova no Telegram, com nova tentativa quando a entrega falha
- [x] API para o agente de IA, com bloqueio de candidatura duplicada
- [x] Texto base de candidatura com campos preenchidos para cada vaga
- [x] Vários agentes em ordem: quando um falha ou fica sem token, o próximo é chamado
- [ ] Escolha do agente e horário da rodada de candidaturas
- [ ] Comandos de administração pelo bot (status, logs, reiniciar, pausar e retomar)
- [ ] Alertas de saúde: bateria, temperatura, armazenamento e tempo ligado
- [ ] Mais fontes de vagas e um guia de instalação

## API do agente

Um agente de IA, escolhido pelo dono, lê as vagas coletadas e registra o que fez com cada
uma por uma API HTTP pequena no celular, acessível só por túnel SSH. Uma vaga marcada como
candidatada nunca recebe uma segunda candidatura. Detalhes em
[docs/agent-api.md](docs/agent-api.md).

## Testes e qualidade

```sh
pip install . --group dev
ruff check --extend-select S
mypy
pytest
```

- **Testes unitários** para o domínio, os casos de uso e cada adaptador, com fakes no
  lugar de rede, chat e agentes.
- **Testes de feature** para os fluxos completos: coleta e aviso, e o agente usando a API
  com um SQLite real.
- **CI** com os workflows reutilizáveis do
  [ci-templates](https://github.com/MatheusPatricioo/ci-templates): segredos (Gitleaks),
  código inseguro (Semgrep e regras de segurança do Ruff), dependências vulneráveis
  (Trivy e pip-audit), tipos (mypy strict) e testes.

## Segurança

- Os segredos (token do bot, chave da API, texto base) ficam só no celular, em
  `~/.config/job-radar-phone`, com permissão 600, e nunca no repositório.
- O bot só fala com a conta do dono.
- A API do agente escuta só em `127.0.0.1` e exige uma chave; o agente chega a ela por
  túnel SSH.
- O acesso remoto ao celular é só por chave SSH.

## Licença

A definir.
