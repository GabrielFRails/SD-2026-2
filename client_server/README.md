# ASR4 - Servidor de cotacao FX spot

Esta atividade implementa um sistema cliente-servidor TCP para cotacoes simples de FX spot.
O dominio escolhido foi cambio contra BRL, usando pares conhecidos do mercado financeiro:

- `USDBRL`
- `EURBRL`
- `CNYBRL`

O servidor mantem uma tabela mockada com 10 ticks de mercado. A cada requisicao de cotacao
ou conversao, ele percorre essa tabela para retornar precos levemente diferentes, simulando
movimento de mercado.

## Arquitetura

O sistema usa sockets TCP da biblioteca padrao do Python:

- `server.py`: recebe requisicoes, executa a operacao remota e devolve uma resposta.
- `client.py`: monta a requisicao, envia para o servidor e imprime a resposta.
- `constCS.py`: centraliza host e porta.

As mensagens sao enviadas em JSON para deixar o protocolo simples e legivel.

## Operacoes remotas

O servidor oferece quatro operacoes:

### 1. Cotacao spot

Calcula o valor financeiro de uma compra ou venda spot (d+2).

Exemplo de requisicao:

```json
{
  "operation": "quote",
  "pair": "USDBRL",
  "side": "buy",
  "notional": 10000
}
```

Campos principais da resposta:

- `price`: preco usado na cotacao.
- `settlement_date`: data de liquidacao spot D+2.
- `total`: valor total estimado na moeda de contraparte.

### 2. Conversao

Converte um valor usando a taxa media entre bid e ask.

Exemplo:

```json
{
  "operation": "convert",
  "pair": "CNYBRL",
  "amount": 25000
}
```

### 3. Liquidacao spot

Calcula a data de liquidacao D+2, pulando sabado e domingo.

Exemplo:

```json
{
  "operation": "settlement",
  "trade_date": "2026-09-18"
}
```

### 4. Mercado

Lista os pares disponiveis e a quantidade de ticks mockados.

Exemplo:

```json
{
  "operation": "market"
}
```

## Como executar localmente

Em um terminal, inicie o servidor:

```bash
python3 server.py
```

Em outro terminal, envie requisicoes com o cliente:

```bash
python3 client.py quote --pair USDBRL --side buy --notional 10000
python3 client.py quote --pair EURBRL --side sell --notional 5000
python3 client.py convert --pair CNYBRL --amount 25000
python3 client.py settlement --trade-date 2026-09-18
python3 client.py market
```

Para ver exemplos de requisicao:

```bash
python3 client.py --examples
```

Tambem e possivel enviar um JSON completo:

```bash
python3 client.py --raw '{"operation":"quote","pair":"EURBRL","side":"buy","notional":15000}'
```

## Como executar na AWS

Por padrao, o servidor escuta em `0.0.0.0` e o cliente conecta em `127.0.0.1`.
Para usar duas instancias EC2, execute o servidor em uma instancia e informe o IP privado
dessa instancia ao cliente:

```bash
FX_HOST=IP_PRIVADO_DO_SERVIDOR python3 client.py quote --pair USDBRL --side buy --notional 10000
```

Se precisar alterar a porta:

```bash
FX_PORT=5678 python3 server.py
FX_HOST=IP_PRIVADO_DO_SERVIDOR FX_PORT=5678 python3 client.py market
```

### Variaveis de ambiente

O projeto usa tres variaveis para configurar rede sem alterar o codigo:

- `FX_HOST`: usado apenas pelo cliente. Define o destino das requisicoes, ou seja,
  o IP ou hostname do servidor FX.
- `FX_BIND_HOST`: usado apenas pelo servidor. Define em qual interface de rede o
  servidor vai escutar.
- `FX_PORT`: usado pelo cliente e pelo servidor. Define a porta TCP.

Em testes locais, o cliente pode usar `FX_HOST=127.0.0.1`, que e o proprio computador.

Na AWS, o cliente normalmente usa `FX_HOST=IP_PRIVADO_DO_SERVIDOR`, porque ele precisa
se conectar a outra instancia EC2.

O servidor normalmente usa `FX_BIND_HOST=0.0.0.0`, que significa "escutar em todas as
interfaces disponiveis". Isso permite que ele aceite conexoes vindas de outra EC2,
desde que o Security Group permita a porta configurada.

Exemplo comum na instancia servidora:

```bash
FX_BIND_HOST=0.0.0.0 FX_PORT=5678 python3 server.py
```

Exemplo comum na instancia cliente:

```bash
FX_HOST=IP_PRIVADO_DO_SERVIDOR FX_PORT=5678 python3 client.py market
```

## Atalhos com Makefile

O projeto tambem possui um `Makefile` para facilitar os testes locais e na AWS.

Para ver todos os comandos disponiveis:

```bash
make help
```

Para iniciar o servidor:

```bash
make server
```

Para executar os testes manuais principais contra `localhost`:

```bash
make test-all
```

Para apontar o cliente para uma instancia EC2:

```bash
make test-all FX_HOST=IP_PRIVADO_DO_SERVIDOR
```

Tambem e possivel executar operacoes individuais:

```bash
make market
make quote PAIR=USDBRL SIDE=buy NOTIONAL=10000
make quote-eur
make convert-cny AMOUNT=25000
make settlement TRADE_DATE=2026-09-18
```

Se quiser usar outra porta:

```bash
make server FX_PORT=5679
make market FX_HOST=IP_PRIVADO_DO_SERVIDOR FX_PORT=5679
```

## Observacoes

Esta versao e single-threaded, como base da ASR4. Ela aceita varios clientes em sequencia,
mas processa uma requisicao por vez. Essa caracteristica sera util para comparar desempenho
na ASR5, quando o servidor e o cliente forem evoluidos para usar threads.
