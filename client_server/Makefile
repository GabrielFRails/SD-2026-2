# Makefile para facilitar os testes da ASR4.
#
# Uso local:
#   make server
#   make market
#   make test-all
#
# Uso contra AWS, rodando o cliente contra uma EC2:
#   make market FX_HOST=172.31.10.20
#   make test-all FX_HOST=172.31.10.20
#
# Variaveis principais:
#   FX_HOST      Destino do cliente: IP/host do servidor para onde enviar requisicoes.
#   FX_BIND_HOST Interface em que o servidor escuta. Use 0.0.0.0 para aceitar conexoes externas.
#   FX_PORT      Porta TCP usada pelo cliente e pelo servidor.

PYTHON ?= python3
FX_HOST ?= 127.0.0.1
FX_BIND_HOST ?= 0.0.0.0
FX_PORT ?= 5678

PAIR ?= USDBRL
SIDE ?= buy
NOTIONAL ?= 10000
AMOUNT ?= 25000
TRADE_DATE ?= 2026-09-18

.PHONY: help server examples market quote quote-eur convert-cny settlement test-all compile clean

help:
	@echo "Targets disponiveis:"
	@echo "  make server              Inicia o servidor TCP"
	@echo "  make examples            Mostra exemplos de requisicao JSON"
	@echo "  make market              Lista pares e quantidade de ticks"
	@echo "  make quote               Faz cotacao; aceita PAIR, SIDE e NOTIONAL"
	@echo "  make quote-eur           Faz uma cotacao EURBRL de exemplo"
	@echo "  make convert-cny         Converte CNYBRL de exemplo"
	@echo "  make settlement          Calcula D+2; aceita TRADE_DATE"
	@echo "  make test-all            Executa os testes manuais principais"
	@echo "  make compile             Valida sintaxe dos arquivos Python"
	@echo "  make clean               Remove caches locais do Python"
	@echo ""
	@echo "Variaveis:"
	@echo "  FX_HOST=$(FX_HOST)           destino usado pelo cliente"
	@echo "  FX_BIND_HOST=$(FX_BIND_HOST)       interface usada pelo servidor"
	@echo "  FX_PORT=$(FX_PORT)                porta TCP usada pelos dois"
	@echo "  PAIR=$(PAIR) SIDE=$(SIDE) NOTIONAL=$(NOTIONAL)"
	@echo ""
	@echo "Exemplo local:"
	@echo "  make server"
	@echo "  make test-all"
	@echo ""
	@echo "Exemplo AWS:"
	@echo "  make test-all FX_HOST=172.31.10.20"

server:
	FX_BIND_HOST=$(FX_BIND_HOST) FX_PORT=$(FX_PORT) $(PYTHON) server.py

examples:
	$(PYTHON) client.py --examples

market:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client.py market

quote:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client.py quote --pair $(PAIR) --side $(SIDE) --notional $(NOTIONAL)

quote-eur:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client.py quote --pair EURBRL --side sell --notional 5000

convert-cny:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client.py convert --pair CNYBRL --amount $(AMOUNT)

settlement:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client.py settlement --trade-date $(TRADE_DATE)

test-all: market quote quote-eur convert-cny settlement

compile:
	$(PYTHON) -m py_compile client.py server.py constCS.py

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
