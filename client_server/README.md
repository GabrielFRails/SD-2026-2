# Cliente-servidor de cotacao FX spot

Este diretorio reune as duas versoes do mesmo sistema TCP: a versao
**single-thread da ASR4** e a versao **multithread da ASR5**. Os arquivos
compartilhados, como `constCS.py`, `Makefile`, `benchmark.py` e este README,
existem apenas uma vez.

## Versoes disponiveis

| Versao | Cliente | Servidor |
| --- | --- | --- |
| Single-thread (ASR4) | `client_single_thread.py` | `server_single_thread.py` |
| Multithread (ASR5) | `client_multi_thread.py` | `server_multi_thread.py` |

O servidor single-thread processa uma conexao por vez. No servidor multithread,
a thread principal recebe as conexoes e cria uma thread para processar cada
requisicao. O cliente multithread aceita `--num-threads` e envia uma requisicao
por thread.

O dominio usa os pares `USDBRL`, `EURBRL` e `CNYBRL` e oferece as operacoes
`quote`, `convert`, `settlement` e `market`. As mensagens sao JSON sobre TCP.

## Configuracao

Entre no diretorio e crie o arquivo local de configuracao:

```bash
cd client_server
cp .env.example .env
```

As variaveis de rede sao:

- `FX_HOST`: endereco do servidor usado pelo cliente; localmente, use `127.0.0.1`.
- `FX_BIND_HOST`: interface em que o servidor escuta; `0.0.0.0` aceita conexoes externas.
- `FX_PORT`: porta TCP compartilhada pelo cliente e pelo servidor.

O `Makefile` carrega `.env` automaticamente. Para AWS, configure `FX_HOST` com
o IP privado ou DNS da maquina servidora e mantenha a mesma porta nas duas
maquinas. As variaveis `SSH_*` do `.env.example` sao usadas apenas pelos alvos
de deploy (`make deploy-all` ou `make deploy-N`).

## Execucao normal

Inicie uma das versoes do servidor:

```bash
make server-single
make server-multi
```

`make server` e um alias para `make server-multi`.

Em outro terminal, execute as operacoes do cliente multithread (uma thread por
padrao):

```bash
make market
make quote PAIR=USDBRL SIDE=buy NOTIONAL=10000
make convert-cny AMOUNT=25000
make settlement TRADE_DATE=2026-09-18
```

Para criar varias requisicoes simultaneas diretamente:

```bash
python3 client_multi_thread.py market --num-threads 20
```

Para usar explicitamente o cliente single-thread:

```bash
python3 client_single_thread.py market
```

Use `make help` para ver todos os alvos e parametros disponiveis.

## Como rodar os benchmarks

O servidor e o benchmark devem rodar em terminais diferentes. Cada alvo de
benchmark acrescenta medicoes detalhadas em `results/requests.csv` e resumos
em `results/summary.csv`.

### 1. Cliente e servidor single-thread

No terminal do servidor:

```bash
make server-single
```

No terminal do cliente:

```bash
make benchmark-single
```

### 2. Cliente single-thread e servidor multithread

Pare o servidor anterior e inicie:

```bash
make server-multi
```

Em outro terminal:

```bash
make benchmark-server-multi
```

### 3. Cliente e servidor multithread

Mantenha `make server-multi` em execucao e, no terminal do cliente, rode:

```bash
make benchmark-multi
```

Os parametros do experimento podem ser sobrescritos na chamada:

```bash
make benchmark-multi REQUESTS=5000 CONCURRENCY=50 REPETITIONS=5 SEED=42
```

Para executar contra outra maquina, altere `FX_HOST` no `.env` ou informe-o na
linha de comando:

```bash
make benchmark-multi FX_HOST=IP_PRIVADO_DO_SERVIDOR
```

## Validacao

```bash
make compile
make test-client
```
