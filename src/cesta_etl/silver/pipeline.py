"""Pipeline da Camada Silver: filtragem semântica por cluster de preço e remoção de outliers."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from cesta_etl.config import (
    BASKET_SPECS,
    DATA_DIR,
    SILVER_SEMANTIC_RULES,
    BasketProductSpec,
    SilverSemanticRule,
)
from cesta_etl.silver.nlp_cleaner import (
    extract_pack_quantity,
    normalize_unit,
    tokenize_without_stopwords,
)


@dataclass(frozen=True)
class SilverItemStats:
    """Métricas de limpeza da Camada Silver por item da cesta."""

    id_produto_cesta: int
    subproduto: str
    raw_rows: int
    after_pack_filter: int
    after_semantic_cluster: int
    after_outlier_filter: int
    median_unit_price: float


def _kmeans_1d_two_clusters(values: np.ndarray, max_iter: int = 25) -> np.ndarray:
    """Particiona um vetor 1D (log-preço) em 2 clusters usando K-Means determinístico."""
    c0, c1 = float(np.quantile(values, 0.25)), float(np.quantile(values, 0.75))
    if np.isclose(c0, c1):
        return np.zeros(len(values), dtype=int)

    labels = np.zeros(len(values), dtype=int)
    for _ in range(max_iter):
        new_labels = (np.abs(values - c1) < np.abs(values - c0)).astype(int)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        if np.any(labels == 0):
            c0 = float(values[labels == 0].mean())
        if np.any(labels == 1):
            c1 = float(values[labels == 1].mean())
    return labels


def _semantic_score(tokens_series: pd.Series, rule: SilverSemanticRule) -> float:
    """Pontua um cluster comparando tokens positivos vs. tokens de ruído/derivados."""
    pos = set(rule.positive_tokens)
    neg = set(rule.negative_tokens)
    scores: list[float] = []
    for tokens in tokens_series:
        tok_set = set(tokens)
        if tok_set & neg:
            scores.append(-2.0)
        elif tok_set & pos:
            scores.append(1.0)
        else:
            scores.append(0.0)
    return float(np.mean(scores)) if scores else 0.0


def _filter_iqr_outliers(df: pd.DataFrame, col: str = "preco_padronizado") -> pd.DataFrame:
    """Remove outliers extremos usando critério IQR (1.5 * IQR) com guarda para amostras pequenas."""
    if len(df) < 4:
        return df
    q1 = float(df[col].quantile(0.25))
    q3 = float(df[col].quantile(0.75))
    iqr = q3 - q1
    if iqr <= 0:
        return df
    lower = max(0.01, q1 - 1.5 * iqr)
    upper = q3 + 1.5 * iqr
    return df[(df[col] >= lower) & (df[col] <= upper)].copy()


def clean_item_records(df_item: pd.DataFrame, spec: BasketProductSpec) -> tuple[pd.DataFrame, SilverItemStats]:
    """Executa limpeza NLP, padronização de unidade, clusterização e remoção de outliers para 1 item."""
    raw_count = len(df_item)
    if raw_count == 0:
        return df_item.copy(), SilverItemStats(spec.id_produto_cesta, spec.subproduto, 0, 0, 0, 0, 0.0)

    work = df_item.copy()
    work["unidade_padrao"] = work["produto.unidadeMedida"].map(normalize_unit)
    work = work[work["unidade_padrao"] != "PACK"].copy()
    work = work[pd.to_numeric(work["produto.venda.valorVenda"], errors="coerce") > 0].copy()
    after_pack = len(work)

    if after_pack == 0:
        return work, SilverItemStats(spec.id_produto_cesta, spec.subproduto, raw_count, 0, 0, 0, 0.0)

    # Quando vendido em KG/L na nota, a referência é 1.0 unidade; quando em UN/PC, extrai gramatura da descrição.
    work["peso_extraido"] = [
        1.0
        if um == spec.unidade
        else extract_pack_quantity(desc, spec.medida_padrao, spec.unidade)
        for um, desc in zip(work["unidade_padrao"], work["produto.descricao"], strict=False)
    ]
    work["unidade_referencia"] = spec.unidade
    work["qtd_normalizada"] = work["peso_extraido"]
    work["preco_padronizado"] = (
        work["produto.venda.valorVenda"].astype(float) / work["peso_extraido"].astype(float)
    ) * spec.medida_padrao
    work["tokens_nlp"] = work["produto.descricao"].map(tokenize_without_stopwords)

    rule = SILVER_SEMANTIC_RULES.get(spec.id_produto_cesta, SilverSemanticRule((), ()))

    # Passo 1: descarta registros com termos explícitos de derivados/ruído quando houver alternativa válida
    neg_set = set(rule.negative_tokens)
    has_neg = work["tokens_nlp"].map(lambda toks: bool(set(toks) & neg_set))
    if (~has_neg).any():
        work = work[~has_neg].copy()

    # Passo 2: clusterização 1D por log-preço; só descarta um cluster se ele for ruído semântico
    # (score < 0 ou sem tokens positivos enquanto o outro tem score positivo).
    # Se ambos os clusters são válidos (ex.: leite popular + leite premium), mantém ambos!
    if len(work) >= 6:
        log_prices = np.log1p(work["preco_padronizado"].to_numpy(dtype=float))
        if float(np.std(log_prices)) > 0.15:
            labels = _kmeans_1d_two_clusters(log_prices)
            work["_cluster"] = labels
            c0 = work[work["_cluster"] == 0]
            c1 = work[work["_cluster"] == 1]
            if len(c0) > 0 and len(c1) > 0:
                s0 = _semantic_score(c0["tokens_nlp"], rule)
                s1 = _semantic_score(c1["tokens_nlp"], rule)
                if s0 < 0 <= s1:
                    work = c1.copy()
                elif s1 < 0 <= s0:
                    work = c0.copy()
                elif (s0 == 0.0 and s1 > 0.3) or (s1 == 0.0 and s0 > 0.3):
                    winner = 0 if s0 > s1 else 1
                    work = work[work["_cluster"] == winner].copy()
            work = work.drop(columns=["_cluster"], errors="ignore")

    after_cluster = len(work)

    # Passo 3: remoção robusta de outliers (IQR)
    work = _filter_iqr_outliers(work, col="preco_padronizado")
    after_outlier = len(work)

    median_price = float(work["preco_padronizado"].median()) if after_outlier > 0 else 0.0
    stats = SilverItemStats(
        id_produto_cesta=spec.id_produto_cesta,
        subproduto=spec.subproduto,
        raw_rows=raw_count,
        after_pack_filter=after_pack,
        after_semantic_cluster=after_cluster,
        after_outlier_filter=after_outlier,
        median_unit_price=round(median_price, 4),
    )
    return work, stats


def transform_bronze_to_silver(df_bronze: pd.DataFrame) -> tuple[pd.DataFrame, list[SilverItemStats]]:
    """Aplica a Camada Silver em todos os itens da Cesta Básica presentes no DataFrame Bronze."""
    cleaned_parts: list[pd.DataFrame] = []
    report: list[SilverItemStats] = []
    spec_map = {s.id_produto_cesta: s for s in BASKET_SPECS}

    for pid, group in df_bronze.groupby("id_produto_cesta"):
        spec = spec_map.get(int(pid))
        if spec is None:
            continue
        cleaned, stats = clean_item_records(group, spec)
        report.append(stats)
        if not cleaned.empty:
            cleaned["produto_cesta"] = spec.produto
            cleaned["subproduto_cesta"] = spec.subproduto
            cleaned["tokens_nlp_str"] = cleaned["tokens_nlp"].map(" ".join)
            cleaned_parts.append(cleaned.drop(columns=["tokens_nlp"]))

    if not cleaned_parts:
        return pd.DataFrame(), report
    return pd.concat(cleaned_parts, ignore_index=True), report


def run_silver_pipeline(input_path: Path, output_path: Path) -> tuple[Path, list[SilverItemStats]]:
    """Lê Parquet Bronze via DuckDB, executa limpeza Silver e persiste Parquet Silver."""
    con = duckdb.connect()
    df_bronze = con.execute("SELECT * FROM read_parquet(?)", [str(input_path)]).df()
    df_silver, report = transform_bronze_to_silver(df_bronze)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_silver.to_parquet(output_path, index=False)
    return output_path, report


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa transformação Camada Silver.")
    parser.add_argument("--input", type=Path, default=DATA_DIR / "sample" / "bronze_sample.parquet")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "silver" / "silver_sample.parquet")
    args = parser.parse_args()

    out_path, report = run_silver_pipeline(args.input, args.output)
    print(f"Silver gerada em {out_path} ({len(report)} itens processados).")


if __name__ == "__main__":
    main()
