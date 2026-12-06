# ASR10 — Diferentes Paradigmas de Interacao com ZeroMQ

Implementacao e extensao dos tres paradigmas de comunicacao distribuida com o middleware **ZeroMQ** (`pyzmq`), baseados nos exemplos das **Figs. 4.21, 4.22 e 4.23** do livro *Distributed Systems* (pastas `04-22`, `04-23` e `04-24` do pacote `code-Chap04-Python3.zip`).

## Estrutura do diretorio

| Paradigma | Figura / Pasta original | Diretorio | Arquivos |
| --- | --- | --- | --- |
| **Request-Reply** (`REQ`/`REP`) | Fig. 4.21 (`04-22`) | [`01_request_reply/`](01_request_reply/) | `constCS.py`, `server.py`, `client.py`, `client1.py`, `client2.py` |
| **Publish-Subscribe** (`PUB`/`SUB`) | Fig. 4.22 (`04-23`) | [`02_publish_subscribe/`](02_publish_subscribe/) | `constPS.py`, `publisher.py`, `subscriber.py` |
| **Pipeline** (`PUSH`/`PULL`) | Fig. 4.23 (`04-24`) | [`03_pipeline/`](03_pipeline/) | `constPipe.py`, `tasksrc.py`, `taskwork.py`, `tasksink.py` |

## Novas funcionalidades acrescentadas

### 1. Request-Reply (`01_request_reply/`)
- **Multiplas operacoes remotas** sobre o protocolo estruturado em JSON (mantendo compatibilidade com texto simples + `*` da Fig. 4.21):
  - `ECHO <texto>`, `UPPER <texto>`, `REVERSE <texto>`, `COUNT <texto>` (caracteres e palavras)
  - `CALC <add|sub|mul|div|pow> <a> <b>` com validacao e tratamento de erro (ex.: divisao por zero)
  - `PING` (medicao de RTT em milissegundos no cliente)
  - `STATS` (uptime, hostname do servidor, portas ativas, total e contagem por operacao)
  - `HELP` e `STOP` gracioso (o servidor envia confirmacao antes de encerrar, evitando bloqueio no cliente)
- **Cliente flexivel (`client.py`)**: suporta modo interativo (REPL), modo demonstracao (`--demo`), execucao de comando unico via CLI e desligamento remoto (`--stop`).
- **Resiliencia de rede**: `RCVTIMEO`/`SNDTIMEO` configuraveis e `LINGER=0` para evitar travamento caso o host remoto esteja inacessivel.
- **Pronto para AWS / multiplas maquinas**: servidor faz `bind` em `0.0.0.0` por padrao (mantendo as duas portas `4567` e `4568` como no original) e clientes recebem `--host` e `--port`.

### 2. Publish-Subscribe (`02_publish_subscribe/`)
- **Multiplos topicos com filtragem nativa do ZeroMQ (`zmq.SUBSCRIBE`)**:
  - `TIME`: data/hora atual (evolucao direta do exemplo original)
  - `METRICS`: metricas reais da maquina publicadora (`load average`, numero de CPUs e uso de memoria via `/proc/meminfo` em Linux/AWS)
  - `SENSOR`: telemetria simulada de sensores (sala, temperatura e umidade)
  - `ALERT`: publicacao orientada a eventos disparada automaticamente quando a temperatura excede um limiar configuravel (`--alert-temp`)
- **Observabilidade no Subscriber (`subscriber.py`)**:
  - Assinatura seletiva de 1 ou mais topicos (`--topics TIME ALERT`) ou de todos (`--topics ALL`)
  - Conexao simultanea a multiplos publishers (`--endpoints`)
  - Numeracao sequencial por topico (`seq`) para detectar mensagens perdidas na entrada (*slow joiner*) e lacunas durante a execucao, alem do calculo de latencia media estimada

### 3. Pipeline (`03_pipeline/`)
- **Estagio Collector / Sink (`tasksink.py`)**: completa o padrao Pipeline (`Source [PUSH] -> Workers [PULL/PUSH] -> Sink [PULL]`), agregando todos os resultados e exibindo um relatorio consolidado de balanceamento de carga por worker (`worker_id@host`), por fonte, tempo medio de execucao e *throughput* (tarefas/s).
- **Processamento real de CPU (`--mode compute`)**: em vez de apenas `time.sleep`, os workers executam tarefas reais de contagem de numeros primos (`primes`) e rodadas de hash SHA-256 (`hash_pow`). O modo original tambem esta disponivel com `--mode sleep`.
- **Serializacao segura com JSON**: substituicao de `pickle` por `send_json` / `recv_json`.
- **Flexibilidade para distribuicao**: suporte a 1, 2 ou mais fontes (`--sources`), envio opcional para o Sink (`--sink` ou `--no-sink`) e `startup-wait` para dar tempo aos workers conectarem antes do primeiro `PUSH`.

