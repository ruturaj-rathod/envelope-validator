from dataclasses import dataclass


@dataclass(frozen=True)
class CommodityRecord:
    hs_code: str
    description: str
    category: str
    restricted: bool
    typical_weight_kg: float


CATALOG: list[CommodityRecord] = [
    CommodityRecord(
        hs_code="8471.30.0100",
        description="Portable digital automatic data processing machine, weight not exceeding 10 kg",
        category="Electronics",
        restricted=False,
        typical_weight_kg=1.8,
    ),
    CommodityRecord(
        hs_code="8517.12.0090",
        description="Smartphones and mobile telephones for cellular networks",
        category="Electronics",
        restricted=False,
        typical_weight_kg=0.2,
    ),
    CommodityRecord(
        hs_code="9403.30.0000",
        description="Wooden office furniture including desks, shelving, and filing cabinets",
        category="Furniture",
        restricted=False,
        typical_weight_kg=25.0,
    ),
    CommodityRecord(
        hs_code="6204.62.4051",
        description="Women's woven cotton trousers and bib-and-brace overalls",
        category="Apparel",
        restricted=False,
        typical_weight_kg=0.4,
    ),
    CommodityRecord(
        hs_code="2204.21.6000",
        description="Still wine in containers not exceeding 2 litres, alcoholic strength ≤ 14% vol",
        category="Beverages",
        restricted=True,
        typical_weight_kg=1.3,
    ),
    CommodityRecord(
        hs_code="3004.90.9215",
        description="Medicaments containing vitamins or other products for therapeutic use",
        category="Pharmaceuticals",
        restricted=True,
        typical_weight_kg=0.3,
    ),
    CommodityRecord(
        hs_code="8708.29.5160",
        description="Parts and accessories for motor vehicles — body stampings and panels",
        category="Automotive Parts",
        restricted=False,
        typical_weight_kg=12.0,
    ),
    CommodityRecord(
        hs_code="0901.11.0065",
        description="Coffee, not roasted, not decaffeinated — green arabica beans",
        category="Agricultural",
        restricted=False,
        typical_weight_kg=60.0,
    ),
    CommodityRecord(
        hs_code="3926.90.9990",
        description="Other articles of plastics including storage containers and fittings",
        category="Plastics",
        restricted=False,
        typical_weight_kg=0.5,
    ),
    CommodityRecord(
        hs_code="9030.33.3800",
        description="Multimeters and instruments for measuring electrical quantities",
        category="Measurement Instruments",
        restricted=False,
        typical_weight_kg=0.9,
    ),
]


def catalog_as_text() -> str:
    """
    Render the catalog as a numbered plain-text
    """
    lines = ["Available HS commodity codes:"]
    for i, rec in enumerate(CATALOG, 1):
        restricted_label = "RESTRICTED" if rec.restricted else "unrestricted"
        lines.append(
            f"{i:2}. HS {rec.hs_code} | {rec.description} "
            f"[{rec.category}, {restricted_label}, ~{rec.typical_weight_kg} kg]"
        )
    return "\n".join(lines)
