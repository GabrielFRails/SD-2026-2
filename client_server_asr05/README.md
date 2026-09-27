# Preparação atividade asr05

Considerando o código já copiado para um novo diretório (apesar do git manter histórico, comparar os dois arquivos pode ser interessante)

1. transformar as ops do servidor em multi-thread, ou seja, para cada req, processar e devolver em uma nova thread

2. transformar as ops do client em multi-thread, na chamada do método, colocar um parâmetro como "num threads" talvez pode ser interessante

side note: como fazer para o client escolher um dos 6 servidores? justamente para testar esse paralelismo

3. testar multi-thread em ambos

4. testar single thread em ambos

5. testar multi-thread somente no servidor

## Atenção

A arquitetura de multithreading do cliente e do servidor deve ser como mostrado em aula: o servidor deve ter uma thread (a thread principal) para aceitar uma conexão e receber uma requisição dentro dela. Ao receber uma requisição, o servidor dispara uma nova thread para executá-la. Já no cliente, cada requisição deve ser enviada por uma thread diferente, ou seja, antes de fazer uma requisição, o cliente cria uma nova thread, a qual deve enviar a requisição e aguardar o recebimento da resposta.

## Configuração do ambiente

Crie o arquivo `.env` a partir do exemplo:

```bash
cp .env.example .env
```

Na máquina cliente, edite `FX_HOST` com o IP privado da máquina que executa o servidor. A porta deve ser a mesma nas duas máquinas:

```env
FX_HOST=IP_PRIVADO_DO_SERVIDOR
FX_BIND_HOST=0.0.0.0
FX_PORT=5678
```

O `Makefile` carrega o `.env` automaticamente. Não é necessário exportar as variáveis manualmente a cada execução.

A chave SSH serve somente para acessar as máquinas e copiar os arquivos. Ela não é usada pelo cliente para enviar requisições TCP.

Para automatizar a cópia, preencha também no `.env` o caminho absoluto da chave, o usuário SSH, o diretório remoto e os endereços públicos ou DNS das seis máquinas:

```env
SSH_KEY_PATH=path to the cert
SSH_USER=user
SSH_REMOTE_DIR=diretorio na maquina
SSH_HOST_1=ENDERECO_PUBLICO_1
SSH_HOST_2=ENDERECO_PUBLICO_2
SSH_HOST_3=ENDERECO_PUBLICO_3
SSH_HOST_4=ENDERECO_PUBLICO_4
SSH_HOST_5=ENDERECO_PUBLICO_5
SSH_HOST_6=ENDERECO_PUBLICO_6
```

Copie o projeto para todas as máquinas:

```bash
make deploy-all
```

Para copiar somente para uma máquina específica:

```bash
make deploy-1
make deploy-4
```

O envio inclui os arquivos Python, `README.md`, `Makefile`, `.env.example` e o `.env` local, quando ele existir. Somente o caminho da chave fica no `.env`; o arquivo da chave privada nunca é copiado.

## Como executar o benchmark

Primeiro, inicie o servidor multithread na máquina servidora:

```bash
make server
```

Para executar o servidor single-thread da ASR 04:

```bash
make server-single
```

Na máquina cliente, execute um dos três cenários:

```bash
make benchmark-single
make benchmark-server-multi
make benchmark-multi
```

Os valores do experimento podem ser alterados na própria chamada:

```bash
make benchmark-multi REQUESTS=5000 CONCURRENCY=50 REPETITIONS=5 SEED=42
```

Os resultados são adicionados em `results/requests.csv` e `results/summary.csv`.