---

## Instalacao (com `venv` e `pyzmq`)

Execute em **todas as maquinas** que participarao dos testes (local ou instancias AWS EC2):

### Ubuntu / Debian (AWS EC2)
```bash
sudo apt-get update
sudo apt-get install -y python3-venv python3-pip
```

### Amazon Linux 2023 (AWS EC2) / macOS
`python3` e `venv` ja vem disponiveis por padrao.

### Criando o ambiente virtual e instalando `pyzmq`
```bash
cd zeromq
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
# (equivalente a: pip3 install pyzmq)
```

Verifique a instalacao:
```bash
python3 -c "import zmq; print('pyzmq:', zmq.__version__, '| libzmq:', zmq.zmq_version())"
```

---

## Configuracao para testes em maquinas diferentes (AWS EC2)

1. **Security Group**: libere as portas TCP de entrada usadas pelos servicos (entre as instancias da mesma VPC ou para o seu IP):
   - `4567/TCP` (REQ/REP Porta 1, PUB/SUB e Pipeline Source 1)
   - `4568/TCP` (REQ/REP Porta 2 e Pipeline Source 2)
   - `4569/TCP` (Pipeline Sink)
2. **Bind vs. Connect**:
   - Os processos que fazem **`bind`** (`server.py`, `publisher.py`, `tasksrc.py`, `tasksink.py`) escutam em `0.0.0.0` por padrao, aceitando conexoes pela interface de rede da instancia EC2 sem precisar alterar o codigo.
   - Os processos que fazem **`connect`** (`client.py`, `client1.py`, `client2.py`, `subscriber.py`, `taskwork.py`) recebem o **IP privado** (instancias na mesma VPC) ou **IP publico** da maquina remota via argumentos de linha de comando (`--host`, `--sources`, `--sink`) ou variaveis de ambiente.

---

## Como executar cada paradigma

Ative o ambiente virtual antes de rodar os comandos (`source zeromq/.venv/bin/activate`).

### 1. Request-Reply (`01_request_reply`)

**Execucao local (1 maquina, 2 terminais):**
```bash
# Terminal 1 — Servidor (escuta em 4567 e 4568)
cd zeromq/01_request_reply
python3 server.py

# Terminal 2 — Cliente em modo demonstracao (testa todas as operacoes)
cd zeromq/01_request_reply
python3 client.py --demo

# Ou modo interativo:
python3 client.py

# Ou clientes nas duas portas (como no exemplo original):
python3 client1.py
python3 client2.py
```

**Execucao distribuida (2 instancias AWS EC2):**
```bash
# Maquina A (Servidor — ex.: IP 172.31.18.70)
cd zeromq/01_request_reply
python3 server.py

# Maquina B (Clientes)
cd zeromq/01_request_reply
python3 client.py --host 172.31.18.70 --demo
python3 client1.py --host 172.31.18.70
python3 client2.py --host 172.31.18.70
python3 client.py --host 172.31.18.70 CALC pow 2 10
python3 client.py --host 172.31.18.70 STATS
python3 client.py --host 172.31.18.70 --stop
```

---

### 2. Publish-Subscribe (`02_publish_subscribe`)

**Execucao local (1 maquina, 3 terminais):**
```bash
# Terminal 1 — Publisher (publica TIME, METRICS, SENSOR e ALERT a cada 2s)
cd zeromq/02_publish_subscribe
python3 publisher.py --interval 2

# Terminal 2 — Subscriber assinando apenas TIME e METRICS (10 mensagens)
cd zeromq/02_publish_subscribe
python3 subscriber.py --topics TIME METRICS --count 10

# Terminal 3 — Subscriber assinando apenas ALERT (ou ALL para tudo)
cd zeromq/02_publish_subscribe
python3 subscriber.py --topics ALERT --count 5
```

