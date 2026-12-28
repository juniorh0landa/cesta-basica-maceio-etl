# Cesta Básica Maceió — Pipeline ETL (Arquitetura Medalhão + NLP)

Pipeline de Engenharia de Dados em Python, DuckDB e SQL para ingestão, padronização, filtragem semântica por NLP, clusterização de preços e consolidação da Cesta Básica de Maceió/AL segundo o **Decreto-Lei nº 399/1938 — Região 2 (Nordeste)**.

> Repositório público e reprodutível (sem credenciais de produção) integrado ao projeto analítico [`cesta-basica-maceio-analytics`](https://github.com/juniorh0landa/cesta-basica-maceio-analytics).

## Arquitetura Medalhão

```mermaid
flowchart LR
    API["API SEFAZ-AL<br/>(Economiza Alagoas, IBGE 2704302)"] --> B["Camada Bronze<br/>(Parquet bruto, 23 colunas)"]
    B --> S["Camada Silver (em construção)<br/>(NLP stopwords + clusterização por preço + unidades + outliers)"]
    S --> G["Camada Gold (em construção)<br/>(DuckDB / SQL: métricas mensais e IC)"]
```

## Status das Camadas

- [x] **Camada Bronze** (`src/cesta_etl/bronze/ingest_sefaz.py` + `dags/dag_ingestao_sefaz.py`)
  - Coleta paginada na API pública da SEFAZ-AL (`codigoIBGE=2704302`).
  - Validação estrita de parâmetros e token via **Pydantic** (`SefazQueryConfig`).
  - Persistência padronizada em **Apache Parquet** com exatamente 23 colunas canônicas (`BRONZE_COLUMNS`).
  - Amostra offline estratificada em `data/sample/bronze_sample.parquet` (217 registros reais anonimizados de Maceió).
  - Orquestração pronta para **Apache Airflow** (`dag_ingestao_sefaz.py`) e execução via **Docker** (`Dockerfile`, `docker-compose.yml`).
- [ ] **Camada Silver** *(próxima etapa)*: tokenização/remoção de stopwords, clusterização por valor para eliminação de derivados/ruídos (ex.: molho de tomate vs. tomate, osso vs. carne), normalização de unidades e remoção de outliers.
- [ ] **Camada Gold** *(próxima etapa)*: agregações mensais em DuckDB/SQL (mínimo, mediana, máximo, intervalo de confiança e comparação com DIEESE).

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
│   └── bronze/
│       └── ingest_sefaz.py        # Extração paginada, normalização e Parquet
├── tests/
│   └── test_bronze.py             # Testes unitários (pytest)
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
