# Cesta Básica Maceió — Pipeline ETL (Arquitetura Medalhão + NLP)

Pipeline de Engenharia de Dados em Python, DuckDB e SQL para ingestão, padronização, filtragem semântica por NLP, clusterização de preços e consolidação da Cesta Básica de Maceió/AL segundo o **Decreto-Lei nº 399/1938 — Região 2 (Nordeste)**.

> Repositório público e reprodutível (sem credenciais de produção) integrado ao projeto analítico [`cesta-basica-maceio-analytics`](https://github.com/juniorh0landa/cesta-basica-maceio-analytics).

## Resumo do Projeto (Portfólio)

- **Contexto:** Construção de um pipeline de dados públicos para acompanhar o custo real da Cesta Básica em Maceió/AL a partir de notas fiscais eletrônicas (API Economiza Alagoas / SEFAZ-AL).
- **Problema resolvido:** Dados brutos de NFC-e trazem descrições heterogêneas, embalagens coletivas e itens derivados/ruído; o pipeline automatiza ingestão, padronização de unidades, filtragem semântica por NLP, clusterização de preços e consolidação legal (Decreto-Lei nº 399/1938 — Região 2).
- **Tecnologias utilizadas:** Python 3.12, Pandas, PyArrow (Parquet), DuckDB, SQL, Pydantic, Apache Airflow, Docker, `uv`, `pytest` e `ruff`.
- **Participação na solução:** Idealização da arquitetura Medalhão, implementação completa das camadas Bronze, Silver e Gold, modelagem do catálogo legal, escrita da DAG no Airflow e suíte de testes unitários.
- **Resultados obtidos:** Pipeline reprodutível em 3 camadas com amostra estratificada offline (217 registros reais), remoção automática de outliers via IQR, séries mensais com intervalo de confiança (IC 95%) e base georreferenciada pronta para análise espacial.

## Arquitetura Medalhão

```mermaid
flowchart LR
    API["API SEFAZ-AL<br/>(Economiza Alagoas, IBGE 2704302)"] --> B["Camada Bronze<br/>(Parquet bruto, 23 colunas)"]
    B --> S["Camada Silver<br/>(NLP stopwords + clusterização por preço + unidades + outliers)"]
    S --> G["Camada Gold<br/>(DuckDB / SQL: métricas mensais e IC)"]
```

## Status das Camadas

- [x] **Camada Bronze** (`src/cesta_etl/bronze/ingest_sefaz.py` + `dags/dag_ingestao_sefaz.py`)
  - Coleta paginada na API pública da SEFAZ-AL (`codigoIBGE=2704302`).
  - Validação estrita de parâmetros e token via **Pydantic** (`SefazQueryConfig`).
  - Persistência padronizada em **Apache Parquet** com exatamente 23 colunas canônicas (`BRONZE_COLUMNS`).
  - Amostra offline estratificada em `data/sample/bronze_sample.parquet` (217 registros reais anonimizados de Maceió).
  - Orquestração pronta para **Apache Airflow** (`dag_ingestao_sefaz.py`) e execução via **Docker** (`Dockerfile`, `docker-compose.yml`).
- [x] **Camada Silver** (`src/cesta_etl/silver/nlp_cleaner.py` + `src/cesta_etl/silver/pipeline.py`)
  - Tokenização sem *stopwords* (`de`, `da`, `do`, `com`, etc.), descarte de embalagens coletivas (`CX`, `FD`, `FDO*`) e extração de gramatura/volume (`200g`, `250g`, `900ml`, `1L`).
  - Clusterização 1D em `log1p(preco_padronizado)` + *scoring* semântico para eliminar derivados/ruídos (`molho de tomate`, `osso do patinho`, `margarina`, `kit feijoada`) e corte robusto de outliers via **IQR**.
- [x] **Camada Gold** (`src/cesta_etl/gold/aggregate_duckdb.py`)
  - Filtro legal do **Decreto-Lei nº 399/1938 — Região 2** (exclui Batata `consumo_mensal = 0.0`).
  - Agregações mensais em **DuckDB/SQL** (`gold_itens_mensal.parquet` e `gold_cesta_mensal.parquet`) com mínimo, mediana, média, máximo e **IC 95%**.
  - Base espacial georreferenciada por estabelecimento/bairro (`gold_espacial_krigagem.parquet`, com filtro de coordenadas válidas em Maceió) pronta para **Krigagem** em [`cesta-basica-maceio-analytics`](https://github.com/juniorh0landa/cesta-basica-maceio-analytics).

## Estrutura do Projeto

```text
cesta-basica-maceio-etl/
├── dags/
│   └── dag_ingestao_sefaz.py      # DAG Airflow diária (America/Sao_Paulo)
├── data/
│   └── sample/
│       └── bronze_sample.parquet  # Amostra offline (217 linhas, 23 colunas)
├── src/cesta_etl/
│   ├── config.py                  # Catálogo Decreto-Lei 399/1938 e schema Bronze
│   ├── bronze/
│   │   └── ingest_sefaz.py        # Extração paginada, normalização e Parquet
│   ├── silver/
│   │   ├── nlp_cleaner.py         # Tokenização, gramatura, clusterização e ruído
│   │   └── pipeline.py            # Padronização e corte de outliers (IQR)
│   └── gold/
│       └── aggregate_duckdb.py    # Agregações DuckDB/SQL, IC 95% e base espacial
├── tests/
│   ├── test_bronze.py             # Testes unitários Bronze (pytest)
│   ├── test_silver.py             # Testes unitários Silver (pytest)
│   └── test_gold.py               # Testes unitários Gold (pytest)
├── .env.example                   # Variáveis de ambiente (sem segredos)
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

## Como Executar Localmente (`uv`)

1. Copie o arquivo de exemplo de variáveis de ambiente:

```bash
cp .env.example .env
```

2. Instale as dependências e execute os testes + linter:

```bash
uv sync --python 3.12 --extra dev
uv run pytest -v
uv run ruff check src tests dags
```

3. Execute a ingestão Bronze (requer `SEFAZ_APP_TOKEN` válido no `.env`):

```bash
uv run python -m cesta_etl.bronze.ingest_sefaz --date 2026-12-27
```

## Execução com Docker

```bash
docker compose build
docker compose run --rm etl pytest -v
```
