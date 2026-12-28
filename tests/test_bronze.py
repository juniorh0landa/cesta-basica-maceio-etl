"""Testes unitários da Camada Bronze (validação, paginação, schema e Parquet)."""

from unittest.mock import MagicMock

import pandas as pd
import pytest

from cesta_etl.bronze.ingest_sefaz import (
    SefazQueryConfig,
    fetch_product_records,
    normalize_bronze_dataframe,
    write_bronze_parquet,
)
from cesta_etl.config import BASKET_SPECS, BRONZE_COLUMNS


def test_sefaz_query_config_rejects_placeholder_token():
    with pytest.raises(ValueError, match="SEFAZ_APP_TOKEN"):
        SefazQueryConfig(app_token="seu_token_sefaz_aqui")


def test_fetch_product_records_paginates_until_last_page():
    spec = BASKET_SPECS[0]
    cfg = SefazQueryConfig(app_token="valid-token", page_size=2)

    resp_p1 = MagicMock()
    resp_p1.json.return_value = {"conteudo": [{"produto": {"descricao": "A"}}, {"produto": {"descricao": "B"}}]}
    resp_p2 = MagicMock()
    resp_p2.json.return_value = {"conteudo": [{"produto": {"descricao": "C"}}]}

    session = MagicMock()
    session.post.side_effect = [resp_p1, resp_p2]

    records = fetch_product_records(spec, cfg, session=session)
    assert len(records) == 3
    assert all(r["id_produto_cesta"] == spec.id_produto_cesta for r in records)
    assert session.post.call_count == 2


def test_normalize_bronze_dataframe_enforces_23_columns_and_writes_parquet(tmp_path):
    sample = [
        {
            "id_produto_cesta": 10,
            "produto": {
                "codigo": "123",
                "descricao": "TOMATE ITALIANO KG",
                "unidadeMedida": "KG",
                "venda": {"dataVenda": "2026-12-27T10:00:00-03:00", "valorVenda": 7.99},
            },
            "estabelecimento": {
                "cnpj": "00000000000100",
                "endereco": {
                    "bairro": "PONTA VERDE",
                    "codigoIBGE": 2704302,
                    "municipio": "MACEIO",
                    "latitude": -9.6658,
                    "longitude": -35.7012,
                },
            },
        }
    ]
    df = normalize_bronze_dataframe(sample)
    assert list(df.columns) == list(BRONZE_COLUMNS)
    assert len(df.columns) == 23
    assert df.loc[0, "produto.descricao"] == "TOMATE ITALIANO KG"
    assert pd.isna(df.loc[0, "estabelecimento.telefone"])

    out = write_bronze_parquet(df, tmp_path / "bronze_test.parquet")
    assert out.exists()
    loaded = pd.read_parquet(out)
    assert len(loaded) == 1
    assert loaded.loc[0, "id_produto_cesta"] == 10
