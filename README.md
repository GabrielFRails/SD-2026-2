# Sistemas Distribuidos 2026-2

- **Cliente-Servidor TCP (ASR4 e ASR5)**: [`client_server/`](client_server/) — implementacoes single-thread (ASR4) e multithread (ASR5), diferenciadas pelo sufixo dos arquivos. Consulte o README do diretorio para instrucoes de execucao e benchmark.
- **Servico de Nomes e Servicos Remotos com gRPC (ASR11)**: [`grpc_naming/`](grpc_naming/) — Servico de Nomes (`Bind`, `Lookup`, `Rebind`, `Unbind`), dois servicos de aplicacao remotos (`UnitConverterService` e `CalculatorService`) e cliente com descoberta dinamica em gRPC. Consulte [`grpc_naming/README.md`](grpc_naming/README.md) para instalacao e execucao local ou em multiplas maquinas.
