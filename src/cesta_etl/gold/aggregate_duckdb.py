"""Agregações da Camada Gold em DuckDB/SQL: série mensal, IC 95% e base espacial para Krigagem."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from cesta_etl.config import BASKET_SPECS, DATA_DIR


@dataclass(frozen=True)
class GoldOutputs:
    """Caminhos gerados pela Camada Gold."""

    itens_mensal_path: Path
    cesta_mensal_path: Path
    espacial_krigagem_path: Path


def _build_legal_catalog_df() -> pd.DataFrame:
    """Constrói tabela de referência do Decreto-Lei nº 399/1938 — Região 2."""
    return pd.DataFrame(
        [
            {
                "id_produto_cesta": s.id_produto_cesta,
                "produto_legal": s.produto,
                "subproduto_legal": s.subproduto,
                "medida_padrao": s.medida_padrao,
                "consumo_mensal": s.consumo_mensal,
                "unidade_legal": s.unidade,
            }
            for s in BASKET_SPECS
        ]
    )


def run_gold_pipeline(input_silver_path: Path, output_dir: Path) -> GoldOutputs:
    """Executa agregações DuckDB/SQL da Camada Gold a partir do Parquet Silver."""
    output_dir.mkdir(parents=True, exist_ok=True)
    itens_path = output_dir / "gold_itens_mensal.parquet"
    cesta_path = output_dir / "gold_cesta_mensal.parquet"
    espacial_path = output_dir / "gold_espacial_krigagem.parquet"

    con = duckdb.connect()
    con.register("catalogo_legal", _build_legal_catalog_df())
    con.read_parquet(str(input_silver_path)).create_view("silver_raw")

    # Base Silver enriquecida com catálogo legal e filtro do Decreto-Lei 399/1938 (consumo_mensal > 0, exclui Batata)
    con.execute(
        """
        CREATE OR REPLACE TEMP VIEW silver_legal AS
        SELECT
            s.*,
            COALESCE(SUBSTR(CAST(s."produto.venda.dataVenda" AS VARCHAR), 1, 7), 'sem-data') AS mes_referencia,
            c.produto_legal,
            c.subproduto_legal,
            c.medida_padrao,
            c.consumo_mensal,
            c.unidade_legal,
            (c.consumo_mensal / c.medida_padrao) AS fator_cesta
        FROM silver_raw s
        INNER JOIN catalogo_legal c
            ON CAST(s.id_produto_cesta AS INTEGER) = c.id_produto_cesta
        WHERE c.consumo_mensal > 0
          AND s.preco_padronizado > 0
        """
    )

    # 1. Resumo mensal por item (mínimo, mediana, média, máximo, desvio e IC 95%)
    con.sql(
        """
        WITH stats AS (
            SELECT
                mes_referencia,
                CAST(id_produto_cesta AS INTEGER) AS id_produto_cesta,
                produto_legal AS produto,
                subproduto_legal AS subproduto,
                medida_padrao,
                consumo_mensal,
                unidade_legal,
                fator_cesta,
                COUNT(*) AS n_observacoes,
                MIN(preco_padronizado) AS preco_minimo,
                MEDIAN(preco_padronizado) AS preco_mediano,
                AVG(preco_padronizado) AS preco_medio,
                MAX(preco_padronizado) AS preco_maximo,
                COALESCE(STDDEV_SAMP(preco_padronizado), 0.0) AS desvio_padrao
            FROM silver_legal
            GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
        )
        SELECT
            mes_referencia,
            id_produto_cesta,
            produto,
            subproduto,
            medida_padrao,
            consumo_mensal,
            unidade_legal,
            n_observacoes,
            ROUND(preco_minimo, 4) AS preco_minimo,
            ROUND(preco_mediano, 4) AS preco_mediano,
            ROUND(preco_medio, 4) AS preco_medio,
            ROUND(preco_maximo, 4) AS preco_maximo,
            ROUND(desvio_padrao, 4) AS desvio_padrao,
            ROUND(GREATEST(0.01, preco_medio - 1.96 * desvio_padrao / SQRT(n_observacoes)), 4) AS ic95_inferior,
            ROUND(preco_medio + 1.96 * desvio_padrao / SQRT(n_observacoes), 4) AS ic95_superior,
            ROUND(preco_minimo * fator_cesta, 2) AS custo_mensal_minimo,
            ROUND(preco_mediano * fator_cesta, 2) AS custo_mensal_mediano,
            ROUND(preco_medio * fator_cesta, 2) AS custo_mensal_medio,
            ROUND(preco_maximo * fator_cesta, 2) AS custo_mensal_maximo,
            ROUND(GREATEST(0.01, (preco_medio - 1.96 * desvio_padrao / SQRT(n_observacoes))) * fator_cesta, 2) AS custo_mensal_ic95_inf,
            ROUND((preco_medio + 1.96 * desvio_padrao / SQRT(n_observacoes)) * fator_cesta, 2) AS custo_mensal_ic95_sup
        FROM stats
        ORDER BY mes_referencia, id_produto_cesta
        """
    ).write_parquet(str(itens_path))

    # 2. Custo total mensal da Cesta Básica em Maceió (soma dos itens válidos)
    con.read_parquet(str(itens_path)).create_view("gold_itens")
    con.sql(
        """
        SELECT
            mes_referencia,
            COUNT(*) AS qtd_itens_ativos,
            SUM(n_observacoes) AS total_observacoes,
            ROUND(SUM(custo_mensal_minimo), 2) AS cesta_minima,
            ROUND(SUM(custo_mensal_mediano), 2) AS cesta_mediana,
            ROUND(SUM(custo_mensal_medio), 2) AS cesta_media,
            ROUND(SUM(custo_mensal_maximo), 2) AS cesta_maxima,
            ROUND(SUM(custo_mensal_ic95_inf), 2) AS cesta_ic95_inferior,
            ROUND(SUM(custo_mensal_ic95_sup), 2) AS cesta_ic95_superior
        FROM gold_itens
        GROUP BY mes_referencia
        ORDER BY mes_referencia
        """
    ).write_parquet(str(cesta_path))

    # 3. Base espacial por estabelecimento/coordenada válida de Maceió para Krigagem (Analytics)
    con.sql(
        """
        SELECT
            mes_referencia,
            "estabelecimento.cnpj" AS cnpj,
            COALESCE("estabelecimento.nomeFantasia", "estabelecimento.razaoSocial") AS estabelecimento,
            UPPER(TRIM("estabelecimento.endereco.bairro")) AS bairro,
            CAST("estabelecimento.endereco.codigoIBGE" AS INTEGER) AS codigo_ibge,
            TRY_CAST("estabelecimento.endereco.latitude" AS DOUBLE) AS latitude,
            TRY_CAST("estabelecimento.endereco.longitude" AS DOUBLE) AS longitude,
            CAST(id_produto_cesta AS INTEGER) AS id_produto_cesta,
            produto_legal AS produto,
            subproduto_legal AS subproduto,
            COUNT(*) AS n_observacoes,
            ROUND(MEDIAN(preco_padronizado), 4) AS preco_mediano,
            ROUND(MEDIAN(preco_padronizado) * MAX(fator_cesta), 2) AS custo_mensal_item
        FROM silver_legal
        WHERE TRY_CAST("estabelecimento.endereco.latitude" AS DOUBLE) BETWEEN -10.5 AND -8.8
          AND TRY_CAST("estabelecimento.endereco.longitude" AS DOUBLE) BETWEEN -36.5 AND -35.0
        GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
        ORDER BY mes_referencia, bairro, id_produto_cesta
        """
    ).write_parquet(str(espacial_path))

    return GoldOutputs(
        itens_mensal_path=itens_path,
        cesta_mensal_path=cesta_path,
        espacial_krigagem_path=espacial_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa agregações DuckDB da Camada Gold.")
    parser.add_argument("--input", type=Path, default=DATA_DIR / "silver" / "silver_sample.parquet")
    parser.add_argument("--output-dir", type=Path, default=DATA_DIR / "gold")
    args = parser.parse_args()

    outputs = run_gold_pipeline(args.input, args.output_dir)
    print(f"Gold gerada em: {outputs.itens_mensal_path}, {outputs.cesta_mensal_path}, {outputs.espacial_krigagem_path}")


if __name__ == "__main__":
    main()
