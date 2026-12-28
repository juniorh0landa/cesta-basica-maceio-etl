"""Ingestão da Camada Bronze a partir da API pública da SEFAZ-AL (Economiza Alagoas)."""

from __future__ import annotations

import argparse
import os
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from pydantic import BaseModel, Field, field_validator

from cesta_etl.config import (
    BASKET_SPECS,
    BRONZE_COLUMNS,
    DATA_DIR,
    MACEIO_IBGE_CODE,
    SEFAZ_API_URL,
    BasketProductSpec,
)


class SefazQueryConfig(BaseModel):
    """Parâmetros validados para consulta na API da SEFAZ-AL."""

    app_token: str = Field(min_length=1)
    ibge_code: int = Field(default=MACEIO_IBGE_CODE, gt=0)
    days: int = Field(default=1, ge=1, le=10)
    page_size: int = Field(default=5000, ge=1, le=5000)
    timeout_seconds: int = Field(default=60, ge=5, le=180)

    @field_validator("app_token")
    @classmethod
    def _strip_token(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or cleaned == "seu_token_sefaz_aqui":
            raise ValueError("SEFAZ_APP_TOKEN inválido ou não configurado.")
        return cleaned


def build_sefaz_headers(app_token: str) -> dict[str, str]:
    """Monta cabeçalhos HTTP esperados pela API Economiza Alagoas."""
    return {
        "AppToken": app_token,
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "pt-BR,pt;q=0.9",
        "Origin": "http://economizaalagoas.sefaz.al.gov.br",
        "Referer": "http://economizaalagoas.sefaz.al.gov.br/",
        "User-Agent": "cesta-basica-maceio-etl/0.1",
    }


def fetch_product_records(
    spec: BasketProductSpec,
    config: SefazQueryConfig,
    session: requests.Session | None = None,
    api_url: str = SEFAZ_API_URL,
) -> list[dict[str, Any]]:
    """Busca todas as páginas de vendas na SEFAZ-AL para um subproduto da cesta."""
    client = session or requests.Session()
    headers = build_sefaz_headers(config.app_token)
    records: list[dict[str, Any]] = []
    page = 1

    while True:
        payload = {
            "produto": {
                spec.tipo_pesquisa: spec.chave,
                "gpc": spec.gpc,
            },
            "estabelecimento": {
                "municipio": {"codigoIBGE": config.ibge_code},
            },
            "dias": config.days,
            "pagina": page,
            "registrosPorPagina": config.page_size,
        }
        response = client.post(
            api_url,
            headers=headers,
            json=payload,
            timeout=config.timeout_seconds,
        )
        response.raise_for_status()
        body = response.json()
        items = body.get("conteudo") or []
        if not items:
            break

        for item in items:
            enriched = dict(item)
            enriched["id_produto_cesta"] = spec.id_produto_cesta
            records.append(enriched)

        if len(items) < config.page_size:
            break
        page += 1

    return records


def normalize_bronze_dataframe(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Achata registros JSON da SEFAZ-AL e impõe as 23 colunas canônicas da Bronze."""
    if not records:
        return pd.DataFrame(columns=list(BRONZE_COLUMNS))

    df = pd.json_normalize(records)
    for col in BRONZE_COLUMNS:
        if col not in df.columns:
            df[col] = pd.NA

    return df[list(BRONZE_COLUMNS)].copy()


def write_bronze_parquet(df: pd.DataFrame, output_path: Path) -> Path:
    """Grava o DataFrame Bronze em Parquet com compressão Snappy."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False, compression="snappy")
    return output_path


def upload_to_supabase_storage(
    local_path: Path,
    supabase_url: str,
    service_role_key: str,
    bucket: str = "raw-cesta-basica",
) -> str:
    """Envia o Parquet Bronze para o Supabase Storage (upsert habilitado)."""
    object_url = f"{supabase_url.rstrip('/')}/storage/v1/object/{bucket}/{local_path.name}"
    headers = {
        "Authorization": f"Bearer {service_role_key}",
        "Content-Type": "application/octet-stream",
        "x-upsert": "true",
    }
    with local_path.open("rb") as fh:
        res = requests.post(object_url, headers=headers, data=fh.read(), timeout=60)
        res.raise_for_status()
    return object_url


def run_bronze_ingestion(
    target_date: date | None = None,
    output_dir: Path | None = None,
    specs: tuple[BasketProductSpec, ...] = BASKET_SPECS,
    upload: bool = False,
) -> Path:
    """Executa o ciclo completo da camada Bronze para Maceió/AL."""
    ref_date = target_date or date.today()
    bronze_dir = output_dir or (DATA_DIR / "bronze")
    config = SefazQueryConfig(app_token=os.getenv("SEFAZ_APP_TOKEN", ""))

    all_records: list[dict[str, Any]] = []
    with requests.Session() as session:
        for spec in specs:
            all_records.extend(fetch_product_records(spec, config, session=session))

    df = normalize_bronze_dataframe(all_records)
    out_file = write_bronze_parquet(df, bronze_dir / f"{ref_date.isoformat()}.parquet")

    if upload:
        supa_url = os.getenv("SUPABASE_URL", "").strip()
        supa_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        bucket = os.getenv("STORAGE_BUCKET", "raw-cesta-basica")
        if not supa_url or not supa_key:
            raise ValueError("SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY são obrigatórios para upload.")
        upload_to_supabase_storage(out_file, supa_url, supa_key, bucket=bucket)

    return out_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestão Camada Bronze — Cesta Básica Maceió")
    parser.add_argument("--date", type=date.fromisoformat, default=None, help="Data YYYY-MM-DD")
    parser.add_argument("--upload", action="store_true", help="Enviar Parquet ao Supabase Storage")
    args = parser.parse_args()
    out = run_bronze_ingestion(target_date=args.date, upload=args.upload)
    print(f"Bronze Parquet salvo em: {out}")


if __name__ == "__main__":
    main()
