# Makefile para executar e comparar as versoes single-thread e multithread.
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

-include .env

PYTHON ?= python3
FX_HOST ?= 127.0.0.1
FX_BIND_HOST ?= 0.0.0.0
FX_PORT ?= 5678

export FX_HOST
export FX_BIND_HOST
export FX_PORT

PAIR ?= USDBRL
SIDE ?= buy
NOTIONAL ?= 10000
AMOUNT ?= 25000
TRADE_DATE ?= 2026-09-18
REQUESTS ?= 1000
CONCURRENCY ?= 20
REPETITIONS ?= 5
SEED ?= 42

SSH_KEY_PATH ?=
SSH_USER ?= ubuntu
SSH_REMOTE_DIR ?= /home/$(SSH_USER)/client_server
SSH_HOST_1 ?=
SSH_HOST_2 ?=
SSH_HOST_3 ?=
SSH_HOST_4 ?=
SSH_HOST_5 ?=
SSH_HOST_6 ?=
SSH_HOSTS := $(SSH_HOST_1) $(SSH_HOST_2) $(SSH_HOST_3) $(SSH_HOST_4) $(SSH_HOST_5) $(SSH_HOST_6)
DEPLOY_FILES := README.md Makefile .env.example $(wildcard .env) $(wildcard *.py)

.PHONY: help server server-single server-multi examples market quote quote-eur convert-cny settlement test-all benchmark-single benchmark-server-multi benchmark-multi deploy deploy-all deploy-1 deploy-2 deploy-3 deploy-4 deploy-5 deploy-6 check-deploy-config compile test-client clean

help:
	@echo "Targets disponiveis:"
	@echo "  make server              Alias para server-multi"
	@echo "  make server-single       Inicia o servidor single-thread da ASR4"
	@echo "  make server-multi        Inicia o servidor multithread da ASR5"
	@echo "  make examples            Mostra exemplos de requisicao JSON"
	@echo "  make market              Lista pares e quantidade de ticks"
	@echo "  make quote               Faz cotacao; aceita PAIR, SIDE e NOTIONAL"
	@echo "  make quote-eur           Faz uma cotacao EURBRL de exemplo"
	@echo "  make convert-cny         Converte CNYBRL de exemplo"
	@echo "  make settlement          Calcula D+2; aceita TRADE_DATE"
	@echo "  make test-all            Executa os testes manuais principais"
	@echo "  make benchmark-single    Benchmark com cliente single-thread"
	@echo "  make benchmark-server-multi  Benchmark com cliente single e servidor multi"
	@echo "  make benchmark-multi     Benchmark com cliente multithread"
	@echo "  make deploy-all          Copia o projeto para as seis maquinas"
	@echo "  make deploy-N            Copia o projeto para a maquina N, de 1 a 6"
	@echo "  make compile             Valida sintaxe dos arquivos Python"
	@echo "  make test-client         Executa os testes do cliente"
	@echo "  make clean               Remove caches locais do Python"
	@echo ""
	@echo "Variaveis:"
	@echo "  FX_HOST=$(FX_HOST)           destino usado pelo cliente"
	@echo "  FX_BIND_HOST=$(FX_BIND_HOST)       interface usada pelo servidor"
	@echo "  FX_PORT=$(FX_PORT)                porta TCP usada pelos dois"
	@echo "  PAIR=$(PAIR) SIDE=$(SIDE) NOTIONAL=$(NOTIONAL)"
	@echo "  REQUESTS=$(REQUESTS) CONCURRENCY=$(CONCURRENCY) REPETITIONS=$(REPETITIONS) SEED=$(SEED)"
	@echo ""
	@echo "Exemplo local:"
	@echo "  make server"
	@echo "  make test-all"
	@echo ""
	@echo "Exemplo AWS:"
	@echo "  make test-all FX_HOST=172.31.10.20"

server: server-multi

server-single:
	$(PYTHON) server_single_thread.py

server-multi:
	$(PYTHON) server_multi_thread.py

examples:
	$(PYTHON) client_multi_thread.py --examples

market:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client_multi_thread.py market

quote:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client_multi_thread.py quote --pair $(PAIR) --side $(SIDE) --notional $(NOTIONAL)

quote-eur:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client_multi_thread.py quote --pair EURBRL --side sell --notional 5000

convert-cny:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client_multi_thread.py convert --pair CNYBRL --amount $(AMOUNT)

settlement:
	FX_HOST=$(FX_HOST) FX_PORT=$(FX_PORT) $(PYTHON) client_multi_thread.py settlement --trade-date $(TRADE_DATE)

test-all: market quote quote-eur convert-cny settlement

benchmark-single:
	$(PYTHON) benchmark.py --scenario single-single --client-mode single --requests $(REQUESTS) --repetitions $(REPETITIONS) --seed $(SEED)

benchmark-server-multi:
	$(PYTHON) benchmark.py --scenario server-multi --client-mode single --requests $(REQUESTS) --repetitions $(REPETITIONS) --seed $(SEED)

benchmark-multi:
	$(PYTHON) benchmark.py --scenario multi-multi --client-mode multi --requests $(REQUESTS) --concurrency $(CONCURRENCY) --repetitions $(REPETITIONS) --seed $(SEED)

check-deploy-config:
	@test -n "$(SSH_KEY_PATH)" || (echo "Defina SSH_KEY_PATH no .env" && exit 1)
	@test -f "$(SSH_KEY_PATH)" || (echo "Chave SSH nao encontrada: $(SSH_KEY_PATH)" && exit 1)
	@test -n "$(SSH_USER)" || (echo "Defina SSH_USER no .env" && exit 1)
	@test -n "$(SSH_REMOTE_DIR)" || (echo "Defina SSH_REMOTE_DIR no .env" && exit 1)

deploy: check-deploy-config
	@test -n "$(SSH_HOST)" || (echo "Defina SSH_HOST ou use deploy-1 ate deploy-6" && exit 1)
	ssh -i "$(SSH_KEY_PATH)" "$(SSH_USER)@$(SSH_HOST)" "mkdir -p '$(SSH_REMOTE_DIR)'"
	scp -i "$(SSH_KEY_PATH)" $(DEPLOY_FILES) "$(SSH_USER)@$(SSH_HOST):$(SSH_REMOTE_DIR)/"

deploy-all: check-deploy-config
	@for host in $(SSH_HOSTS); do \
		test -n "$$host" || (echo "Defina os seis SSH_HOST_N no .env" && exit 1); \
		$(MAKE) --no-print-directory deploy SSH_HOST="$$host" || exit 1; \
	done

deploy-1:
	@$(MAKE) --no-print-directory deploy SSH_HOST="$(SSH_HOST_1)"

deploy-2:
	@$(MAKE) --no-print-directory deploy SSH_HOST="$(SSH_HOST_2)"

deploy-3:
	@$(MAKE) --no-print-directory deploy SSH_HOST="$(SSH_HOST_3)"

deploy-4:
	@$(MAKE) --no-print-directory deploy SSH_HOST="$(SSH_HOST_4)"

deploy-5:
	@$(MAKE) --no-print-directory deploy SSH_HOST="$(SSH_HOST_5)"

deploy-6:
	@$(MAKE) --no-print-directory deploy SSH_HOST="$(SSH_HOST_6)"

compile:
	$(PYTHON) -m py_compile client_single_thread.py client_multi_thread.py server_single_thread.py server_multi_thread.py constCS.py benchmark.py

test-client:
	$(PYTHON) -m unittest -v test_client_multi_thread.py

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
