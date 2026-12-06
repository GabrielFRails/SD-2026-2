# ASR11 — Servico de Nomes e Servicos Remotos com gRPC

Implementacao em **Python + gRPC** de:

1. **Servico de Nomes (`SimpleNamingService`)**: compativel com o contrato [`SimpleNamingService.proto`](protos/SimpleNamingService.proto) do repositorio de referencia do professor, oferecendo `Bind`, `Lookup`, `Rebind` e `Unbind` com armazenamento thread-safe em memoria.
2. **Servico de Aplicacao 1 — Conversor de Unidades (`UnitConverterService`)**: executa conversoes individuais e em lote entre unidades de **temperatura**, **comprimento**, **massa**, **dados digitais**, **tempo** e **velocidade**.
3. **Servico de Aplicacao 2 — Calculadora e Estatistica (`CalculatorService`)**: executa operacoes aritmeticas (`add`, `sub`, `mul`, `div`, `mod`, `pow`, `sqrt`) e estatistica descritiva (`count`, `sum`, `mean`, `median`, `min`, `max`, `std_dev`).
4. **Cliente gRPC (`client.py`)**: conhece apenas o endereco do Servico de Nomes e descobre dinamicamente (`Lookup`) o IP e porta de cada servico antes de invoca-lo.

## Arquitetura

```text
+-------------------------------------------------------+
|          Servico de Nomes (naming_server.py)          |
|   gRPC SimpleNamingService: Bind/Lookup/Rebind/Unbind |
|                   porta padrao: 5678                  |
+----------^--------------------^------------------^----+
           | 1. Bind (e Unbind  | 1. Bind (e Unbind| 2. Lookup(nome)
           |    ao encerrar)    |    ao encerrar)  |    -> ip:porta
           |                    |                  |
+----------+-----------+  +-----+---------------+  +----+------------------+
| UnitConverterService |  |  CalculatorService  |  |   Cliente gRPC        |
| (processo/maquina A) |  | (processo/maquina B)|  |   (client.py)         |
|  porta padrao: 50051 |  | porta padrao: 50052 |  +----+------------+-----+
+----------^-----------+  +----------^----------+       |            |
           |                         |  3. Requisicoes  |            |
           +-------------------------+------------------+            |
                                     +-------------------------------+
```

## Estrutura do diretorio

| Arquivo / Pasta | Descricao |
| --- | --- |
| `protos/SimpleNamingService.proto` | Contrato gRPC do Servico de Nomes (`Bind`, `Unbind`, `Rebind`, `Lookup`) |
| `protos/UnitConverterService.proto` | Contrato gRPC do Conversor de Unidades (`Convert`, `ConvertBatch`, `GetSupportedUnits`) |
| `protos/CalculatorService.proto` | Contrato gRPC da Calculadora e Estatistica (`Calculate`, `Statistics`) |
| `generated/` | Stubs Python (`*_pb2.py` e `*_pb2_grpc.py`) gerados pelo `grpc_tools.protoc` |
| `generate_protos.sh` | Script para regerar os stubs a partir dos `.proto` |
| `const.py` | Configuracoes padrao, variaveis de ambiente e funcoes auxiliares de registro |
| `naming_server.py` | Servidor gRPC do Servico de Nomes |
| `unit_converter_server.py` | Servidor gRPC do Conversor de Unidades (auto-`Bind` na subida, auto-`Unbind` na saida) |
| `calculator_server.py` | Servidor gRPC da Calculadora e Estatistica (auto-`Bind` na subida, auto-`Unbind` na saida) |
| `client.py` | Cliente com modo interativo, modo `--demo` e subcomandos CLI |
| `test_naming_service.py` | Suite de testes unitarios e de integracao multiprocesso (`unittest`) |

---

## Instalacao (com `venv` e `grpcio`)

Execute em **todas as maquinas** que participarao dos testes (local ou instancias AWS EC2):

### Ubuntu / Debian (AWS EC2)
```bash
sudo apt-get update
sudo apt-get install -y python3-venv python3-pip
```

### Criando o ambiente virtual e instalando dependencias
```bash
cd grpc_naming
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### (Opcional) Regerar os stubs `.proto`
Os arquivos em `generated/` ja estao versionados para uso imediato. Caso edite algum `.proto`, execute:
```bash
./generate_protos.sh
```

---

## Execucao local (1 maquina, 4 terminais)

Ative o ambiente virtual em cada terminal (`source grpc_naming/.venv/bin/activate`):

```bash
# Terminal 1 — Servico de Nomes (porta 5678)
cd grpc_naming
python3 naming_server.py

