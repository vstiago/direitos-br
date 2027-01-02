"""Gera cartões Open Graph PNG 1200x630 quantizados (raiz + 46 subpáginas)."""

from __future__ import annotations

import argparse
import importlib
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ecobr_kit.og_cards import OG_HEIGHT, OG_WIDTH

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

FONT_BOLD_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
)
FONT_REG_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
)
FONT_SERIF_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)

CATEGORY_PALETTE: dict[str, dict[str, str]] = {
    "Família & Moradia": {
        "accent": "#146341",
        "soft": "#EAF5EF",
        "ink": "#103E29",
        "border": "#C6E2D2",
    },
    "Trabalho & INSS": {
        "accent": "#184E8C",
        "soft": "#EAF1FA",
        "ink": "#123A69",
        "border": "#BFD4EE",
    },
    "Bancos & Dívidas": {
        "accent": "#8F4A00",
        "soft": "#FEF4E2",
        "ink": "#663400",
        "border": "#F0D39D",
    },
    "Consumidor": {
        "accent": "#0F5A5A",
        "soft": "#E8F4F4",
        "ink": "#0B4040",
        "border": "#B8DADA",
    },
    "Saúde & SUS": {
        "accent": "#9F2626",
        "soft": "#FCECEC",
        "ink": "#6E1818",
        "border": "#E5B7B7",
    },
    "Tributário & Justiça": {
        "accent": "#5B328A",
        "soft": "#F3EEFA",
        "ink": "#3D1E63",
        "border": "#D5C3ED",
    },
    "MEI, Educação & PcD": {
        "accent": "#28587B",
        "soft": "#EDF3F8",
        "ink": "#1A3E57",
        "border": "#C2D5E4",
    },
}

ROOT_OG_SPEC: dict[str, Any] = {
    "category": "Plataforma Cívica",
    "headline": "48 Calculadoras Gratuitas de Direitos no Brasil",
    "subtitle": (
        "Simule Bolsa Família, BPC, Salário CLT/IRPF, Rescisão, INSS, MCMV, "
        "Consumidor, Saúde/SUS, Pix MED, Impostos e Justiça — 100% no navegador."
    ),
    "pills": [
        "7 Domínios & Regras 2026/2027",
        "Aritmética Exata em Centavos",
        "Sem cadastro · Código MIT",
    ],
    "url_label": "vstiago.github.io/direitos-br/",
}

