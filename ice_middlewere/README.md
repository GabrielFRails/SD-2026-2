# Middleware ZeroC Ice — Multiplataforma (Python e Java)

Com base na interface Slice compartilhada em [`Printer.ice`](Printer.ice) (originalmente baseada no Exemplo 3.21 do livro de Maarten van Steen), este diretório implementa a comunicação cliente-servidor entre **Python** e **Java** (ASR08).

## Operações da interface `Demo::Printer`

- `printString(string s)`: imprime e retorna a string concatenada com `*`.
- `printUpperCase(string s)`: imprime e retorna a string em maiúsculas.
- `countCharacters(string s)`: retorna a quantidade de caracteres da string.

## Pré-requisitos

### No Ubuntu
```bash
wget "https://download.zeroc.com/ice/3.7/ubuntu24.04/ice-repo-3.7-nightly_1.0.0_all.deb" -O ice-repo.deb
sudo dpkg -i ice-repo.deb
rm ice-repo.deb
sudo apt-get update
sudo apt-get install python3-zeroc-ice libzeroc-ice3.7-java zeroc-ice-compilers default-jdk
```
> Caso utilize Ice 3.8 no Ubuntu, substitua pelos pacotes equivalentes (`ice-repo-3.8`, `libzeroc-ice3.8-java`).

### No Amazon Linux 2023
```bash
sudo dnf install https://download.zeroc.com/ice/3.7/amzn2023/ice-repo-3.7.amzn2023.noarch.rpm
sudo dnf install python3-ice ice-compilers java-17-amazon-corretto-devel
```
Para obter o JAR do Ice para Java (quando não instalado via `apt`):
```bash
cd ice_middlewere/java
curl -LO https://repo1.maven.org/maven2/com/zeroc/ice/3.7.10/ice-3.7.10.jar
```

## Gerando stubs e compilando

### Python
Se alterar `Printer.ice`, regenere o binding Python dentro de `ice_middlewere/`:
```bash
slice2py Printer.ice
```

### Java
Dentro de `ice_middlewere/java/`:
```bash
# 1. Gerar as classes Java a partir da mesma interface Slice
slice2java ../Printer.ice

# 2. Compilar (use o JAR do sistema em /usr/share/java/ice.jar ou o ice-3.7.10.jar baixado)
ICE_JAR=/usr/share/java/ice.jar   # ou: ICE_JAR=./ice-3.7.10.jar
javac -cp ".:$ICE_JAR" Demo/*.java PrinterI.java Server.java Client.java
```

## Execução dos cenários multiplataforma (ASR08)

Por padrão, os servidores escutam na porta `5678` e os clientes conectam em `localhost:5678`. Para executar em máquinas diferentes, informe o IP do servidor como argumento (`<HOST>`).

### Cenário 1: Cliente em Python e Servidor em Java

1. Inicie o **servidor Java** (em `ice_middlewere/java/`):
```bash
java -cp ".:$ICE_JAR" Server
```

2. Execute o **cliente Python** (em `ice_middlewere/`):
```bash
python3 client.py
# Ou com servidor remoto:
python3 client.py <IP_DO_SERVIDOR> 5678
```

### Cenário 2: Cliente em Java e Servidor em Python

1. Inicie o **servidor Python** (em `ice_middlewere/`):
```bash
python3 server.py
```

2. Execute o **cliente Java** (em `ice_middlewere/java/`):
```bash
java -cp ".:$ICE_JAR" Client
# Ou com servidor remoto:
java -cp ".:$ICE_JAR" Client <IP_DO_SERVIDOR> 5678
```
