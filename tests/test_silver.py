"""Testes unitários e de integração offline da Camada Silver (NLP, unidades, clusters e outliers)."""

from pathlib import Path

import pandas as pd

from cesta_etl.config import BASKET_SPECS
from cesta_etl.silver.nlp_cleaner import (
    extract_pack_quantity,
    normalize_unit,
    tokenize_without_stopwords,
)
from cesta_etl.silver.pipeline import clean_item_records, run_silver_pipeline


def test_tokenize_without_stopwords_removes_connectors():
    tokens = tokenize_without_stopwords("MOLHO DE TOMATE DA CASA COM MANJERICÃO 300G")
    assert "molho" in tokens
    assert "tomate" in tokens
    assert "manjericao" in tokens
    assert "de" not in tokens
    assert "da" not in tokens
    assert "com" not in tokens


def test_normalize_unit_rejects_collective_packs():
    assert normalize_unit("CX") == "PACK"
    assert normalize_unit("FD0030") == "PACK"
    assert normalize_unit("FDO1") == "PACK"
    assert normalize_unit("KG0001") == "KG"
    assert normalize_unit("UN0001") == "UN"


def test_extract_pack_quantity_converts_grams_and_milliliters():
    assert extract_pack_quantity("MANTEIGA DAVACA 200G", 0.5, "KG") == 0.2
    assert extract_pack_quantity("OLEO SOJA SOYA 900ML", 0.9, "L") == 0.9
    assert extract_pack_quantity("CHOC PCT1,05kg", 1.0, "KG") == 1.05
    assert extract_pack_quantity("ARROZ PINDORAMA1KG", 1.0, "KG") == 1.0
    assert extract_pack_quantity("SEM GRAMATURA", 0.25, "KG") == 0.25


def test_clean_item_records_keeps_both_popular_and_premium_valid_milk_clusters():
    spec_leite = next(s for s in BASKET_SPECS if s.id_produto_cesta == 14)
    df_leite = pd.DataFrame(
        [
            {"id_produto_cesta": 14, "produto.descricao": "LEITE UHT BETANIA INTEGRAL 1L", "produto.unidadeMedida": "UN", "produto.venda.valorVenda": 5.49},
            {"id_produto_cesta": 14, "produto.descricao": "LEITE UHT NATVILLE INTEGRAL 1L", "produto.unidadeMedida": "UN", "produto.venda.valorVenda": 5.99},
            {"id_produto_cesta": 14, "produto.descricao": "LEITE UHT CAMPO INTEGRAL 1L", "produto.unidadeMedida": "UN", "produto.venda.valorVenda": 6.19},
            {"id_produto_cesta": 14, "produto.descricao": "LEITE UHT NINHO INTEGRAL 1L", "produto.unidadeMedida": "UN", "produto.venda.valorVenda": 10.49},
            {"id_produto_cesta": 14, "produto.descricao": "LEITE UHT LEITISSIMO INTEGRAL 1L", "produto.unidadeMedida": "UN", "produto.venda.valorVenda": 11.29},
            {"id_produto_cesta": 14, "produto.descricao": "LEITE UHT PIRACANJUBA INTEGRAL 1L", "produto.unidadeMedida": "UN", "produto.venda.valorVenda": 9.99},
        ]
    )
    cleaned, stats = clean_item_records(df_leite, spec_leite)
    assert stats.after_outlier_filter == 6
    assert "peso_extraido" in cleaned.columns


def test_clean_item_records_removes_bone_sauce_margarine_and_packs():
    spec_tomate = next(s for s in BASKET_SPECS if s.id_produto_cesta == 4)
    df_tomate = pd.DataFrame(
        [
            {"id_produto_cesta": 4, "produto.descricao": "TOMATE KG", "produto.unidadeMedida": "KG", "produto.venda.valorVenda": 11.99},
            {"id_produto_cesta": 4, "produto.descricao": "TOMATE ITALIANO KG", "produto.unidadeMedida": "KG0001", "produto.venda.valorVenda": 12.49},
            {"id_produto_cesta": 4, "produto.descricao": "TOMATE KG", "produto.unidadeMedida": "KG", "produto.venda.valorVenda": 11.50},
            {"id_produto_cesta": 4, "produto.descricao": "TOMATE SALADA", "produto.unidadeMedida": "KG", "produto.venda.valorVenda": 12.10},
            {"id_produto_cesta": 4, "produto.descricao": "MOLHO DE TOMATE TAMBAU 300G", "produto.unidadeMedida": "UN", "produto.venda.valorVenda": 2.19},
            {"id_produto_cesta": 4, "produto.descricao": "SARDINHA M. TOMATE 125G", "produto.unidadeMedida": "UN", "produto.venda.valorVenda": 6.00},
            {"id_produto_cesta": 4, "produto.descricao": "TOMATE CAIXA", "produto.unidadeMedida": "CX", "produto.venda.valorVenda": 140.00},
        ]
    )
    cleaned, stats = clean_item_records(df_tomate, spec_tomate)
    assert stats.after_pack_filter == 6
    assert stats.after_outlier_filter == 4
    assert all("molho" not in d.lower() for d in cleaned["produto.descricao"])
    assert all("sardinha" not in d.lower() for d in cleaned["produto.descricao"])


def test_run_silver_pipeline_on_real_bronze_sample(tmp_path):
    sample_path = Path(__file__).resolve().parents[1] / "data" / "sample" / "bronze_sample.parquet"
    out_path = tmp_path / "silver_sample.parquet"
    saved, report = run_silver_pipeline(sample_path, out_path)
    assert saved.exists()
    df_silver = pd.read_parquet(saved)
    assert not df_silver.empty
    assert {"preco_padronizado", "unidade_padrao", "tokens_nlp_str"}.issubset(df_silver.columns)
    assert len(report) == 15