OG_PILLS_BY_SLUG: dict[str, tuple[str, str, str]] = {
    "bolsa-familia": (
        "11 Programas Sociais",
        "Piso R$ 691 (Out/26)",
        "BPC / Luz / Gás / Pé-de-Meia",
    ),
    "emprego": ("Regra de Proteção 50%", "Retorno Garantido 36m", "Simulador Carteira x BF"),
    "mcmv": ("Faixas 1 a 4 (2026)", "Portaria MCID nº 333", "Subsídio & Parcela"),
    "reforma-casa-brasil": ("MCID / Fundo Social", "Juros 0,99% a.m.", "Parcela Price / SAC"),
    "inquilinato": ("Lei nº 8.245/1991", "Multa Proporcional", "Garantia & Benfeitorias"),
    "distrato-imovel": ("Lei nº 13.786/2018", "Retenção 25% ou 50%", "Atraso 180d + Aluguel"),
    "salario-liquido": ("IRPF Isento até R$ 5 mil", "INSS + Salário-Família", "Lei nº 15.270/2025"),
    "rescisao": ("TRCT, Férias e 13º", "Aviso Lei nº 12.506", "Multa FGTS 40% / 20%"),
    "seguro-desemprego": ("3 a 5 Parcelas", "Teto & Média Salarial", "Carência Solicitação"),
    "abono": ("PIS / PASEP 2026", "Teto 2 SM Ano-Base", "Proporcional por Meses"),
    "fgts-saque-aniversario": ("Tabela 7 Faixas", "Multa 40% x Retenção", "Retorno no 25º Mês"),
    "empregado-domestico": ("LC nº 150/2015", "Guia DAE eSocial", "Patronal + FGTS 3,2%"),
    "adicionais-clt": ("Hora Extra 50% / 100%", "Noturno 52m30s & Risco", "DSR & Estabilidades"),
    "inss": ("6 Regras EC 103/2019", "Pontos & Pedágios", "Estimativa de RMI"),
    "incapacidade": ("Auxílio-Doença B31/B91", "Salário-Maternidade", "Pensão por Morte"),
    "mei": ("DAS 2026 & Teto R$ 81k", "Excesso 20% / LC 238", "Comparador CLT x PJ"),
    "acredita": ("Lei nº 14.995/2024", "1º Passo (CadÚnico)", "ProCred 360 MEI / ME"),
    "move-brasil": ("Frota & Caminhoneiros", "Apps, Táxi & Entregador", "Prazo gov.br 10d"),
    "pronaf": ("Custeio & Investimento", "Café / Agroecologia / B", "Limites SAFRA / CAF"),
    "paa": ("Lei nº 14.628/2023", "5 Modalidades / CONAB", "Teto R$ 15k a R$ 30k"),
    "prouni-fies": ("Bolsa 100% / 50%", "FIES Social (1/2 SM)", "Critérios ENEM / MEC"),
    "pe-de-meia-licenciaturas": ("CAPES / Edital 2026", "R$ 1.050/mês (48m)", "ENEM >= 650 Pontos"),
    "passe-livre-pcd": (
        "Portarias 2026 (<= 1 SM)",
        "Acompanhante + INSS API",
        "Credencial Digital 15d",
    ),
    "isencao-veiculo-pcd": (
        "IPI 2026 / LC 214 (2027)",
        "IOF + Separação ICMS",
        "STF ADIs 7779 / 7790",
    ),
    "prioridades-meia-entrada": (
        "Lei nº 14.626/2023",
        "80+ / PcD / TEA / Doador",
        "Meia 50% & ID Jovem",
    ),
    "cnh-social": ("Lei nº 15.153/2025", "CadÚnico & Toxicológico", "Detran UF / Editais"),
    "seguro-defeso": ("Lei nº 15.399/2026", "Até 5 Parcelas de 1 SM", "Pescador Artesanal RGP"),
    "transito-ctb": ("CNH 20 / 30 / 40 Pontos", "Desconto SNE 40%", "Art. 267 & Decadência"),
    "cdc": ("Arrependimento 7 Dias", "Vício 30d/90d & Tema 929", "Procon / JEC 20-40 SM"),
    "anac": ("Res. 400 + 813/819-2026", "Assistência 1h / 2h / 4h", "Overbooking 250/500 DES"),
    "aneel": ("REN 1.000/2021 + PRODIST", "Dano Elétrico (PID)", "Corte & Religação 24h"),
    "anatel": ("Novo RGC Res. 765/2023", "Fidelidade Proporcional", "Contestação 3a / 30d"),
    "ans": ("RN 566 / 623 & ADI 7265", "Prazos Urgência & Rol", "Reembolso & NIP ANS"),
    "onibus-antt": (
        "Res. ANTT nº 6.033/2023",
        "Idoso & ID Jovem (100/50%)",
        "Remarcação & Bagagem",
    ),
    "farmacia-popular": (
        "41 Itens 100% Gratuitos",
        "Dignidade Menstrual",
        "Fraldas & Validade 180d",
    ),
    "rename": ("CBAF, CESAF e CEAF", "LME (Grupo 1A / 1B / 2)", "Oncologia 30d / 60d"),
    "falta-sus": ("Ouvidoria SUS Disque 136", "DPE / DPU Saúde (5 SM)", "STF Temas 6 / 1234"),
    "pix-med": ("Pix MED 2.0 (80 Dias)", "Res. BCB nº 493 / IN 766", "Pacote Essencial CMN"),
    "rotativo-consignado": ("Teto 100% Lei 14.690", "Margem INSS/BPC/CLT", "Crédito Trabalhador"),
    "superendividamento": ("Lei nº 14.181/2021", "Mínimo Existencial", "Plano Repactuação 5a"),
    "negativacao": ("CDC Art. 43 (5d / 5a)", "Súmulas 323/359/385/548", "Liminar & Dano Moral"),
    "ir-doenca-grave": (
        "Lei nº 7.713/88 (18 Doenças)",
        "Súmulas 598 & 627 STJ",
        "Retroativo 60 Meses",
    ),
    "irpf-anual": ("Simplificado x Completa", "Redutor R$ 60k / 88,2k", "Altas Rendas Lei 15.270"),
    "cashback-reforma": (
        "LC nº 214/2025 (CBS/IBS)",
        "100% Gás & 50-100% Luz",
        "Cronograma 2026 -> 2027",
    ),
    "gratuidade-justica": (
        "CPC 98 + DPU 2 SM / 5 SM",
        "CLT 40% RGPS (Art. 790)",
        "JEC / JEF até 60 SM",
    ),
    "pensao-alimenticia": (
        "Prisão 3 Parcelas (528)",
        "Limite Folha 50%",
        "Súmulas 309/358/621 STJ",
    ),
    "juros-bancarios": (
        "10 Modalidades BCB SGS",
        "Tema 27 STJ (sem CET)",
        "Cheque Especial 8% a.m.",
    ),
    "ranking-bancos-bcb": (
        "BCB RDR Trimestral",
        "Aviso Não Comercial",
        "Clientes CCS/SCR",
    ),
}


