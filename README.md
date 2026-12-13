# Inteligência documental

Aplicação RAG para consultar documentos indexados e conferir as referências que acompanham uma resposta. A interface exibe os trechos recuperados antes do primeiro token, permitindo comparar a resposta com a evidência usada pelo modelo.

## Arquitetura

O backend FastAPI usa Docling para extrair texto, divide o conteúdo em trechos e persiste representações vetoriais no PostgreSQL com pgvector. A recuperação pode usar similaridade, texto completo, fusão de rankings ou relações entre entidades. O frontend Next.js com React, TypeScript, Zustand e D3 recebe eventos SSE e permite abrir o trecho ou localizá-lo no grafo.

```mermaid
flowchart TD
    D[Documento] --> P[Extração e segmentação]
    P --> V[PostgreSQL e pgvector]
    Q[Pergunta] --> R[Recuperação híbrida]
    V --> R
    R --> S[Fontes numeradas]
    S --> M[Ollama ou API compatível]
    M --> T[Tokens via SSE]
    T --> A[Conferência de referências]
    S --> A
    A --> U[Interface e avisos]
```

## Mudanças da adaptação

O prompt solicita português brasileiro, numera os trechos e orienta o modelo a declarar quando faltarem evidências. O backend recompõe os tokens e compara os marcadores numéricos com a lista do turno. A interface mostra alertas para referências inexistentes, ausentes e consultas sem fontes. A abertura da aplicação, os atalhos de consulta e os rótulos de fonte foram adaptados para português. Parte dos controles avançados continua em inglês.

Por exemplo, se a busca devolver dois trechos e a resposta contiver `[1]` e `[8]`, o cliente recebe o seguinte evento antes de `done`.

```json
{"type":"references","status":"invalid","valid":[1],"invalid":[8]}
```

`matched` significa que os índices citados existem. A verificação é estrutural. Avaliar se o trecho sustenta a afirmação exige leitura humana. A resposta continua visível mesmo quando há alerta.

## Instalação e configuração

Para executar a pilha completa, use Docker Compose v2 em um terminal POSIX.

```sh
git clone https://github.com/ocezao/inteligencia-documental.git
cd inteligencia-documental
cp .env.example .env
```

Troque `DB_PASSWORD` por uma senha local, preencha `API_AUTH_TOKEN` e confirme `PUBLIC_API_URL` e `ALLOWED_ORIGINS`. Use valores aleatórios seguros para URL, por exemplo a saída de `python -c "import secrets; print(secrets.token_urlsafe(32))"`, gerando um valor por campo. O Compose de produção exige o token. Configure `OLLAMA_BASE_URL` para um serviço alcançável pelo backend, ou selecione um provedor de API na interface.

```sh
docker compose -f docker-compose.prod.yml up --build -d
curl http://localhost:8000/api/health
```

Abra http://localhost:3000, informe o token em configurações de conexão e escolha os modelos. Envie um Markdown sintético com o texto “O prazo de análise é de dez dias”. Pergunte “Qual é o prazo de análise?” e abra a fonte citada. A primeira indexação local pode baixar modelos.

## Validação

Com Python 3.12 e Node.js 24, a suíte do backend registrou 48 testes aprovados. Seis cobrem a conferência de referências, incluindo uma citação quebrada entre tokens com recuperação, banco e modelo simulados. O frontend passou na checagem de tipos, no build de produção e no `npm audit` após a atualização para Next.js 16 e React 19, com zero alertas reportados naquele lockfile.

Para repetir as verificações em terminais POSIX, parta da raiz do repositório.

```sh
cd backend
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest tests -q
cd ../frontend
npm ci
npm run typecheck
npm run build
npm audit
```

No ensaio local, as dependências pesadas Docling e Sentence Transformers foram dispensadas pelos testes. A execução integrada com banco, parser, modelos e contêineres requer validação adicional. O token de acesso é compartilhado. Restrinja a rede e os destinos de API configuráveis, use documentos autorizados e revise a política de retenção das conversas.

## Origem, licença e manutenção

Adaptação independente de [omersx/RagUi](https://github.com/omersx/RagUi), a partir do [commit 3ea5637](https://github.com/omersx/RagUi/commit/3ea5637b39ac8adc266c3efb21961dc289f98411). O histórico da branch de origem e o aviso de copyright de RagUi contributors estão preservados. Distribuição sob a [licença MIT](LICENSE). Ao redistribuir cópias ou partes substanciais, inclua o aviso de copyright e o texto da licença.

**Mantenedor da adaptação** — Cesar Augusto Machado · [GitHub](https://github.com/ocezao) · [LinkedIn](https://www.linkedin.com/in/cesarmachadoia/)

Desenvolvimento assistido por IA. As mudanças desta versão estão descritas acima e registradas nos commits posteriores à base original.