**Execucao distribuida (2 ou 3 instancias AWS EC2):**
```bash
# Maquina A (Publisher — ex.: IP 172.31.18.70)
cd zeromq/02_publish_subscribe
python3 publisher.py --interval 2 --alert-temp 27.5

# Maquina B (Subscriber 1 — monitora metricas e alertas)
cd zeromq/02_publish_subscribe
python3 subscriber.py --host 172.31.18.70 --topics METRICS ALERT --count 15

# Maquina C (Subscriber 2 — recebe todos os topicos)
cd zeromq/02_publish_subscribe
python3 subscriber.py --host 172.31.18.70 --topics ALL --count 20
```

---

### 3. Pipeline (`03_pipeline`)

> Inicie primeiro o **Sink** e os **Workers**, e depois as **Fontes (`tasksrc.py`)**, para que os workers ja estejam conectados e recebam tarefas de forma balanceada.

**Execucao local (1 maquina, multiplos terminais):**
```bash
# Terminal 1 — Coletor (Sink) aguardando 40 resultados (20 de cada fonte)
cd zeromq/03_pipeline
python3 tasksink.py --expected 40

# Terminal 2 — Worker 1
cd zeromq/03_pipeline
python3 taskwork.py w1

# Terminal 3 — Worker 2
cd zeromq/03_pipeline
python3 taskwork.py w2

# Terminal 4 — Fonte 1 (porta 4567, 20 tarefas de CPU)
cd zeromq/03_pipeline
python3 tasksrc.py 1 --tasks 20 --delay 0.2 --mode compute

# Terminal 5 — Fonte 2 (porta 4568, 20 tarefas de CPU)
cd zeromq/03_pipeline
python3 tasksrc.py 2 --tasks 20 --delay 0.2 --mode compute
```

**Execucao distribuida (ex.: 2 a 4 instancias AWS EC2):**
Supondo `Maquina A` (`172.31.18.70`) rodando Source 1 e Sink, `Maquina B` (`172.31.16.33`) rodando Source 2 e Worker 1, e `Maquina C` (`172.31.20.44`) rodando Worker 2:

```bash
# Maquina A (172.31.18.70) — Terminal 1 (Sink)
python3 tasksink.py --expected 40

# Maquina B (172.31.16.33) — Terminal 1 (Worker 1)
python3 taskwork.py w1 --sources 172.31.18.70:4567 172.31.16.33:4568 --sink 172.31.18.70:4569

# Maquina C (172.31.20.44) — Worker 2
python3 taskwork.py w2 --sources 172.31.18.70:4567 172.31.16.33:4568 --sink 172.31.18.70:4569

# Maquina A (172.31.18.70) — Terminal 2 (Source 1)
python3 tasksrc.py 1 --tasks 20 --delay 0.2

# Maquina B (172.31.16.33) — Terminal 2 (Source 2)
python3 tasksrc.py 2 --tasks 20 --delay 0.2
```

> Caso teste com apenas **2 maquinas** (Maquina A como Source 1 + Sink e Maquina B rodando 2 workers), basta passar apenas uma fonte em `--sources 172.31.18.70:4567` e `--expected 20` no Sink.

---

## Variaveis de ambiente opcionais

Todas as configuracoes de `constCS.py`, `constPS.py` e `constPipe.py` podem ser sobrescritas por variaveis de ambiente ou argumentos CLI:

| Modulo | Variaveis de ambiente | Valores padrao |
| --- | --- | --- |
| Request-Reply | `ZMQ_CS_BIND`, `ZMQ_CS_HOST`, `ZMQ_CS_PORT1`, `ZMQ_CS_PORT2`, `ZMQ_CS_TIMEOUT_MS` | `0.0.0.0`, `127.0.0.1`, `4567`, `4568`, `5000` |
| Publish-Subscribe | `ZMQ_PS_BIND`, `ZMQ_PS_HOST`, `ZMQ_PS_PORT`, `ZMQ_PS_INTERVAL` | `0.0.0.0`, `127.0.0.1`, `4567`, `2.0` |
| Pipeline | `ZMQ_PIPE_BIND`, `ZMQ_PIPE_SRC1`, `ZMQ_PIPE_SRC2`, `ZMQ_PIPE_PORT1`, `ZMQ_PIPE_PORT2`, `ZMQ_PIPE_SINK_HOST`, `ZMQ_PIPE_SINK_PORT` | `0.0.0.0`, `127.0.0.1`, `127.0.0.1`, `4567`, `4568`, `127.0.0.1`, `4569` |