def _load_pil() -> tuple[Any, Any, Any]:
    pil_image = importlib.import_module("PIL.Image")
    pil_draw = importlib.import_module("PIL.ImageDraw")
    pil_font = importlib.import_module("PIL.ImageFont")
    return pil_image, pil_draw, pil_font


def _get_font(pil_font: Any, candidates: tuple[str, ...], size: int) -> Any:
    for path in candidates:
        if Path(path).is_file():
            return pil_font.truetype(path, size)
    return pil_font.load_default(size=size)


def _text_width(draw: Any, text: str, font: Any) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return int(bbox[2] - bbox[0])


def _wrap_text(
    draw: Any,
    text: str,
    font: Any,
    max_width: int,
    max_lines: int,
) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    idx = 0
    while idx < len(words) and len(lines) < max_lines:
        cur = words[idx]
        idx += 1
        while idx < len(words):
            candidate = f"{cur} {words[idx]}"
            if _text_width(draw, candidate, font) <= max_width:
                cur = candidate
                idx += 1
            else:
                break
        lines.append(cur)

    if idx < len(words) and lines:
        last = f"{lines[-1]}..."
        while _text_width(draw, last, font) > max_width and " " in last:
            last = last.rsplit(" ", 1)[0].rstrip(".,;:") + "..."
        while _text_width(draw, last, font) > max_width and len(last) > 8:
            last = last[:-4].rstrip() + "..."
        lines[-1] = last
    return lines


def _draw_emblem(draw: Any, pil_font: Any, accent: str) -> None:
    """Desenha emblema cívico compacto no cabeçalho esquerdo (46x46 px)."""
    draw.rounded_rectangle([94, 58, 140, 104], radius=10, fill=accent)
    draw.polygon(
        [(117, 67), (130, 72), (129, 85), (117, 95), (105, 85), (104, 72)],
        fill="#FFFFFF",
    )
    draw.line([(111, 81), (116, 86), (124, 76)], fill=accent, width=3)


