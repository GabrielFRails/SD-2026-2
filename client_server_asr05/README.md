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

## Notas da implementação (todo)