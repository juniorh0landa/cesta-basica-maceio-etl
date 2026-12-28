"""Testes unitários e ponta a ponta da Camada Gold (DuckDB/SQL, Decreto-Lei 399/1938 e Krigagem)."""

from pathlib import Path

import pandas as pd

from cesta_etl.gold.aggregate_duckdb import run_gold_pipeline
from cesta_etl.silver.pipeline import run_silver_pipeline


def test_gold_excludes_potato_and_filters_invalid_coordinates(tmp_path):
    silver_df = pd.DataFrame(
        [
            {
                "id_produto_cesta": 3,  # Batata (consumo_mensal=0.0 na Região 2)
                "produto.venda.dataVenda": "2026-12-27T10:00:00-03:00",
                "preco_padronizado": 9.99,
                "estabelecimento.cnpj": "111",
                "estabelecimento.nomeFantasia": "MERCADO A",
                "estabelecimento.razaoSocial": "MERCADO A LTDA",
                "estabelecimento.endereco.bairro": "PONTA VERDE",
                "estabelecimento.endereco.codigoIBGE": 2704302,
                "estabelecimento.endereco.latitude": -9.665,
                "estabelecimento.endereco.longitude": -35.701,
            },
            {
                "id_produto_cesta": 1,  # Arroz (consumo_mensal=3.6)
                "produto.venda.dataVenda": "2026-12-27T10:00:00-03:00",
                "preco_padronizado": 5.00,
                "estabelecimento.cnpj": "111",
                "estabelecimento.nomeFantasia": "MERCADO A",
                "estabelecimento.razaoSocial": "MERCADO A LTDA",
                "estabelecimento.endereco.bairro": "PONTA VERDE",
                "estabelecimento.endereco.codigoIBGE": 2704302,
                "estabelecimento.endereco.latitude": -9.665,
                "estabelecimento.endereco.longitude": -35.701,
            },
            {
                "id_produto_cesta": 1,
                "produto.venda.dataVenda": "2026-12-27T11:00:00-03:00",
                "preco_padronizado": 6.00,
                "estabelecimento.cnpj": "222",
                "estabelecimento.nomeFantasia": "MERCADO SEM GEO",
                "estabelecimento.razaoSocial": "MERCADO SEM GEO LTDA",
                "estabelecimento.endereco.bairro": "CENTRO",
                "estabelecimento.endereco.codigoIBGE": 2704302,
                "estabelecimento.endereco.latitude": 0.0,
                "estabelecimento.endereco.longitude": 0.0,
            },
        ]
    )
    silver_path = tmp_path / "silver.parquet"
    silver_df.to_parquet(silver_path, index=False)

    outputs = run_gold_pipeline(silver_path, tmp_path / "gold")
    itens = pd.read_parquet(outputs.itens_mensal_path)
    cesta = pd.read_parquet(outputs.cesta_mensal_path)
    espacial = pd.read_parquet(outputs.espacial_krigagem_path)

    assert 3 not in itens["id_produto_cesta"].tolist()
    assert itens.loc[0, "custo_mensal_mediano"] == round(5.5 * 3.6, 2)
    assert cesta.loc[0, "cesta_mediana"] == round(5.5 * 3.6, 2)
    # Coordenada 0.0, 0.0 deve ser filtrada da saída espacial para Krigagem
    assert len(espacial) == 1
    assert espacial.loc[0, "bairro"] == "PONTA VERDE"


def test_end_to_end_bronze_sample_to_gold(tmp_path):
    sample_bronze = Path(__file__).resolve().parents[1] / "data" / "sample" / "bronze_sample.parquet"
    silver_path = tmp_path / "silver.parquet"
    run_silver_pipeline(sample_bronze, silver_path)
    outputs = run_gold_pipeline(silver_path, tmp_path / "gold")

    itens = pd.read_parquet(outputs.itens_mensal_path)
    cesta = pd.read_parquet(outputs.cesta_mensal_path)
    espacial = pd.read_parquet(outputs.espacial_krigagem_path)

    assert not itens.empty
    assert not cesta.empty
    assert not espacial.empty
    assert {"latitude", "longitude", "bairro", "custo_mensal_item"}.issubset(espacial.columns)
    assert (cesta["cesta_minima"] <= cesta["cesta_mediana"]).all()
    assert (cesta["cesta_mediana"] <= cesta["cesta_maxima"]).all()
