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
# IDs 1..15 alinhados à chave id_produto_cesta da Camada Bronze histórica.
# Batata inglesa (ID 3) não compõe a cesta da Região 2 (consumo_mensal = 0.0).
# Carne bovina (4,5 kg/mês) distribuída igualmente entre os 3 cortes pesquisados.
BASKET_SPECS: tuple[BasketProductSpec, ...] = (
    BasketProductSpec(1, "Arroz", "Arroz", "descricao", "arroz branco 1kg", "50000000", 1.0, 3.6, "KG"),
    BasketProductSpec(2, "Farinha", "Farinha", "descricao", "farinha mandioca 1kg", "50000000", 1.0, 3.0, "KG"),
    BasketProductSpec(3, "Batata", "Batata", "descricao", "batata inglesa kg", "50000000", 1.0, 0.0, "KG"),
    BasketProductSpec(4, "Legumes", "Tomate", "descricao", "tomate", "50000000", 1.0, 12.0, "KG"),
    BasketProductSpec(5, "Pão francês", "Pão francês", "descricao", "pao frances kg", "50000000", 1.0, 6.0, "KG"),
    BasketProductSpec(6, "Café em pó", "Café em pó", "descricao", "café em po 250g", "50000000", 0.25, 0.3, "KG"),
    BasketProductSpec(7, "Frutas", "Banana", "descricao", "banana prata kg", "50000000", 1.0, 11.25, "KG"),
    BasketProductSpec(8, "Açúcar", "Açúcar", "descricao", "açucar cristal 1kg", "50000000", 1.0, 3.0, "KG"),
    BasketProductSpec(9, "Óleo", "Óleo", "descricao", "oleo de soja 900ml", "50000000", 0.9, 0.75, "L"),
    BasketProductSpec(10, "Manteiga", "Manteiga", "descricao", "manteiga 500g", "50000000", 0.5, 0.75, "KG"),
    BasketProductSpec(11, "Carne", "Chã de dentro", "descricao", "cox mol bov", "50000000", 1.0, 1.5, "KG"),
    BasketProductSpec(12, "Carne", "Chã de fora", "descricao", "cox dur bov", "50000000", 1.0, 1.5, "KG"),
    BasketProductSpec(13, "Carne", "Patinho", "descricao", "pat bov", "50000000", 1.0, 1.5, "KG"),
    BasketProductSpec(14, "Leite", "UHT", "descricao", "lei uht int", "50000000", 1.0, 6.0, "L"),
    BasketProductSpec(15, "Feijão", "Feijão", "descricao", "fei kg", "50000000", 1.0, 4.5, "KG"),
)


@dataclass(frozen=True)
class SilverSemanticRule:
    """Termos positivos e de ruído usados para eleger o cluster semântico do item."""

    positive_tokens: tuple[str, ...]
    negative_tokens: tuple[str, ...]


SILVER_SEMANTIC_RULES: dict[int, SilverSemanticRule] = {
    1: SilverSemanticRule(("arroz", "branco"), ("doce", "integral", "parboilizado", "arboreo", "risoto", "feijoada")),
    2: SilverSemanticRule(("farinha", "mandioca"), ("rosca", "trigo", "milho", "acafrao", "temperada")),
    3: SilverSemanticRule(("batata", "inglesa"), ("chips", "palha", "doce", "frita", "congelada", "pronta")),
    4: SilverSemanticRule(("tomate",), ("molho", "extrato", "polpa", "ketchup", "catchup", "sardinha", "espaguete", "file", "tilapia", "confit", "seco", "sache", "pelado")),
    5: SilverSemanticRule(("pao", "frances"), ("torrada", "recheado", "catupiry", "queijo", "alho", "doce", "forma", "panetini")),
    6: SilverSemanticRule(("cafe", "po"), ("capsula", "soluvel", "gourmet", "especial", "descafeinado", "leite")),
    7: SilverSemanticRule(("banana", "prata"), ("chips", "passa", "doce", "bolo", "terra", "maca")),
    8: SilverSemanticRule(("acucar", "cristal"), ("refinado", "mascavo", "demerara", "confeiteiro", "baunilha")),
    9: SilverSemanticRule(("oleo", "soja"), ("azeite", "oliva", "milho", "girassol", "canola", "coco", "composto")),
    10: SilverSemanticRule(("manteiga", "mant"), ("margarina", "marg", "creme", "vegetal", "ghee", "amendoim")),
    11: SilverSemanticRule(("coxao", "mole", "cha"), ("osso", "charque", "linguica", "hamburguer", "almondega")),
    12: SilverSemanticRule(("coxao", "duro", "cha"), ("osso", "charque", "linguica", "hamburguer", "almondega")),
    13: SilverSemanticRule(("patinho", "carne", "bovina", "bife"), ("osso", "mocoto", "charque", "hamburguer", "almondega")),
    14: SilverSemanticRule(("leite", "integral", "uht"), ("condensado", "creme", "po", "coco", "soja", "aveia", "zero", "desnatado")),
    15: SilverSemanticRule(("feijao", "carioca", "preto"), ("feijoada", "kit", "refeicao", "confeito", "chocolate", "choc", "confeitei", "confeiteiro", "energy", "dux", "pronto")),
}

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