# Terminal 2 — Servico 1: Conversor de Unidades (porta 50051)
cd grpc_naming
python3 unit_converter_server.py

# Terminal 3 — Servico 2: Calculadora e Estatistica (porta 50052)
cd grpc_naming
python3 calculator_server.py

# Terminal 4 — Cliente (demonstracao completa)
cd grpc_naming
python3 client.py --demo
```

### Exemplos de uso do cliente via CLI ou menu interativo
```bash
# Menu interativo
python3 client.py

# Chamadas diretas aos servicos (descobertos via Lookup)
python3 client.py units
python3 client.py convert 100 C F
python3 client.py convert 2.5 GB MB
python3 client.py calc pow 2 10
python3 client.py calc sqrt 144
python3 client.py stats 10 20 30 40 50

# Operacoes diretas no Servico de Nomes
python3 client.py lookup UnitConverterService
python3 client.py bind MeuServico 127.0.0.1 6000
python3 client.py rebind MeuServico 127.0.0.1 6001
python3 client.py unbind MeuServico
```

---

## Execucao distribuida (maquinas diferentes / AWS EC2)

1. Libere no **Security Group** (ou firewall) as portas TCP utilizadas:
   - `5678`: Servico de Nomes
   - `50051`: `UnitConverterService`
   - `50052`: `CalculatorService`
2. Ao iniciar cada servidor em maquinas diferentes, informe `--ns-host <IP_NAMING_SERVICE>` e (opcionalmente) `--advertise-host <IP_DESTA_MAQUINA>` para que o Servico de Nomes registre o IP acessivel pelos clientes.

Exemplo com 3 ou 4 maquinas (supondo Servico de Nomes em `172.31.10.10`, Conversor em `172.31.10.20` e Calculadora em `172.31.10.30`):

```bash
# Maquina 1 (172.31.10.10) — Servico de Nomes
python3 naming_server.py --port 5678

# Maquina 2 (172.31.10.20) — Conversor de Unidades
python3 unit_converter_server.py \
  --ns-host 172.31.10.10 --ns-port 5678 \
  --advertise-host 172.31.10.20 --port 50051

# Maquina 3 (172.31.10.30) — Calculadora e Estatistica
python3 calculator_server.py \
  --ns-host 172.31.10.10 --ns-port 5678 \
  --advertise-host 172.31.10.30 --port 50052

# Maquina 4 (Cliente) — descobre ambos os servicos dinamicamente
python3 client.py --ns-host 172.31.10.10 --ns-port 5678 --demo
```

> **Migracao / `Rebind`**: se um servico for movido para outra maquina ou porta e iniciado novamente, o servidor detecta o nome ja registrado e executa `Rebind` automaticamente (a menos que `--no-rebind` seja passado). Ao encerrar com `Ctrl+C` (`SIGINT`/`SIGTERM`), o servidor executa `Unbind` automaticamente.

---

## Testes automatizados

A suite `test_naming_service.py` valida todas as operacoes do Servico de Nomes (`Bind`, `Lookup`, `Rebind`, `Unbind`, concorrencia e casos de borda) e sobe 3 processos separados para testar a integracao completa:

```bash
cd grpc_naming
python3 -m unittest test_naming_service.py -v
```

## Variaveis de ambiente opcionais

| Variavel | Padrao | Descricao |
| --- | --- | --- |
| `GRPC_NS_BIND` | `[::]` | Interface de escuta do Servico de Nomes |
| `GRPC_NS_HOST` | `127.0.0.1` | Host do Servico de Nomes usado por servidores e cliente |
| `GRPC_NS_PORT` | `5678` | Porta do Servico de Nomes |
| `GRPC_UNIT_CONVERTER_NAME` | `UnitConverterService` | Nome logico do Conversor de Unidades |
| `GRPC_UNIT_CONVERTER_PORT` | `50051` | Porta padrao do Conversor de Unidades |
| `GRPC_CALCULATOR_NAME` | `CalculatorService` | Nome logico da Calculadora |
| `GRPC_CALCULATOR_PORT` | `50052` | Porta padrao da Calculadora |
| `GRPC_RPC_TIMEOUT` | `5.0` | Timeout (em segundos) das chamadas RPC |