def _render_card_png(
    *,
    category: str,
    headline: str,
    subtitle: str,
    pills: Sequence[str],
    url_label: str,
    dest_path: Path,
) -> Path:
    pil_image, pil_draw, pil_font = _load_pil()
    palette = CATEGORY_PALETTE.get(
        category,
        {
            "accent": "#146341",
            "soft": "#EAF5EF",
            "ink": "#103E29",
            "border": "#C6E2D2",
        },
    )

    img = pil_image.new("RGB", (OG_WIDTH, OG_HEIGHT), "#FAF8F3")
    draw = pil_draw.Draw(img)

    # Moldura e folha central
    draw.rounded_rectangle(
        [34, 28, OG_WIDTH - 34, OG_HEIGHT - 28],
        radius=22,
        fill="#FFFFFF",
        outline="#E2DACB",
        width=2,
    )
    # Faixa de categoria à esquerda
    draw.rounded_rectangle([60, 58, 70, OG_HEIGHT - 58], radius=5, fill=palette["accent"])

    # Cabeçalho: emblema + marca
    _draw_emblem(draw, pil_font, "#146341")
    f_brand = _get_font(pil_font, FONT_SERIF_CANDIDATES, 29)
    f_brand_sub = _get_font(pil_font, FONT_BOLD_CANDIDATES, 13)
    draw.text((156, 56), "direitos-br", font=f_brand, fill="#146341")
    draw.text((156, 91), "CIDADANIA · 2026 / 2027", font=f_brand_sub, fill="#556474")

    # Pílulas no canto superior direito (calculadas dinamicamente sem corte)
    f_badge = _get_font(pil_font, FONT_BOLD_CANDIDATES, 15)
    top_badges = [
        (category.upper(), palette["soft"], palette["border"], palette["ink"]),
        ("100% OFFLINE · SEM CADASTRO", "#EAF5EF", "#C6E2D2", "#103E29"),
    ]
    right_cursor = OG_WIDTH - 68
    for label, bg, border, fg in reversed(top_badges):
        pw = _text_width(draw, label, f_badge) + 28
        px0 = right_cursor - pw
        draw.rounded_rectangle(
            [px0, 62, right_cursor, 98],
            radius=18,
            fill=bg,
            outline=border,
            width=2,
        )
        draw.text((px0 + 14, 71), label, font=f_badge, fill=fg)
        right_cursor = px0 - 12

    draw.line([(94, 126), (OG_WIDTH - 68, 126)], fill="#E2DACB", width=2)

    # Título principal (auto-ajuste 46 -> 34 px em até 2 linhas)
    max_text_w = OG_WIDTH - 162
    f_headline: Any = None
    headline_lines: list[str] = []
    for size in (46, 42, 38, 34):
        cand_font = _get_font(pil_font, FONT_BOLD_CANDIDATES, size)
        wrapped = _wrap_text(draw, headline, cand_font, max_text_w, max_lines=2)
        if len(wrapped) <= 2 and all(
            _text_width(draw, ln, cand_font) <= max_text_w for ln in wrapped
        ):
            f_headline = cand_font
            headline_lines = wrapped
            break
    if f_headline is None:
        f_headline = _get_font(pil_font, FONT_BOLD_CANDIDATES, 32)
        headline_lines = _wrap_text(draw, headline, f_headline, max_text_w, max_lines=2)

    y_cursor = 152
    for ln in headline_lines:
        draw.text((94, y_cursor), ln, font=f_headline, fill="#182430")
        y_cursor += 56

    # Subtítulo descritivo (até 3 linhas)
    f_sub = _get_font(pil_font, FONT_REG_CANDIDATES, 24)
    sub_lines = _wrap_text(draw, subtitle, f_sub, max_text_w, max_lines=3)
    y_sub = max(y_cursor + 16, 238)
    for ln in sub_lines:
        draw.text((94, y_sub), ln, font=f_sub, fill="#3D4C5C")
        y_sub += 35

    # Até 3 chips de destaque
    f_pill = _get_font(pil_font, FONT_BOLD_CANDIDATES, 18)
    px = 94
    py = 440
    for feat in pills[:3]:
        pw = _text_width(draw, feat, f_pill) + 30
        if px + pw > OG_WIDTH - 68:
            continue
        draw.rounded_rectangle(
            [px, py, px + pw, py + 42],
            radius=10,
            fill="#F3EFE6",
            outline="#C9BEAB",
            width=2,
        )
        draw.text((px + 15, py + 11), feat, font=f_pill, fill="#182430")
        px += pw + 12

    # Rodapé
    draw.line([(94, 510), (OG_WIDTH - 68, 510)], fill="#E2DACB", width=2)
    f_url = _get_font(pil_font, FONT_BOLD_CANDIDATES, 20)
    f_foot = _get_font(pil_font, FONT_REG_CANDIDATES, 19)
    draw.text((94, 534), url_label, font=f_url, fill=palette["accent"])
    foot_right = "Gratuito · Sem CPF/NIS · Código MIT"
    fr_w = _text_width(draw, foot_right, f_foot)
    draw.text((OG_WIDTH - 68 - fr_w, 534), foot_right, font=f_foot, fill="#556474")

    quantized = img.quantize(
        colors=64,
        method=pil_image.Quantize.FASTOCTREE,
        dither=pil_image.Dither.NONE,
    )
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    quantized.save(dest_path, format="PNG", optimize=True)
    return dest_path


