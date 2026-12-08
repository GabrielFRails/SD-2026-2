# ASR12 — Comparação entre Web Services RESTful e gRPC

Este diretório reúne os dois projetos de referência da disciplina — **RESTful** ([`professorfabio/RESTful-WS-Example`](https://github.com/professorfabio/RESTful-WS-Example.git)) e **gRPC** ([`professorfabio/gRPC-WS-Example`](https://github.com/professorfabio/gRPC-WS-Example.git)) — adaptados apenas no arquivo `const.py` para permitir execução local configurável via variáveis de ambiente, acompanhados de scripts de verificação funcional ([`verify_examples.py`](verify_examples.py)) e benchmark empírico ([`benchmark.py`](benchmark.py)), além da análise comparativa completa solicitada na **ASR12**.

---

## Sumário

1. [Estrutura dos Arquivos](#1-estrutura-dos-arquivos)
2. [Comparação das Implementações de Referência (RESTful vs gRPC)](#2-comparação-das-implementações-de-referência-restful-vs-grpc)
   - [2.1 Modelo de Programação](#21-modelo-de-programação)
   - [2.2 Eficiência (Análise Teórica e Benchmark Empírico)](#22-eficiência-análise-teórica-e-benchmark-empírico)
   - [2.3 Modularidade](#23-modularidade)
   - [2.4 Manutenibilidade e Evolução de Contrato](#24-manutenibilidade-e-evolução-de-contrato)
   - [2.5 Abertura (Openness) e Interoperabilidade](#25-abertura-openness-e-interoperabilidade)
   - [2.6 Transparência de Distribuição](#26-transparência-de-distribuição)
   - [2.7 Quadro-Resumo Comparativo](#27-quadro-resumo-comparativo)
3. [Comparação Ampla: Adequação de RESTful e gRPC em Sistemas Distribuídos](#3-comparação-ampla-adequação-de-restful-e-grpc-em-sistemas-distribuídos)
   - [3.1 APIs para Aplicações de Usuário Final (Frontend)](#31-apis-para-aplicações-de-usuário-final-frontend)
   - [3.2 APIs para Interação entre Serviços (Backend / Microsserviços)](#32-apis-para-interação-entre-serviços-backend--microsserviços)
   - [3.3 Padrão Híbrido na Indústria (API Gateway / BFF)](#33-padrão-híbrido-na-indústria-api-gateway--bff)
   - [3.4 Fatores Gerais para Decisão Arquitetural](#34-fatores-gerais-para-decisão-arquitetural)
4. [Como Executar os Exemplos e o Benchmark](#4-como-executar-os-exemplos-e-o-benchmark)

---

## 1. Estrutura dos Arquivos

```text
rest_vs_grpc/
├── README.md                             # Esta análise comparativa (ASR12) + guia de execução
├── requirements.txt                      # Dependências Python (flask, requests, grpcio, grpcio-tools)
├── verify_examples.py                    # Execução automatizada ponta a ponta dos dois exemplos
├── benchmark.py                          # Benchmark empírico (payload, latência, throughput e concorrência)
├── restful/                              # Baseado em professorfabio/RESTful-WS-Example
│   ├── const.py
│   ├── EmployeeService.py
│   └── EmployeeServiceClient.py
└── grpc/                                 # Baseado em professorfabio/gRPC-WS-Example
    ├── protos/
    │   └── EmployeeService.proto
    └── python/
        ├── const.py
        ├── EmployeeService.py
        ├── EmployeeClient.py
        ├── EmployeeService_pb2.py        # Gerado por grpc_tools.protoc
        └── EmployeeService_pb2_grpc.py   # Gerado por grpc_tools.protoc
```

---

## 2. Comparação das Implementações de Referência (RESTful vs gRPC)

Ambos os repositórios implementam o mesmo domínio de aplicação distribuída: um serviço de cadastro de funcionários (`EmployeeService`) mantido em memória (`empDB`) com operações de criação, consulta por ID, listagem completa, atualização e remoção.

### 2.1 Modelo de Programação

A diferença mais fundamental entre as duas implementações reside no **estilo de interface** (explicitamente apontado no `README.md` do repositório gRPC: *"generic interfaces (i.e., RESTful) and application-specific interfaces"*):

- **RESTful (`restful/EmployeeService.py` e `restful/EmployeeServiceClient.py`) — Orientado a Recursos com Interface Uniforme (Genérica):**
  - A modelagem gira em torno de **substantivos (recursos)** identificados por URIs (`/empdb/employee` e `/empdb/employee/<empId>`).
  - As ações são expressas pelo conjunto fixo de **verbos HTTP** (`GET`, `POST`, `PUT`, `DELETE`) mapeados por decoradores `@app.route(...)` do Flask.
  - A representação dos dados trafega em **JSON** textual sem validação formal de esquema.
  - O cliente (`requests`) constrói URLs por concatenação manual de strings (`api_base_url + '/201'`), envia dicionários Python serializados em JSON e desserializa a resposta com `response.json()`.

- **gRPC (`grpc/protos/EmployeeService.proto`, `grpc/python/EmployeeService.py` e `grpc/python/EmployeeClient.py`) — Orientado a Procedimentos Remotos (RPC) com Interface Específica (*Contract-First*):**
  - O desenvolvimento começa por uma **IDL (Interface Definition Language)** em Protocol Buffers (`proto3`), que declara explicitamente o serviço (`service EmployeeService`), cada operação com nome específico de domínio (`CreateEmployee`, `GetEmployeeDataFromID`, `UpdateEmployeeTitle`, `DeleteEmployee`, `ListAllEmployees`) e os tipos exatos das mensagens (`EmployeeData`, `EmployeeID`, `EmployeeTitleUpdate`, `StatusReply`, `EmptyMessage`, `EmployeeDataList`).
  - O compilador `protoc` gera automaticamente código de serialização (`EmployeeService_pb2.py`) e os *stubs* de cliente e esqueleto de servidor (`EmployeeService_pb2_grpc.py`).
  - No servidor, a lógica de negócio implementa uma subclasse do contrato (`class EmployeeServer(EmployeeService_pb2_grpc.EmployeeServiceServicer)`).
  - No cliente, abre-se um canal (`grpc.insecure_channel`) e instancia-se `EmployeeServiceStub(channel)`, permitindo invocar operações remotas com sintaxe próxima à de chamadas de método local (`stub.GetEmployeeDataFromID(...)`).

#### Mapeamento Operacional entre os Dois Repositórios

| Operação de Domínio | Implementação RESTful (Flask / HTTP) | Implementação gRPC (Protobuf / HTTP/2) |
| :--- | :--- | :--- |
| Listar funcionários | `GET /empdb/employee` → `getAllEmp()` | `ListAllEmployees(EmptyMessage) -> EmployeeDataList` |
| Consultar por ID | `GET /empdb/employee/<empId>` → `getEmp(empId)` | `GetEmployeeDataFromID(EmployeeID) -> EmployeeData` |
| Criar funcionário | `POST /empdb/employee` (body JSON) → `createEmp()` | `CreateEmployee(EmployeeData) -> StatusReply` |
| Atualizar cargo/nome | `PUT /empdb/employee/<empId>` (body JSON) → `updateEmp(empId)` | `UpdateEmployeeTitle(EmployeeTitleUpdate) -> StatusReply` *(apenas `title`)* |
| Atualizar salário | `PUT /empdb/employee/<empId>/<empSal>` → `updateEmpSal(empId, empSal)` | *(Não implementado no `.proto` original)* |
| Remover funcionário | `DELETE /empdb/employee/<empId>` → `deleteEmp(empId)` | `DeleteEmployee(EmployeeID) -> StatusReply` |

---

### 2.2 Eficiência (Análise Teórica e Benchmark Empírico)

#### Fundamentos de Eficiência

1. **Transporte:** o exemplo RESTful opera sobre **HTTP/1.1** (servidor Werkzeug do Flask + biblioteca `requests`). Além disso, no código original de `EmployeeServiceClient.py`, cada chamada utiliza `requests.get/post/put/delete` diretamente (sem `requests.Session()`), incorrendo em estabelecimento de conexão TCP repetido. O gRPC opera nativamente sobre **HTTP/2**, utilizando **conexão TCP persistente**, **framing binário**, **compressão de cabeçalhos (HPACK)** e **multiplexação de múltiplos streams concorrentes** sobre o mesmo canal sem *head-of-line blocking* na camada HTTP.
2. **Serialização:** o RESTful serializa payloads em **JSON** (texto UTF-8 que repete os nomes das chaves `"id"`, `"name"`, `"title"` em cada registro). O gRPC utiliza **Protocol Buffers**, formato binário compacto que substitui nomes de campos por tags numéricas (*varints*), reduzindo o volume de bytes trafegados e o custo de CPU em parsing/serialização.

#### Resultados Empíricos (`benchmark.py`)

Executando [`benchmark.py`](benchmark.py) localmente (macOS ARM64, Python 3.11.16, Flask 3.1.3, `requests` 2.34.2, `grpcio` 1.86.0, `protobuf` 7.36.2) diretamente contra os dois servidores de referência, obtiveram-se os seguintes resultados:

##### a) Tamanho do Payload Serializado (JSON vs Protocol Buffers)

| Cenário | JSON compacto (B) | JSON formato do serviço Flask (B) | Protobuf binário (B) | Redução vs compacto | Redução vs serviço |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 1 funcionário (`id`, `name`, `title`) | 58 | 74 | **33** | **-43,1%** | **-55,4%** |
| Lista (2 funcionários) | 152 | 164 | **94** | **-38,2%** | **-42,7%** |
| Lista (50 funcionários) | 3.600 | 3.900 | **2.412** | **-33,0%** | **-38,2%** |
| Lista (500 funcionários) | 36.400 | 39.400 | **24.862** | **-31,7%** | **-36,9%** |

##### b) Latência e Throughput Sequencial (300 requisições, 20 de *warmup*)

| Operação / Tecnologia | Média (ms) | Mediana p50 (ms) | p95 (ms) | p99 (ms) | Throughput (req/s) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `GET single` — REST (sem `Session`, cliente original) | 0,499 | 0,477 | 0,644 | 0,772 | 2.003,6 |
| `GET single` — REST (com `Session` / HTTP/1.1 Keep-Alive) | 0,352 | 0,341 | 0,441 | 0,513 | 2.838,8 |
| `GET single` — **gRPC (HTTP/2)** | **0,127** | **0,123** | **0,153** | **0,212** | **7.872,1** |
| `GET all` — REST (sem `Session`, cliente original) | 0,454 | 0,440 | 0,588 | 0,626 | 2.201,2 |
| `GET all` — REST (com `Session` / HTTP/1.1 Keep-Alive) | 0,349 | 0,338 | 0,433 | 0,503 | 2.867,5 |
| `GET all` — **gRPC (HTTP/2)** | **0,127** | **0,123** | **0,153** | **0,213** | **7.865,0** |

##### c) Ciclo CRUD Completo (`Create -> Get -> Update -> Delete`, 100 ciclos = 400 chamadas)

| Tecnologia | Média/ciclo (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Ciclos/s |
| :--- | ---: | ---: | ---: | ---: | ---: |
| REST (sem `Session`) | 1,896 | 1,850 | 2,188 | 2,235 | 527,2 |
| REST (com `Session` Keep-Alive) | 1,463 | 1,414 | 1,706 | 1,771 | 683,5 |
| **gRPC (HTTP/2)** | **0,505** | **0,493** | **0,587** | **0,675** | **1.981,0** |

##### d) Leituras Concorrentes (10 threads × 100 requisições = 1.000 requisições)

| Tecnologia | Média (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Throughput (req/s) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| REST (Keep-Alive, 10 conexões paralelas) | 2,366 | 2,160 | 3,989 | 7,361 | 4.141,3 |
| **gRPC (1 canal HTTP/2 multiplexado)** | **0,749** | **0,728** | **1,021** | **1,205** | **13.129,6** |

> **Nota metodológica:** Nos experimentos locais, o gRPC entregou **~3,6× a 3,9× mais throughput** que o cliente REST original (e **~2,8× a 3,2×** mesmo quando o REST reutiliza conexão com `Session`), além de cauda p99 **~6,1× menor** sob concorrência. Parte desse ganho decorre dos fundamentos do protocolo (HTTP/2 + Protobuf binário), e outra parte reflete a diferença de runtime entre o servidor de desenvolvimento Werkzeug em Python puro (Flask `app.run()`) e o núcleo C/C++ nativo da biblioteca `grpcio`. Mesmo com servidores WSGI/ASGI de produção (como Gunicorn/Uvicorn + orjson), o gRPC tende a manter vantagem em latência, CPU de serialização e largura de banda, especialmente em redes reais de maior latência e payloads estruturados maiores.

---

### 2.3 Modularidade

- **gRPC:** promove **alta modularidade estrutural** por design. O arquivo `protos/EmployeeService.proto` funciona como fronteira formal e independente de linguagem entre cliente e servidor. O servidor agrupa coesamente todas as operações na classe `EmployeeServer`, desacoplando a lógica de negócio do transporte HTTP/2, roteamento e serialização (delegados aos arquivos gerados `*_pb2.py` e `*_pb2_grpc.py`).
- **RESTful:** o exemplo apresenta **modularidade mais baixa** porque concentra em um único arquivo global (`EmployeeService.py`) o roteamento HTTP, o parsing direto de `request.json`, a manipulação do estado `empDB` e a formatação de respostas `jsonify(...)`, sem uma camada de contrato ou DTOs. Embora uma aplicação Flask real possa adotar *Blueprints*, *schemas* Pydantic/Marshmallow e especificação OpenAPI, essa disciplina **não é imposta pela tecnologia**, ficando a cargo do desenvolvedor.

---

### 2.4 Manutenibilidade e Evolução de Contrato

A inspeção linha a linha dos dois repositórios evidencia trade-offs concretos de manutenibilidade:

1. **Detecção de divergências de contrato (tipagem estática vs dinâmica):**
   - No **RESTful**, `EmployeeServiceClient.py` (linha 36) envia `{"id": "301", "name": "Juaríssimo Salvo", "title": "Sr Programmer", "salary": "3000"}` no `POST /empdb/employee`, mas `createEmp()` em `EmployeeService.py` (linhas 63–67) só copia `id`, `name` e `title` — **o campo `salary` é descartado silenciosamente**, sem nenhum erro em tempo de compilação ou execução (verificado em `verify_examples.py`). Além disso, `id` e `salary` são armazenados como strings (`'101'`, `'2000'`), abrindo margem para erros de conversão ao calcular médias salariais.
   - No **RESTful**, `updateEmpSal` define a rota `PUT /empdb/employee/<empId>/<empSal>` misturando valor de atributo na URL (anti-padrão REST), e o cliente (linha 31) ainda envia `json=update` no corpo sem que o servidor o utilize.
   - No **gRPC**, a tipagem é verificada pelo contrato (`uint32 id`, `string name`, `string title`). Se um cliente tentar passar um campo inexistente no construtor de `EmployeeData(...)`, o Python lança imediatamente `TypeError`/`ValueError` em vez de descartar o dado silenciosamente.
2. **Custo de evolução de interface:**
   - No **gRPC**, adicionar o campo `salary` ou permitir atualizar `name` além de `title` (hoje restrito a `UpdateEmployeeTitle`) exige editar `EmployeeService.proto`, recompilar os stubs com `protoc` e redistribuí-los para cliente e servidor — maior cerimônia de build, mas com garantias fortes de compatibilidade retroativa (*backward/forward compatibility*) via números de campo (tags) no Protobuf.
   - Note-se também um detalhe real no `.proto` do repositório: as linhas 3–6 mantêm opções copiadas de outro exemplo (`option java_package = "io.grpc.examples.iotservice";`, `IoTServiceProto`), mostrando que artefatos de contrato exigem governança cuidadosa para não acumular dívida técnica.
3. **Tratamento de erros nos exemplos:**
   - Ambos os exemplos contêm falhas didáticas ilustrativas: no RESTful, `abort` é importado (linha 9) mas nunca chamado — `getEmp` e `updateEmp` retornam `200 OK` com lista vazia `[]` para IDs inexistentes, `deleteEmp` retorna `200 OK` com `{'response': 'Failure'}` e `updateEmpSal` dispara `IndexError` (HTTP 500) se o ID não existir.
   - No gRPC, `GetEmployeeDataFromID` e `UpdateEmployeeTitle` também fazem `usr[0]` sem verificar existência (resultando em `StatusCode.UNKNOWN`), e `DeleteEmployee` retorna `StatusReply(status='NOK')` na carga útil em vez de utilizar o mecanismo nativo `context.abort(grpc.StatusCode.NOT_FOUND, ...)`.

---

### 2.5 Abertura (Openness) e Interoperabilidade

- **RESTful (Abertura máxima na Web):**
  - Apoia-se diretamente nos padrões universais da Web (HTTP, URI, JSON). Qualquer cliente HTTP — navegador, `curl`, Postman, scripts shell ou qualquer linguagem de programação — consegue consumir e inspecionar o serviço **sem nenhuma ferramenta de compilação ou SDK específico**.
  - Como contrapartida, sem uma especificação formal (ex.: OpenAPI/Swagger), a descoberta da interface depende de documentação textual externa (como o próprio exercício do `README.md` do repositório solicita).
- **gRPC (Interoperabilidade poliglota forte, porém acoplada ao ferramental):**
  - É uma tecnologia aberta (CNCF) com excelente suporte oficial multilíngue (Python, Go, Java, C++, C#, Node.js, Rust etc.): a partir do mesmo `EmployeeService.proto`, geram-se clientes e servidores interoperáveis em linguagens distintas com garantias de tipo idênticas.
  - Entretanto, sua abertura prática é menor em ambientes heterogêneos públicos: payloads binários não são legíveis por humanos sem o `.proto` (ou *Server Reflection* / ferramentas como `grpcurl` e Postman gRPC), exige infraestrutura compatível com **HTTP/2** ponta a ponta (alguns proxies corporativos antigos fazem downgrade para HTTP/1.1), e **navegadores Web não expõem o controle fino de frames HTTP/2 necessário para gRPC nativo**, exigindo um proxy tradutor (**gRPC-Web** via Envoy ou gateway REST/JSON via `grpc-gateway`).

---

### 2.6 Transparência de Distribuição

Avaliando as dimensões clássicas de transparência em Sistemas Distribuídos:

- **Transparência de Acesso:** é significativamente **maior no gRPC**. Após criar o stub (`stub = EmployeeServiceStub(channel)`), o cliente invoca `stub.CreateEmployee(...)` e `stub.DeleteEmployee(...)` de maneira quase indistinguível de chamadas locais; serialização, framing e transporte ficam ocultos no stub. No **RESTful**, o acesso remoto é completamente explícito: o código do cliente manipula diretamente URLs, verbos HTTP (`requests.get`, `requests.put`, `requests.post`, `requests.delete`), payloads JSON e `response.raise_for_status()`.
- **Transparência de Localização:** em ambos os exemplos ela é inicialmente **baixa**, pois o endereço IP e a porta do servidor estão fixados em `const.py` (`32.195.37.234:5678` no REST e `32.195.37.234:50051` no gRPC). Em produção, ambos alcançam transparência de localização via DNS, *reverse proxies* ou *service discovery* (como um Serviço de Nomes ou registro Consul/Kubernetes), sendo que o REST funciona nativamente com qualquer balanceador HTTP L4/L7 tradicional, enquanto o gRPC — devido à conexão TCP persistente do HTTP/2 — requer balanceamento na camada L7 (consciente de HTTP/2, ex.: Envoy) ou balanceamento no lado do cliente (*client-side load balancing*) para distribuir chamadas entre réplicas.
- **Transparência de Concorrência:** o servidor gRPC explicita o modelo de concorrência via `futures.ThreadPoolExecutor(max_workers=10)`, enquanto o Flask/Werkzeug cria threads por requisição implicitamente. Em ambos os exemplos, a lista global `empDB` é acessada sem sincronização (`threading.Lock`), expondo condições de corrida sob escritas concorrentes.
- **Transparência de Falha:** nenhuma tecnologia oculta falhas de rede completamente (e nem deve ocultar, dado o risco de falhas parciais). O RESTful comunica falhas por códigos de status HTTP (`404`, `500`, `503`) combinados a corpo JSON; o gRPC oferece códigos semânticos padronizados (`NOT_FOUND`, `INVALID_ARGUMENT`, `UNAVAILABLE`, `DEADLINE_EXCEEDED`), além de suporte nativo a **deadlines/timeouts propagáveis**, **cancelamento** e políticas declarativas de *retry*.
- **Transparência de Escalabilidade e Cache:** o modelo *stateless* + semântica de métodos seguros/idempotentes (`GET`) do REST permite que caches intermediários (navegadores, CDNs, proxies reversos usando `ETag`/`Cache-Control`) atendam leituras de forma transparente sem atingir o servidor de origem. No gRPC, todas as chamadas são transportadas como `POST` sobre HTTP/2, anulando o cache HTTP padrão de borda.

---

### 2.7 Quadro-Resumo Comparativo

| Dimensão | RESTful (`RESTful-WS-Example`) | gRPC (`gRPC-WS-Example`) |
| :--- | :--- | :--- |
| **Paradigma / Interface** | Orientado a recursos, interface uniforme (verbos HTTP + URIs) | Orientado a procedimentos (RPC), interface específica de aplicação |
| **Contrato / Tipagem** | Implícito (sem IDL no exemplo; opcional via OpenAPI), tipagem dinâmica | Explícito e obrigatório (`EmployeeService.proto`), tipagem forte estática |
| **Serialização** | JSON (texto UTF-8, legível por humanos) | Protocol Buffers (binário compacto, 31%–55% menor nos testes) |
| **Protocolo de Transporte** | HTTP/1.1 (no exemplo; pode usar HTTP/2 ou HTTP/3) | HTTP/2 obrigatório (multiplexação, HPACK, streaming nativo) |
| **Desempenho (Benchmark Local)** | 2.004–2.839 req/s (seq.); 4.141 req/s (10 threads) | **7.872 req/s** (seq.); **13.130 req/s** (10 threads, p99 ~6× menor) |
| **Transparência de Acesso** | Baixa/Média (URLs, verbos e status HTTP expostos no cliente) | Alta (stub gerado abstrai rede e serialização como chamada local) |
| **Abertura / Ferramentas** | Altíssima (`curl`, navegadores, proxies, depuração imediata) | Alta entre serviços poliglotas, mas exige `protoc` e suporte HTTP/2 |
| **Cache HTTP / CDN** | Nativo (para `GET`, via headers HTTP) | Não nativo (toda chamada usa `POST` HTTP/2) |
| **Streaming** | Limitado (SSE, WebSockets ou polling à parte) | Nativo (unário, *server*, *client* e *bidirectional streaming*) |
| **Curva de Entrada / Build** | Muito baixa (sem compilação de contrato) | Moderada (definição `.proto` + pipeline de geração de código) |

---

## 3. Comparação Ampla: Adequação de RESTful e gRPC em Sistemas Distribuídos

### 3.1 APIs para Aplicações de Usuário Final (Frontend)

Para APIs voltadas a **navegadores Web (SPAs/SSR), aplicativos móveis de consumo geral e integrações públicas de terceiros**, **RESTful (HTTP + JSON)** continua sendo, na grande maioria dos casos, a escolha mais adequada:

- **Compatibilidade nativa com navegadores:** `fetch`/`XMLHttpRequest` consomem REST diretamente, sem proxies extras. O gRPC nativo não roda diretamente no browser, exigindo **gRPC-Web** + proxy (ex.: Envoy), que ainda perde recursos como *client streaming* e *bidirectional streaming*.
- **Cache distribuído e CDNs:** recursos acessados via `GET` beneficiam-se imediatamente de cache no navegador, proxies e CDNs (`Cache-Control`, `ETag`, `304 Not Modified`), reduzindo latência percebida pelo usuário e carga no backend.
- **Baixo acoplamento com clientes externos:** em APIs públicas ou multi-clientes (onde o provedor não controla quando cada cliente será atualizado), a flexibilidade do JSON, a legibilidade humana, a documentação interativa (OpenAPI/Swagger) e a ausência de passo obrigatório de geração de código reduzem drástica e decisivamente o atrito de adoção (*Developer Experience*).
- **Observabilidade e depuração:** requisições podem ser inspecionadas diretamente no Chrome DevTools ou reproduzidas com `curl` sem precisar de arquivos `.proto`.

**Exceção relevante no frontend:** em **aplicativos móveis (Android/iOS)** controlados pela própria organização com forte restrição de banda, bateria ou necessidade de sincronização em tempo real (chat, telemetria, streaming de localização/áudio), o gRPC nativo pode trazer ganhos concretos de eficiência e tipagem compartilhada entre mobile e backend.

### 3.2 APIs para Interação entre Serviços (Backend / Microsserviços)

Para a comunicação interna **serviço-a-serviço (tráfego leste-oeste)** em arquiteturas de microsserviços, **gRPC** destaca-se fortemente:

- **Eficiência em escala (baixa latência e alto throughput):** uma única requisição de usuário pode disparar dezenas de chamadas internas em cascata (*fan-out*). Reduzir o tamanho das mensagens em ~35%–55% e eliminar o overhead de serialização JSON e de múltiplas conexões TCP/HTTP/1.1 tem impacto direto no p99 final e nos custos de CPU/rede do datacenter.
- **Contratos estritos em ambientes poliglotas:** equipes distintas que mantêm serviços em Go, Java, Python, Rust ou C# compartilham o mesmo repositório de arquivos `.proto`, garantindo validação rigorosa de tipos, geração automática de clientes e evolução controlada de versões.
- **Comunicação rica (Streaming):** além do modelo clássico requisição-resposta (unário), o gRPC suporta nativamente *server streaming*, *client streaming* e *bidirectional streaming* sobre o mesmo protocolo — ideal para ingestão de eventos, pipelines de dados, inferência de IA em streaming e replicação interna.
- **Resiliência nativa:** propagação automática de **deadlines** (evitando trabalho desperdiçado quando o cliente já desistiu), cancelamento em cascata, metadados padronizados e excelente integração com *service meshes* modernos (Envoy, Istio, Linkerd).

### 3.3 Padrão Híbrido na Indústria (API Gateway / BFF)

Na prática, as duas tecnologias são **complementares, não mutuamente excludentes**. Uma arquitetura de referência amplamente adotada combina o melhor de ambos os mundos:

```text
[Browser / Mobile / Parceiros Externos]
          │  REST / JSON (ou GraphQL) sobre HTTPS + CDN/Cache
          ▼
  [API Gateway / BFF]  (ex.: Envoy, grpc-gateway, Kong)
          │  gRPC / Protobuf sobre HTTP/2 (interno, baixa latência)
          ▼
[Microsserviço A] ◄── gRPC ──► [Microsserviço B] ◄── gRPC ──► [Microsserviço C]
```

Nesse modelo, clientes externos desfrutam da abertura, cacheabilidade e simplicidade do REST na borda, enquanto o núcleo distribuído beneficia-se da performance, dos contratos rígidos e do streaming do gRPC.

### 3.4 Fatores Gerais para Decisão Arquitetural

Ao optar entre RESTful e gRPC em um projeto real, devem-se ponderar os seguintes fatores:

| Fator de Decisão | Favorece RESTful | Favorece gRPC |
| :--- | :--- | :--- |
| **Quem consome a API** | Navegadores Web, terceiros/parceiros externos, público aberto | Serviços internos da mesma organização, microsserviços, mobile controlado |
| **Requisitos de desempenho** | Latência moderada; gargalo está no banco ou lógica de negócio | Alta vazão (QPS elevado), baixa latência (p99 crítico), tráfego intenso de dados |
| **Padrão de comunicação** | CRUD orientado a recursos, requisição-resposta simples | Operações orientadas a ações/comandos ou streaming bidirecional/contínuo |
| **Necessidade de cache HTTP** | Alta (CDNs, proxies reversos, cache de navegador) | Baixa (dados dinâmicos, mutáveis ou personalizados por chamada) |
| **Governança de contratos e linguagens** | Flexibilidade rápida, prototipagem, schemas dinâmicos | Rigor contratual forte, múltiplos times e múltiplas linguagens (poliglota) |
| **Infraestrutura de rede** | Proxies legados, firewalls restritos a HTTP/1.1, ambiente heterogêneo | Rede controlada com suporte pleno a HTTP/2, Kubernetes, Service Mesh (L7) |
| **Depuração e curva de aprendizado** | Equipe precisa de simplicidade máxima e depuração direta em texto | Equipe confortável com pipeline de build (`protoc`), IDL e ferramentas gRPC |
| **Restrições de banda / dispositivos** | Banda larga convencional | IoT, redes móveis restritas ou comunicação de alto volume entre datacenters |

---

## 4. Como Executar os Exemplos e o Benchmark

A partir da raiz do repositório:

### 1) Criar ambiente virtual e instalar dependências

```bash
python3 -m venv rest_vs_grpc/.venv
source rest_vs_grpc/.venv/bin/activate
pip install -r rest_vs_grpc/requirements.txt
```

### 2) (Opcional) Recompilar os stubs do contrato `.proto`

Os arquivos `EmployeeService_pb2.py` e `EmployeeService_pb2_grpc.py` já estão gerados, mas podem ser regerados com:

```bash
python -m grpc_tools.protoc \
  -Irest_vs_grpc/grpc/protos \
  --python_out=rest_vs_grpc/grpc/python \
  --grpc_python_out=rest_vs_grpc/grpc/python \
  rest_vs_grpc/grpc/protos/EmployeeService.proto
```

### 3) Verificação funcional automatizada (ambos os serviços)

```bash
python rest_vs_grpc/verify_examples.py
```

### 4) Executar manualmente cada serviço (local ou em duas máquinas)

**RESTful:**

```bash
# Terminal 1 (servidor)
cd rest_vs_grpc/restful
REST_PORT=5678 python EmployeeService.py

# Terminal 2 (cliente — defina REST_HOST com o IP do servidor em execução distribuída)
cd rest_vs_grpc/restful
REST_HOST=127.0.0.1 REST_PORT=5678 python EmployeeServiceClient.py
```

**gRPC:**

```bash
# Terminal 1 (servidor)
cd rest_vs_grpc/grpc/python
GRPC_PORT=50051 python EmployeeService.py

# Terminal 2 (cliente — defina GRPC_HOST com o IP do servidor em execução distribuída)
cd rest_vs_grpc/grpc/python
GRPC_HOST=127.0.0.1 GRPC_PORT=50051 python EmployeeClient.py
```

### 5) Executar o benchmark comparativo

```bash
python rest_vs_grpc/benchmark.py
```
