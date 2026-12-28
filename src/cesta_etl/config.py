"""Configurações e catálogo legal da Cesta Básica de Maceió (Decreto-Lei nº 399/1938 - Região 2)."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BasketProductSpec:
    """Especificação de um item/subproduto da Cesta Básica para busca e cálculo."""

    id_produto_cesta: int
    produto: str
    subproduto: str
    tipo_pesquisa: str
    chave: str
    gpc: str
    medida_padrao: float
    consumo_mensal: float
    unidade: str


# Decreto-Lei nº 399/1938 — Região 2 (Nordeste / Maceió):
# Batata inglesa não compõe a cesta da Região 2 (consumo = 0).
# Carne bovina (4,5 kg/mês) distribuída igualmente entre os 3 cortes pesquisados.
BASKET_SPECS: tuple[BasketProductSpec, ...] = (
    BasketProductSpec(2, "Carne", "Chã de dentro", "descricao", "cox mol bov", "50000000", 1.0, 1.5, "KG"),
    BasketProductSpec(3, "Carne", "Chã de fora", "descricao", "cox dur bov", "50000000", 1.0, 1.5, "KG"),
    BasketProductSpec(4, "Carne", "Patinho", "descricao", "pat bov", "50000000", 1.0, 1.5, "KG"),
    BasketProductSpec(5, "Leite", "UHT", "descricao", "lei uht int", "50000000", 1.0, 6.0, "L"),
    BasketProductSpec(6, "Feijão", "Feijão", "descricao", "fei kg", "50000000", 1.0, 4.5, "KG"),
    BasketProductSpec(7, "Arroz", "Arroz", "descricao", "arroz branco 1kg", "50000000", 1.0, 3.6, "KG"),
    BasketProductSpec(8, "Farinha", "Farinha", "descricao", "farinha mandioca 1kg", "50000000", 1.0, 3.0, "KG"),
    BasketProductSpec(10, "Legumes", "Tomate", "descricao", "tomate", "50000000", 1.0, 12.0, "KG"),
    BasketProductSpec(11, "Pão francês", "Pão francês", "descricao", "pao frances kg", "50000000", 1.0, 6.0, "KG"),
    BasketProductSpec(12, "Café em pó", "Café em pó", "descricao", "café em po 250g", "50000000", 0.25, 0.3, "KG"),
    BasketProductSpec(13, "Frutas", "Banana", "descricao", "banana prata kg", "50000000", 1.0, 11.25, "KG"),
    BasketProductSpec(14, "Açúcar", "Açúcar", "descricao", "açucar cristal 1kg", "50000000", 1.0, 3.0, "KG"),
    BasketProductSpec(15, "Óleo", "Óleo", "descricao", "oleo de soja 900ml", "50000000", 0.9, 0.75, "L"),
    BasketProductSpec(16, "Manteiga", "Manteiga", "descricao", "manteiga 500g", "50000000", 0.5, 0.75, "KG"),
)

BRONZE_COLUMNS: tuple[str, ...] = (
    "id_produto_cesta",
    "produto.codigo",
    "produto.descricao",
    "produto.descricaoSefaz",
    "produto.gtin",
    "produto.ncm",
    "produto.gpc",
    "produto.unidadeMedida",
    "produto.venda.dataVenda",
    "produto.venda.valorDeclarado",
    "produto.venda.valorVenda",
    "estabelecimento.cnpj",
    "estabelecimento.razaoSocial",
    "estabelecimento.nomeFantasia",
    "estabelecimento.endereco.nomeLogradouro",
    "estabelecimento.endereco.numeroImovel",
    "estabelecimento.endereco.bairro",
    "estabelecimento.endereco.cep",
    "estabelecimento.endereco.codigoIBGE",
    "estabelecimento.endereco.municipio",
    "estabelecimento.endereco.latitude",
    "estabelecimento.endereco.longitude",
    "estabelecimento.telefone",
)

SEFAZ_API_URL = "http://api.sefaz.al.gov.br/sfz-economiza-alagoas-api/api/public/produto/pesquisa"
MACEIO_IBGE_CODE = int(os.getenv("MACEIO_IBGE_CODE", "2704302"))
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