def render_root_og_card(dest_path: Path = ROOT_DIR / "web" / "og-image.png") -> Path:
    """Gera o cartão Open Graph principal da raiz `web/og-image.png`."""
    return _render_card_png(
        category=str(ROOT_OG_SPEC["category"]),
        headline=str(ROOT_OG_SPEC["headline"]),
        subtitle=str(ROOT_OG_SPEC["subtitle"]),
        pills=list(ROOT_OG_SPEC["pills"]),
        url_label=str(ROOT_OG_SPEC["url_label"]),
        dest_path=dest_path,
    )


def render_calculator_og_card(
    *,
    slug: str,
    title: str,
    description: str,
    category: str,
    dest_path: Path,
    pills: Sequence[str] | None = None,
) -> Path:
    """Gera cartão Open Graph 1200x630 quantizado para uma calculadora específica."""
    chosen_pills = list(pills) if pills is not None else list(OG_PILLS_BY_SLUG[slug])
    return _render_card_png(
        category=category,
        headline=title,
        subtitle=description,
        pills=chosen_pills,
        url_label=f"vstiago.github.io/direitos-br/{slug}/",
        dest_path=dest_path,
    )


def generate_site_og_cards(
    cards: Sequence[tuple[str, str, str, str]],
    output_dir: Path,
    *,
    write_root: bool = True,
) -> list[Path]:
    """Gera os cartões OG (`og/<slug>.png` + opcional `og-image.png`) em `output_dir`."""
    written: list[Path] = []
    if write_root:
        written.append(render_root_og_card(output_dir / "og-image.png"))
    og_dir = output_dir / "og"
    og_dir.mkdir(parents=True, exist_ok=True)
    for slug, title, description, category in cards:
        written.append(
            render_calculator_og_card(
                slug=slug,
                title=title,
                description=description,
                category=category,
                dest_path=og_dir / f"{slug}.png",
            )
        )
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gera cartões Open Graph PNG 1200x630 quantizados (raiz + 46 sub-ferramentas)."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT_DIR / "web",
        help="Diretório destino do site compilado (gera <output-dir>/og/<slug>.png).",
    )
    parser.add_argument(
        "--root-only",
        action="store_true",
        help="Regenera apenas o cartão principal web/og-image.png.",
    )
    args = parser.parse_args(argv)

    if args.root_only:
        root_out = (
            args.output_dir
            if args.output_dir.suffix == ".png"
            else args.output_dir / "og-image.png"
        )
        path = render_root_og_card(root_out)
        print(f"OK: cartão raiz gerado em {path} ({path.stat().st_size:,} bytes).")
        return 0

    from scripts.build_web_pages import CATEGORY_FOR_SLUG, extract_calculator_pages

    base_html = (ROOT_DIR / "web" / "index.html").read_text(encoding="utf-8")
    pages = extract_calculator_pages(base_html)
    cards = [
        (page.slug, page.title, page.description, CATEGORY_FOR_SLUG[page.slug]) for page in pages
    ]
    paths = generate_site_og_cards(cards, args.output_dir, write_root=True)
    max_bytes = max(p.stat().st_size for p in paths)
    total_bytes = sum(p.stat().st_size for p in paths)
    print(
        f"OK: {len(paths)} cartões OG 1200x630 gerados em {args.output_dir} "
        f"(total: {total_bytes:,} bytes, máx: {max_bytes:,} bytes)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
