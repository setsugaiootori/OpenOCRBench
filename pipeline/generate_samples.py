#!/usr/bin/env python3
"""
Generate the 4 OpenOCRBench benchmark PDFs, ground-truth Markdown files,
metadata manifest, and crisp WebP page-1 preview thumbnails.

Documents:
  1. invoice-en.pdf         - Multi-column B2B SaaS invoice with itemized table & PII fields
  2. financial-table-zh.pdf - Bilingual Chinese/English quarterly earnings table (CJK fonts)
  3. arxiv-math-2col.pdf    - Dense two-column ML paper excerpt with formulas & reading-order test
  4. scanned-contract.pdf   - 150-DPI rasterized, slightly skewed (1.45 deg) image-only NDA scan

Usage:
  python3 generate_samples.py --out-dir /content/bench_samples
"""

from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def register_cjk_font() -> tuple[str, str]:
    """Find and register a real CJK TTF/OTF font so Chinese renders crisp on Linux/Colab/Windows."""
    candidates = [
        # Linux / Colab Noto Sans CJK or WenQuanYi
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
        ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", 0),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
        ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 0),
        ("/usr/share/fonts/truetype/arphic/uming.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc", 0),
        # Windows fallback
        ("C:/Windows/Fonts/simhei.ttf", None),
        ("/mnt/c/Windows/Fonts/simhei.ttf", None),
        ("C:/Windows/Fonts/msyh.ttc", 0),
        ("/mnt/c/Windows/Fonts/msyh.ttc", 0),
    ]
    for path, subfont in candidates:
        if os.path.exists(path):
            try:
                if subfont is not None:
                    pdfmetrics.registerFont(TTFont("CJKRegular", path, subfontIndex=subfont))
                else:
                    pdfmetrics.registerFont(TTFont("CJKRegular", path))
                print(f"[fonts] Registered CJK TTF font: {path}")
                # Try to find a bold variant if available
                bold_candidates = [
                    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
                    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", 0),
                    ("C:/Windows/Fonts/msyhbd.ttc", 0),
                    ("/mnt/c/Windows/Fonts/msyhbd.ttc", 0),
                ]
                for bpath, bsub in bold_candidates:
                    if os.path.exists(bpath):
                        try:
                            pdfmetrics.registerFont(TTFont("CJKBold", bpath, subfontIndex=bsub))
                            print(f"[fonts] Registered CJK Bold font: {bpath}")
                            return "CJKRegular", "CJKBold"
                        except Exception:
                            pass
                return "CJKRegular", "CJKRegular"
            except Exception as exc:
                print(f"[fonts] Failed registering {path}: {exc}")

    # Last resort: built-in CID font (note: PyMuPDF renders CID fonts well if CJK system fonts exist)
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    print("[fonts] WARNING: Falling back to STSong-Light CID font")
    return "STSong-Light", "STSong-Light"


def build_invoice_en(pdf_path: Path) -> tuple[str, list[str]]:
    """Build Document 1: B2B SaaS Invoice (EN)."""
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0f172a")
    slate = colors.HexColor("#475569")
    cobalt = colors.HexColor("#1d4ed8")
    border = colors.HexColor("#cbd5e1")
    bg_soft = colors.HexColor("#f8fafc")

    s_title = ParagraphStyle("InvTitle", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=20, textColor=navy, leading=24)
    s_sub = ParagraphStyle("InvSub", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, textColor=slate, leading=13)
    s_label = ParagraphStyle("InvLabel", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=cobalt, leading=11)
    s_body = ParagraphStyle("InvBody", parent=styles["Normal"], fontName="Helvetica", fontSize=9.2, textColor=navy, leading=13.2)
    s_body_b = ParagraphStyle("InvBodyB", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=9.2, textColor=navy, leading=13.2)
    s_right = ParagraphStyle("InvRight", parent=s_body, alignment=2)
    s_right_b = ParagraphStyle("InvRightB", parent=s_body_b, alignment=2)
    s_small = ParagraphStyle("InvSmall", parent=styles["Normal"], fontName="Helvetica", fontSize=8.2, textColor=slate, leading=11.5)

    story = []

    # Multi-column header
    header_data = [
        [
            Paragraph("CLOUDFORGE INFRASTRUCTURE INC.", s_title),
            Paragraph("<b>TAX INVOICE</b><br/><font size='9.5' color='#475569'>Invoice #: INV-2026-0418</font>", ParagraphStyle("HR", parent=s_body, alignment=2, fontSize=13, leading=17)),
        ],
        [
            Paragraph("548 Market Street, Suite 41200<br/>San Francisco, CA 94104, USA<br/>billing@cloudforge-infra.example | +1 (415) 555-0148<br/>Federal Tax ID: 94-3829104", s_sub),
            Paragraph("Issue Date: October 12, 2026<br/>Due Date: November 11, 2026<br/>PO Number: PO-2026-9914<br/>Payment Terms: Net 30", ParagraphStyle("HR2", parent=s_sub, alignment=2)),
        ],
    ]
    header_tbl = Table(header_data, colWidths=[4.2 * inch, 3.0 * inch])
    header_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("LINEBELOW", (0, 1), (-1, 1), 1.2, cobalt),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
            ]
        )
    )
    story.append(header_tbl)
    story.append(Spacer(1, 14))

    # Bill To / Account Summary 2-column block
    bill_data = [
        [
            Paragraph("BILL TO", s_label),
            Paragraph("SERVICE METADATA & SUPPORT", s_label),
        ],
        [
            Paragraph(
                "<b>Northstar AI Labs LLC</b><br/>"
                "Attn: Hannah Lin, Accounts Payable<br/>"
                "1201 Third Avenue, Floor 18, Seattle, WA 98101<br/>"
                "Email: ap-billing@northstar-labs.example<br/>"
                "Phone: +1 (206) 555-0194",
                s_body,
            ),
            Paragraph(
                "Account ID: ACCT-8842-9910<br/>"
                "Billing Period: Sep 01, 2026 - Sep 30, 2026<br/>"
                "Dedicated VPC Gateway: 198.51.100.42<br/>"
                "Currency: USD ($)<br/>"
                "Contract Tier: Enterprise Annual",
                s_body,
            ),
        ],
    ]
    bill_tbl = Table(bill_data, colWidths=[3.7 * inch, 3.5 * inch])
    bill_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, -1), bg_soft),
                ("BOX", (0, 0), (-1, -1), 0.6, border),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
            ]
        )
    )
    story.append(bill_tbl)
    story.append(Spacer(1, 16))

    # Itemized Line Items Table
    story.append(Paragraph("ITEMIZED USAGE & SUBSCRIPTION CHARGES", s_label))
    story.append(Spacer(1, 6))

    th_style = ParagraphStyle("TH", parent=s_body_b, textColor=colors.white, fontSize=8.8)
    th_right = ParagraphStyle("THR", parent=th_style, alignment=2)

    line_items = [
        [
            Paragraph("SKU", th_style),
            Paragraph("Description", th_style),
            Paragraph("Qty", th_right),
            Paragraph("Unit Price", th_right),
            Paragraph("Amount", th_right),
        ],
        [
            Paragraph("GPU-L4-8X", s_body),
            Paragraph("Enterprise GPU Cluster (8x NVIDIA L4 24GB, hourly)", s_body),
            Paragraph("720", s_right),
            Paragraph("$1.45", s_right),
            Paragraph("$1,044.00", s_right_b),
        ],
        [
            Paragraph("VEC-250M", s_body),
            Paragraph("Managed Vector Index Hosting (250M embeddings, HA)", s_body),
            Paragraph("1", s_right),
            Paragraph("$680.00", s_right),
            Paragraph("$680.00", s_right_b),
        ],
        [
            Paragraph("SEC-VPC", s_body),
            Paragraph("SOC2 Audit Logging & Dedicated Private VPC Peering", s_body),
            Paragraph("1", s_right),
            Paragraph("$450.00", s_right),
            Paragraph("$450.00", s_right_b),
        ],
        [
            Paragraph("OCR-PIPE", s_body),
            Paragraph("Document Ingestion Pipeline (500K pages batch quota)", s_body),
            Paragraph("500", s_right),
            Paragraph("$0.42", s_right),
            Paragraph("$210.00", s_right_b),
        ],
    ]
    item_tbl = Table(line_items, colWidths=[0.95 * inch, 3.55 * inch, 0.65 * inch, 0.95 * inch, 1.1 * inch])
    item_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_soft]),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(item_tbl)
    story.append(Spacer(1, 14))

    # Totals block aligned right alongside Remittance Notes on left
    totals_tbl = Table(
        [
            [Paragraph("Subtotal", s_body), Paragraph("$2,384.00", s_right)],
            [Paragraph("Sales Tax (8.5%)", s_body), Paragraph("$202.64", s_right)],
            [Paragraph("SLA Uptime Credit", s_body), Paragraph("-$120.00", s_right)],
            [Paragraph("<b>TOTAL DUE (USD)</b>", s_body_b), Paragraph("<b>$2,466.64</b>", s_right_b)],
        ],
        colWidths=[1.6 * inch, 1.2 * inch],
    )
    totals_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 3), (-1, 3), 1.0, navy),
                ("BACKGROUND", (0, 3), (-1, 3), colors.HexColor("#eff6ff")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("BOX", (0, 0), (-1, -1), 0.5, border),
            ]
        )
    )

    remit_para = Paragraph(
        "<b>REMITTANCE & WIRE INSTRUCTIONS</b><br/>"
        "Bank: Silicon Valley Commercial Bank, San Francisco, CA<br/>"
        "ACH Routing: 121000358 | Account: 4401928374<br/>"
        "Reference: INV-2026-0418 / PO-2026-9914<br/>"
        "Late balances accrue 1.5% monthly interest after 30 days.<br/>"
        "Questions? Contact billing@cloudforge-infra.example.",
        s_small,
    )

    bottom_tbl = Table([[remit_para, totals_tbl]], colWidths=[4.3 * inch, 2.9 * inch])
    bottom_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(bottom_tbl)
    doc.build(story)

    ground_truth = """# CLOUDFORGE INFRASTRUCTURE INC.

## TAX INVOICE
- **Invoice #:** INV-2026-0418
- **Issue Date:** October 12, 2026
- **Due Date:** November 11, 2026
- **PO Number:** PO-2026-9914
- **Payment Terms:** Net 30

**Vendor:**
548 Market Street, Suite 41200, San Francisco, CA 94104, USA
billing@cloudforge-infra.example | +1 (415) 555-0148
Federal Tax ID: 94-3829104

### BILL TO
**Northstar AI Labs LLC**
Attn: Hannah Lin, Accounts Payable
1201 Third Avenue, Floor 18, Seattle, WA 98101
Email: ap-billing@northstar-labs.example
Phone: +1 (206) 555-0194

### SERVICE METADATA & SUPPORT
- Account ID: ACCT-8842-9910
- Billing Period: Sep 01, 2026 - Sep 30, 2026
- Dedicated VPC Gateway: 198.51.100.42
- Currency: USD ($)
- Contract Tier: Enterprise Annual

## ITEMIZED USAGE & SUBSCRIPTION CHARGES

| SKU | Description | Qty | Unit Price | Amount |
| :--- | :--- | ---: | ---: | ---: |
| GPU-L4-8X | Enterprise GPU Cluster (8x NVIDIA L4 24GB, hourly) | 720 | $1.45 | $1,044.00 |
| VEC-250M | Managed Vector Index Hosting (250M embeddings, HA) | 1 | $680.00 | $680.00 |
| SEC-VPC | SOC2 Audit Logging & Dedicated Private VPC Peering | 1 | $450.00 | $450.00 |
| OCR-PIPE | Document Ingestion Pipeline (500K pages batch quota) | 500 | $0.42 | $210.00 |

### SUMMARY
| Item | Amount |
| :--- | ---: |
| Subtotal | $2,384.00 |
| Sales Tax (8.5%) | $202.64 |
| SLA Uptime Credit | -$120.00 |
| **TOTAL DUE (USD)** | **$2,466.64** |

### REMITTANCE & WIRE INSTRUCTIONS
Bank: Silicon Valley Commercial Bank, San Francisco, CA
ACH Routing: 121000358 | Account: 4401928374
Reference: INV-2026-0418 / PO-2026-9914
Late balances accrue 1.5% monthly interest after 30 days.
Questions? Contact billing@cloudforge-infra.example.
"""
    key_cells = [
        "INV-2026-0418",
        "PO-2026-9914",
        "GPU-L4-8X",
        "720",
        "$1.45",
        "$1,044.00",
        "VEC-250M",
        "$680.00",
        "SEC-VPC",
        "$450.00",
        "OCR-PIPE",
        "500",
        "$0.42",
        "$210.00",
        "$2,384.00",
        "$202.64",
        "-$120.00",
        "$2,466.64",
    ]
    return ground_truth.strip(), key_cells


def build_financial_table_zh(pdf_path: Path, cjk_reg: str, cjk_bold: str) -> tuple[str, list[str]]:
    """Build Document 2: Chinese/Bilingual Quarterly Financial Earnings Table."""
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    navy = colors.HexColor("#0f172a")
    cobalt = colors.HexColor("#1e40af")
    slate = colors.HexColor("#475569")
    border = colors.HexColor("#cbd5e1")
    bg_tint = colors.HexColor("#f1f5f9")
    bg_header = colors.HexColor("#1e293b")
    bg_sub = colors.HexColor("#e2e8f0")

    s_title = ParagraphStyle("ZhTitle", fontName=cjk_bold, fontSize=16, textColor=navy, leading=22)
    s_sub = ParagraphStyle("ZhSub", fontName=cjk_reg, fontSize=9.5, textColor=slate, leading=14)
    s_sec = ParagraphStyle("ZhSec", fontName=cjk_bold, fontSize=11, textColor=cobalt, leading=16)
    s_body = ParagraphStyle("ZhBody", fontName=cjk_reg, fontSize=9.2, textColor=navy, leading=14.5)
    s_cell = ParagraphStyle("ZhCell", fontName=cjk_reg, fontSize=8.6, textColor=navy, leading=12.5)
    s_cell_b = ParagraphStyle("ZhCellB", fontName=cjk_bold, fontSize=8.6, textColor=navy, leading=12.5)
    s_cell_r = ParagraphStyle("ZhCellR", fontName=cjk_reg, fontSize=8.6, textColor=navy, leading=12.5, alignment=2)
    s_cell_rb = ParagraphStyle("ZhCellRB", fontName=cjk_bold, fontSize=8.6, textColor=navy, leading=12.5, alignment=2)
    s_th = ParagraphStyle("ZhTH", fontName=cjk_bold, fontSize=8.5, textColor=colors.white, leading=12, alignment=1)
    s_th_dark = ParagraphStyle("ZhTHDark", fontName=cjk_bold, fontSize=8.3, textColor=navy, leading=12, alignment=1)
    s_note = ParagraphStyle("ZhNote", fontName=cjk_reg, fontSize=8.0, textColor=slate, leading=12)

    story = []
    story.append(Paragraph("星云智能科技有限公司 2026年第三季度财务摘要", s_title))
    story.append(Paragraph("Nebula AI Technologies Co., Ltd. — Q3 2026 Unaudited Financial Highlights (股票代码: 688912.SH)", s_sub))
    story.append(Spacer(1, 8))

    # Metadata bar
    meta_tbl = Table(
        [[
            Paragraph("报告期: 2026年7月1日 - 2026年9月30日", s_cell),
            Paragraph("货币单位: 人民币百万元 (RMB Millions)", s_cell),
            Paragraph("会计准则: 中国企业会计准则 / IFRS", s_cell_r),
        ]],
        colWidths=[60 * mm, 62 * mm, 56 * mm],
    )
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg_tint),
                ("LINEABOVE", (0, 0), (-1, 0), 1.2, cobalt),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, border),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 12))

    # Highlights
    story.append(Paragraph("一、季度业绩亮点 (Executive Highlights)", s_sec))
    story.append(Spacer(1, 4))
    bullets = [
        "- 2026年第三季度营业总收入达到人民币 4,826.50 百万元，同比增长 37.4%，环比增长 9.9%。",
        "- 云与AI基础设施业务收入为 2,914.30 百万元，同比增长 47.2%，占总收入比重提升至 60.4%。",
        "- 企业文档智能（Document AI SaaS）季度收入达 1,182.70 百万元，净美元留存率（NDR）维持在 124.5%。",
        "- 归属于母公司股东的净利润为 812.45 百万元，同比增长 52.1%，毛利率由去年同期的 62.0% 提升至 64.0%。",
    ]
    for b in bullets:
        story.append(Paragraph(b, s_body))
        story.append(Spacer(1, 3))

    story.append(Spacer(1, 10))
    story.append(Paragraph("二、核心合并利润表及现金流指标 (Key Financial Metrics)", s_sec))
    story.append(Spacer(1, 6))

    # Financial table with grouped top header (SPAN merged cells!)
    table_data = [
        [
            Paragraph("核心财务指标<br/>Financial Metric", s_th),
            Paragraph("年度同比 (Year-over-Year)", s_th),
            "",
            "",
            Paragraph("季度环比 (Quarter-over-Quarter)", s_th),
            "",
        ],
        [
            "",
            Paragraph("2026 Q3", s_th_dark),
            Paragraph("2025 Q3", s_th_dark),
            Paragraph("同比 YoY", s_th_dark),
            Paragraph("2026 Q2", s_th_dark),
            Paragraph("环比 QoQ", s_th_dark),
        ],
        [
            Paragraph("营业总收入 (Total Revenue)", s_cell_b),
            Paragraph("4,826.50", s_cell_rb),
            Paragraph("3,512.80", s_cell_r),
            Paragraph("+37.4%", s_cell_rb),
            Paragraph("4,390.20", s_cell_r),
            Paragraph("+9.9%", s_cell_r),
        ],
        [
            Paragraph("　其中：云与AI基础设施 (Cloud & AI)", s_cell),
            Paragraph("2,914.30", s_cell_r),
            Paragraph("1,980.40", s_cell_r),
            Paragraph("+47.2%", s_cell_r),
            Paragraph("2,610.00", s_cell_r),
            Paragraph("+11.7%", s_cell_r),
        ],
        [
            Paragraph("　其中：企业文档智能 (Doc AI SaaS)", s_cell),
            Paragraph("1,182.70", s_cell_r),
            Paragraph("845.10", s_cell_r),
            Paragraph("+39.9%", s_cell_r),
            Paragraph("1,088.50", s_cell_r),
            Paragraph("+8.7%", s_cell_r),
        ],
        [
            Paragraph("　其中：生态与硬件服务 (Other)", s_cell),
            Paragraph("729.50", s_cell_r),
            Paragraph("687.30", s_cell_r),
            Paragraph("+6.1%", s_cell_r),
            Paragraph("691.70", s_cell_r),
            Paragraph("+5.5%", s_cell_r),
        ],
        [
            Paragraph("毛利润 (Gross Profit)", s_cell_b),
            Paragraph("3,088.96", s_cell_rb),
            Paragraph("2,177.94", s_cell_r),
            Paragraph("+41.8%", s_cell_rb),
            Paragraph("2,796.55", s_cell_r),
            Paragraph("+10.5%", s_cell_r),
        ],
        [
            Paragraph("毛利率 (Gross Margin)", s_cell),
            Paragraph("64.0%", s_cell_r),
            Paragraph("62.0%", s_cell_r),
            Paragraph("+2.0pp", s_cell_r),
            Paragraph("63.7%", s_cell_r),
            Paragraph("+0.3pp", s_cell_r),
        ],
        [
            Paragraph("研发费用 (R&amp;D Expenses)", s_cell),
            Paragraph("965.30", s_cell_r),
            Paragraph("772.82", s_cell_r),
            Paragraph("+24.9%", s_cell_r),
            Paragraph("912.40", s_cell_r),
            Paragraph("+5.8%", s_cell_r),
        ],
        [
            Paragraph("归母净利润 (Net Income)", s_cell_b),
            Paragraph("812.45", s_cell_rb),
            Paragraph("534.10", s_cell_r),
            Paragraph("+52.1%", s_cell_rb),
            Paragraph("726.80", s_cell_r),
            Paragraph("+11.8%", s_cell_r),
        ],
        [
            Paragraph("经营活动现金流净额 (Operating CF)", s_cell_b),
            Paragraph("1,045.80", s_cell_rb),
            Paragraph("698.20", s_cell_r),
            Paragraph("+49.8%", s_cell_rb),
            Paragraph("934.60", s_cell_r),
            Paragraph("+11.9%", s_cell_r),
        ],
    ]

    fin_tbl = Table(table_data, colWidths=[64 * mm, 24 * mm, 24 * mm, 21 * mm, 24 * mm, 21 * mm])
    fin_tbl.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 0), (0, 1)),
                ("SPAN", (1, 0), (3, 0)),
                ("SPAN", (4, 0), (5, 0)),
                ("BACKGROUND", (0, 0), (-1, 0), bg_header),
                ("BACKGROUND", (0, 0), (0, 1), bg_header),
                ("BACKGROUND", (1, 1), (-1, 1), bg_sub),
                ("ROWBACKGROUNDS", (0, 2), (-1, -1), [colors.white, bg_tint]),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(fin_tbl)
    story.append(Spacer(1, 12))

    story.append(Paragraph("三、管理层业绩展望与附注 (Guidance & Notes)", s_sec))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "公司预计2026年第四季度营业总收入将介于人民币 5,150.00 百万元至 5,320.00 百万元之间，对应同比增长约 34.0% 至 38.4%。"
            "本摘要所列财务数据未经审计，仅供参考。外币折算参考2026年9月30日中国人民银行中间价：1 USD = 7.18 RMB。"
            "投资者关系联系邮箱：ir@nebula-ai-tech.example。",
            s_note,
        )
    )

    doc.build(story)

    ground_truth = """# 星云智能科技有限公司 2026年第三季度财务摘要
Nebula AI Technologies Co., Ltd. — Q3 2026 Unaudited Financial Highlights (股票代码: 688912.SH)

- 报告期: 2026年7月1日 - 2026年9月30日
- 货币单位: 人民币百万元 (RMB Millions)
- 会计准则: 中国企业会计准则 / IFRS

## 一、季度业绩亮点 (Executive Highlights)
- 2026年第三季度营业总收入达到人民币 4,826.50 百万元，同比增长 37.4%，环比增长 9.9%。
- 云与AI基础设施业务收入为 2,914.30 百万元，同比增长 47.2%，占总收入比重提升至 60.4%。
- 企业文档智能（Document AI SaaS）季度收入达 1,182.70 百万元，净美元留存率（NDR）维持在 124.5%。
- 归属于母公司股东的净利润为 812.45 百万元，同比增长 52.1%，毛利率由去年同期的 62.0% 提升至 64.0%。

## 二、核心合并利润表及现金流指标 (Key Financial Metrics)

| 核心财务指标 Financial Metric | 2026 Q3 | 2025 Q3 | 同比 YoY | 2026 Q2 | 环比 QoQ |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **营业总收入 (Total Revenue)** | 4,826.50 | 3,512.80 | +37.4% | 4,390.20 | +9.9% |
| 其中：云与AI基础设施 (Cloud & AI) | 2,914.30 | 1,980.40 | +47.2% | 2,610.00 | +11.7% |
| 其中：企业文档智能 (Doc AI SaaS) | 1,182.70 | 845.10 | +39.9% | 1,088.50 | +8.7% |
| 其中：生态与硬件服务 (Other) | 729.50 | 687.30 | +6.1% | 691.70 | +5.5% |
| **毛利润 (Gross Profit)** | 3,088.96 | 2,177.94 | +41.8% | 2,796.55 | +10.5% |
| 毛利率 (Gross Margin) | 64.0% | 62.0% | +2.0pp | 63.7% | +0.3pp |
| 研发费用 (R&D Expenses) | 965.30 | 772.82 | +24.9% | 912.40 | +5.8% |
| **归母净利润 (Net Income)** | 812.45 | 534.10 | +52.1% | 726.80 | +11.8% |
| **经营活动现金流净额 (Operating CF)** | 1,045.80 | 698.20 | +49.8% | 934.60 | +11.9% |

## 三、管理层业绩展望与附注 (Guidance & Notes)
公司预计2026年第四季度营业总收入将介于人民币 5,150.00 百万元至 5,320.00 百万元之间，对应同比增长约 34.0% 至 38.4%。本摘要所列财务数据未经审计，仅供参考。外币折算参考2026年9月30日中国人民银行中间价：1 USD = 7.18 RMB。投资者关系联系邮箱：ir@nebula-ai-tech.example。
"""
    key_cells = [
        "688912.SH",
        "4,826.50",
        "3,512.80",
        "+37.4%",
        "4,390.20",
        "+9.9%",
        "2,914.30",
        "1,980.40",
        "+47.2%",
        "1,182.70",
        "845.10",
        "+39.9%",
        "3,088.96",
        "2,177.94",
        "+41.8%",
        "64.0%",
        "965.30",
        "812.45",
        "+52.1%",
        "1,045.80",
        "698.20",
        "+49.8%",
        "7.18",
    ]
    return ground_truth.strip(), key_cells


def build_arxiv_math_2col(pdf_path: Path) -> tuple[str, list[str]]:
    """Build Document 3: Dense Two-Column ML Research Paper Excerpt with Equations."""
    page_w, page_h = letter
    margin_x = 0.65 * inch
    margin_top = 0.6 * inch
    margin_bottom = 0.6 * inch
    col_gap = 0.28 * inch
    usable_w = page_w - 2 * margin_x
    col_w = (usable_w - col_gap) / 2.0

    # Top full-width frame for title + abstract; two lower frames for columns
    top_frame_h = 2.25 * inch
    cols_h = page_h - margin_top - margin_bottom - top_frame_h - 0.08 * inch

    top_frame = Frame(margin_x, page_h - margin_top - top_frame_h, usable_w, top_frame_h, id="top", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    left_frame = Frame(margin_x, margin_bottom, col_w, cols_h, id="left", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    right_frame = Frame(margin_x + col_w + col_gap, margin_bottom, col_w, cols_h, id="right", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

    doc = BaseDocTemplate(str(pdf_path), pagesize=letter)
    doc.addPageTemplates([PageTemplate(id="TwoCol", frames=[top_frame, left_frame, right_frame])])

    navy = colors.HexColor("#0f172a")
    slate = colors.HexColor("#334155")
    border = colors.HexColor("#94a3b8")

    s_title = ParagraphStyle("PaperTitle", fontName="Times-Bold", fontSize=14.8, leading=18, alignment=1, textColor=navy)
    s_author = ParagraphStyle("PaperAuthor", fontName="Times-Roman", fontSize=9.5, leading=12.5, alignment=1, textColor=slate)
    s_abs_h = ParagraphStyle("AbsH", fontName="Times-Bold", fontSize=9.2, leading=11.5, alignment=1, textColor=navy)
    s_abs = ParagraphStyle("Abs", fontName="Times-Roman", fontSize=8.5, leading=11.3, leftIndent=16, rightIndent=16, textColor=navy, alignment=4)
    s_h1 = ParagraphStyle("H1", fontName="Times-Bold", fontSize=10.0, leading=13, spaceBefore=6, spaceAfter=3, textColor=navy)
    s_body = ParagraphStyle("PBody", fontName="Times-Roman", fontSize=8.7, leading=11.7, spaceAfter=4, textColor=navy, alignment=4)
    s_eq = ParagraphStyle("Eq", fontName="Courier-Bold", fontSize=8.2, leading=11, alignment=1, spaceBefore=3, spaceAfter=4, textColor=navy)
    s_th = ParagraphStyle("PTH", fontName="Times-Bold", fontSize=7.8, leading=10, textColor=navy)
    s_td = ParagraphStyle("PTD", fontName="Times-Roman", fontSize=7.8, leading=10, textColor=navy)
    s_td_r = ParagraphStyle("PTDR", fontName="Times-Roman", fontSize=7.8, leading=10, alignment=2, textColor=navy)

    from reportlab.platypus import FrameBreak

    story = [
        Paragraph("Adaptive Visual Token Compression for High-Resolution Document Parsing", s_title),
        Spacer(1, 5),
        Paragraph("Linus Vance<sup>1</sup>, Mei-Ling Zhou<sup>2</sup>, and Arjun Patel<sup>1</sup>", s_author),
        Paragraph("<sup>1</sup>Institute for Document Intelligence &nbsp;&nbsp; <sup>2</sup>Pacific Vision Research Lab", ParagraphStyle("Aff", parent=s_author, fontSize=8.8)),
        Paragraph("arXiv:2604.08192v2 [cs.CV] — 14 Oct 2026", ParagraphStyle("Arx", parent=s_author, fontSize=8.2, textColor=colors.HexColor("#475569"))),
        Spacer(1, 8),
        Paragraph("Abstract", s_abs_h),
        Spacer(1, 3),
        Paragraph(
            "Converting dense multi-column scientific manuscripts, financial filings, and noisy office scans into clean "
            "structured Markdown remains a central bottleneck for Retrieval-Augmented Generation (RAG). Traditional "
            "pipeline systems cascade separate layout detectors, reading-order heuristics, and OCR recognizers, causing "
            "compounding errors on complex layouts. Conversely, end-to-end Vision-Language Models (VLMs) incur quadratic "
            "attention cost when processing 150-DPI document pages. We propose Adaptive Visual Token Compression (AVTC), "
            "a hybrid multi-scale encoder that achieves 10x token reduction while preserving 97.4% character accuracy "
            "across bilingual text, equations, and nested tables on a single 24GB NVIDIA L4 GPU.",
            s_abs,
        ),
        FrameBreak(),
        # LEFT COLUMN
        Paragraph("1. Introduction", s_h1),
        Paragraph(
            "Enterprise knowledge bases increasingly ingest heterogeneous PDF corpora containing digital-born invoices, "
            "two-column academic papers, and legacy scanned contracts. While text-layer parsers such as PyMuPDF extract "
            "native characters in milliseconds, they fail catastrophically on rasterized pages and frequently scramble "
            "reading order when text spans multiple columns or floating callout boxes.",
            s_body,
        ),
        Paragraph(
            "Recent document VLMs solve layout and character recognition jointly, yet naive patch tokenization produces "
            "more than 4,096 visual tokens per page at 1280 x 1664 resolution. This memory footprint limits throughput "
            "on mid-range inference accelerators such as the NVIDIA L4 (24GB VRAM) and inflates per-page cloud costs.",
            s_body,
        ),
        Paragraph("2. Methodology & Formulation", s_h1),
        Paragraph(
            "Given an input page image X of spatial dimensions H x W partitioned into non-overlapping patches of side "
            "length p = 14, the visual compression ratio R relative to the compressed token budget N_v is defined as:",
            s_body,
        ),
        Paragraph("R(H, W) = (H * W) / (p^2 * N_v)    (1)", s_eq),
        Paragraph(
            "For standard A4 pages rendered at 150 DPI (H = 1754, W = 1240) with N_v = 256 tokens, Equation (1) yields "
            "an effective compression factor of R = 43.3x. We train the joint decoder with a multi-objective loss that "
            "balances token cross-entropy, layout tree consistency, and HTML/Markdown table cell fidelity:",
            s_body,
        ),
        Paragraph("L_total = L_CE + lambda_1 * L_layout + lambda_2 * L_table    (2)", s_eq),
        Paragraph(
            "Empirically, setting lambda_1 = 0.25 and lambda_2 = 0.40 prevents table column collapse on dense financial "
            "filings without degrading pure prose fluency. During evaluation, we compute the Normalized Edit Distance "
            "(NED) between predicted sequence y and ground truth y*:",
            s_body,
        ),
        Paragraph("NED(y, y*) = d_Lev(y, y*) / max(|y|, |y*|)    (3)", s_eq),
        Paragraph(
            "Overall document character accuracy is reported as Acc = 100 * (1 - NED), clipped to [0, 100].",
            s_body,
        ),
        FrameBreak(),
        # RIGHT COLUMN
        Paragraph("3. Experimental Setup", s_h1),
        Paragraph(
            "All open-source engines are benchmarked on identical hardware: a single NVIDIA L4 GPU (24GB GDDR6, "
            "bf16 precision) under CUDA 12.4. We measure warm latency after one uncounted warmup document so model "
            "weight initialization and disk I/O do not bias per-page throughput estimates.",
            s_body,
        ),
        Paragraph(
            "Table 1 summarizes ablation results across three visual token budgets (N_v in {128, 256, 512}) on a held-out "
            "suite of 400 bilingual STEM and enterprise documents. Increasing N_v from 128 to 256 recovers +6.8 points "
            "on dense mathematical formulas and Chinese tables while adding only 0.41 seconds of latency per page.",
            s_body,
        ),
        Spacer(1, 4),
        Paragraph("<b>Table 1:</b> Compression vs. accuracy ablation on NVIDIA L4 (24GB).", ParagraphStyle("Cap", parent=s_td, spaceAfter=4)),
        Table(
            [
                [Paragraph("Budget N_v", s_th), Paragraph("Lat (s/p)", s_th), Paragraph("VRAM", s_th), Paragraph("Acc (%)", s_th)],
                [Paragraph("128 tokens", s_td), Paragraph("1.12", s_td_r), Paragraph("4.8 GB", s_td_r), Paragraph("90.6%", s_td_r)],
                [Paragraph("256 tokens", s_td), Paragraph("1.53", s_td_r), Paragraph("5.4 GB", s_td_r), Paragraph("97.4%", s_td_r)],
                [Paragraph("512 tokens", s_td), Paragraph("2.48", s_td_r), Paragraph("7.1 GB", s_td_r), Paragraph("98.1%", s_td_r)],
            ],
            colWidths=[0.95 * inch, 0.72 * inch, 0.72 * inch, 0.72 * inch],
            style=TableStyle(
                [
                    ("LINEABOVE", (0, 0), (-1, 0), 1.0, navy),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, navy),
                    ("LINEBELOW", (0, -1), (-1, -1), 1.0, navy),
                    ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#eff6ff")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ]
            ),
        ),
        Spacer(1, 8),
        Paragraph("4. Conclusion & Limitations", s_h1),
        Paragraph(
            "Adaptive visual token compression demonstrates that sub-3B multimodal OCR models can rival heavy multi-stage "
            "pipelines on both native and scanned PDFs while fitting comfortably inside a single consumer or L4 GPU. "
            "Key remaining failure modes include severely skewed handwriting (>8 degrees), overlapping wet-ink stamps "
            "obscuring numeric decimals, and multi-page tables without repeated column headers.",
            s_body,
        ),
        Paragraph(
            "We release all synthetic evaluation templates and scoring scripts under the MIT License to support "
            "reproducible hardware-grounded OCR benchmarking.",
            s_body,
        ),
    ]

    doc.build(story)

    ground_truth = """# Adaptive Visual Token Compression for High-Resolution Document Parsing

Linus Vance^1, Mei-Ling Zhou^2, and Arjun Patel^1
1 Institute for Document Intelligence | 2 Pacific Vision Research Lab
arXiv:2604.08192v2 [cs.CV] — 14 Oct 2026

## Abstract
Converting dense multi-column scientific manuscripts, financial filings, and noisy office scans into clean structured Markdown remains a central bottleneck for Retrieval-Augmented Generation (RAG). Traditional pipeline systems cascade separate layout detectors, reading-order heuristics, and OCR recognizers, causing compounding errors on complex layouts. Conversely, end-to-end Vision-Language Models (VLMs) incur quadratic attention cost when processing 150-DPI document pages. We propose Adaptive Visual Token Compression (AVTC), a hybrid multi-scale encoder that achieves 10x token reduction while preserving 97.4% character accuracy across bilingual text, equations, and nested tables on a single 24GB NVIDIA L4 GPU.

## 1. Introduction
Enterprise knowledge bases increasingly ingest heterogeneous PDF corpora containing digital-born invoices, two-column academic papers, and legacy scanned contracts. While text-layer parsers such as PyMuPDF extract native characters in milliseconds, they fail catastrophically on rasterized pages and frequently scramble reading order when text spans multiple columns or floating callout boxes.

Recent document VLMs solve layout and character recognition jointly, yet naive patch tokenization produces more than 4,096 visual tokens per page at 1280 x 1664 resolution. This memory footprint limits throughput on mid-range inference accelerators such as the NVIDIA L4 (24GB VRAM) and inflates per-page cloud costs.

## 2. Methodology & Formulation
Given an input page image X of spatial dimensions H x W partitioned into non-overlapping patches of side length p = 14, the visual compression ratio R relative to the compressed token budget N_v is defined as:

$$R(H, W) = (H * W) / (p^2 * N_v) \\quad (1)$$

For standard A4 pages rendered at 150 DPI (H = 1754, W = 1240) with N_v = 256 tokens, Equation (1) yields an effective compression factor of R = 43.3x. We train the joint decoder with a multi-objective loss that balances token cross-entropy, layout tree consistency, and HTML/Markdown table cell fidelity:

$$L_{total} = L_{CE} + \\lambda_1 * L_{layout} + \\lambda_2 * L_{table} \\quad (2)$$

Empirically, setting lambda_1 = 0.25 and lambda_2 = 0.40 prevents table column collapse on dense financial filings without degrading pure prose fluency. During evaluation, we compute the Normalized Edit Distance (NED) between predicted sequence y and ground truth y*:

$$NED(y, y*) = d_{Lev}(y, y*) / \\max(|y|, |y*|) \\quad (3)$$

Overall document character accuracy is reported as Acc = 100 * (1 - NED), clipped to [0, 100].

## 3. Experimental Setup
All open-source engines are benchmarked on identical hardware: a single NVIDIA L4 GPU (24GB GDDR6, bf16 precision) under CUDA 12.4. We measure warm latency after one uncounted warmup document so model weight initialization and disk I/O do not bias per-page throughput estimates.

Table 1 summarizes ablation results across three visual token budgets (N_v in {128, 256, 512}) on a held-out suite of 400 bilingual STEM and enterprise documents. Increasing N_v from 128 to 256 recovers +6.8 points on dense mathematical formulas and Chinese tables while adding only 0.41 seconds of latency per page.

**Table 1:** Compression vs. accuracy ablation on NVIDIA L4 (24GB).

| Budget N_v | Lat (s/p) | VRAM | Acc (%) |
| :--- | ---: | ---: | ---: |
| 128 tokens | 1.12 | 4.8 GB | 90.6% |
| 256 tokens | 1.53 | 5.4 GB | 97.4% |
| 512 tokens | 2.48 | 7.1 GB | 98.1% |

## 4. Conclusion & Limitations
Adaptive visual token compression demonstrates that sub-3B multimodal OCR models can rival heavy multi-stage pipelines on both native and scanned PDFs while fitting comfortably inside a single consumer or L4 GPU. Key remaining failure modes include severely skewed handwriting (>8 degrees), overlapping wet-ink stamps obscuring numeric decimals, and multi-page tables without repeated column headers.

We release all synthetic evaluation templates and scoring scripts under the MIT License to support reproducible hardware-grounded OCR benchmarking.
"""
    key_cells = [
        "128 tokens", "1.12", "4.8 GB", "90.6%",
        "256 tokens", "1.53", "5.4 GB", "97.4%",
        "512 tokens", "2.48", "7.1 GB", "98.1%",
        "R = 43.3x", "lambda_1 = 0.25", "lambda_2 = 0.40",
    ]
    return ground_truth.strip(), key_cells


def build_scanned_contract(pdf_path: Path, tmp_dir: Path) -> tuple[str, list[str]]:
    """
    Build Document 4: Rasterized 150-DPI image-only scanned NDA legal contract
    with realistic slight rotation (1.45 deg) and subtle scanner grain/paper tone.
    ZERO embedded text layer!
    """
    clean_pdf = tmp_dir / "_contract_clean_tmp.pdf"
    doc = SimpleDocTemplate(
        str(clean_pdf),
        pagesize=letter,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    ink = colors.HexColor("#111827")
    muted = colors.HexColor("#374151")
    rule = colors.HexColor("#6b7280")

    s_title = ParagraphStyle("CTitle", fontName="Times-Bold", fontSize=13.5, leading=17, alignment=1, textColor=ink)
    s_sub = ParagraphStyle("CSub", fontName="Times-Bold", fontSize=10.0, leading=13.5, alignment=1, textColor=muted)
    s_meta = ParagraphStyle("CMeta", fontName="Courier", fontSize=8.8, leading=12, alignment=1, textColor=muted)
    s_h = ParagraphStyle("CH", fontName="Times-Bold", fontSize=10.0, leading=13.5, spaceBefore=8, spaceAfter=2.5, textColor=ink)
    s_p = ParagraphStyle("CP", fontName="Times-Roman", fontSize=9.7, leading=13.6, spaceAfter=5, textColor=ink, alignment=4)
    s_sig = ParagraphStyle("CSig", fontName="Times-Roman", fontSize=9.3, leading=13.2, textColor=ink)

    story = [
        Paragraph("MUTUAL NON-DISCLOSURE AGREEMENT", s_title),
        Paragraph("EXHIBIT A: CONFIDENTIALITY, SECURITY & DATA PROTECTION", s_sub),
        Spacer(1, 4),
        Paragraph("Agreement Reference: NDA-2026-0891  |  Effective Date: October 15, 2026", s_meta),
        Spacer(1, 10),
        Paragraph(
            'This Mutual Non-Disclosure Agreement ("Agreement") is entered into as of October 15, 2026, by and between '
            '<b>Meridian Systems Inc.</b>, a Delaware corporation with principal offices at 400 Mission Street, San Francisco, CA 94105 '
            '("Disclosing Party"), and <b>Helios Analytics Ltd.</b>, a corporation with principal offices at 88 King Street West, '
            'Toronto, ON M5H 3T9 ("Receiving Party").',
            s_p,
        ),
        Paragraph("1. Definition of Confidential Information", s_h),
        Paragraph(
            'Confidential Information means any non-public technical, financial, legal, or commercial data disclosed in '
            'written, electronic, or visual form, including source code, benchmark datasets, customer records, pricing schedules, '
            'and proprietary model weights. Information marked "Confidential" or reasonably understood to be confidential under '
            'the circumstances of disclosure is protected under this Agreement.',
            s_p,
        ),
        Paragraph("2. Non-Use, Encryption & Zero-Training Obligations", s_h),
        Paragraph(
            "The Receiving Party shall (a) use Confidential Information solely to evaluate the Proposed Transaction; "
            "(b) protect all electronic files using AES-256 encryption at rest and TLS 1.3 in transit; (c) strictly refrain "
            "from uploading, retaining, or using Confidential Information to train any third-party foundation model; and "
            "(d) notify the Disclosing Party in writing within seventy-two (72) hours of discovering any unauthorized access "
            "or suspected security incident.",
            s_p,
        ),
        Paragraph("3. Term, Return of Materials & Survival", s_h),
        Paragraph(
            "This Agreement remains in effect for three (3) years from the Effective Date. Upon written request, the Receiving "
            "Party shall destroy or return all copies within fifteen (15) business days and provide written certification of "
            "destruction. Confidentiality obligations regarding trade secrets shall survive for five (5) years after termination.",
            s_p,
        ),
        Paragraph("4. Governing Law & Counterparts", s_h),
        Paragraph(
            "This Agreement shall be governed by and construed in accordance with the laws of the State of Delaware, USA, "
            "without regard to conflict-of-law principles. Electronic or scanned counterparts carry full legal force.",
            s_p,
        ),
        Spacer(1, 16),
        Paragraph("<b>IN WITNESS WHEREOF</b>, the duly authorized representatives of both parties execute this Agreement:", s_p),
        Spacer(1, 10),
        Table(
            [
                [
                    Paragraph("<b>MERIDIAN SYSTEMS INC.</b>", s_sig),
                    Paragraph("<b>HELIOS ANALYTICS LTD.</b>", s_sig),
                ],
                [
                    Paragraph("Signature: __________________________", s_sig),
                    Paragraph("Signature: __________________________", s_sig),
                ],
                [
                    Paragraph("Name: Elena Rostova<br/>Title: VP of Legal & Compliance<br/>Date: 2026-10-15<br/>Email: legal@meridian-sys.example", s_sig),
                    Paragraph("Name: Marcus Chen<br/>Title: Chief Technology Officer<br/>Date: 2026-10-15<br/>Email: security@helios-analytics.example", s_sig),
                ],
            ],
            colWidths=[3.35 * inch, 3.35 * inch],
            style=TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LINEABOVE", (0, 0), (-1, 0), 0.7, rule),
                ]
            ),
        ),
    ]
    doc.build(story)

    # Rasterize clean PDF at 150 DPI and apply realistic scanner artifacts
    src_doc = fitz.open(str(clean_pdf))
    page = src_doc[0]
    dpi = 150
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    src_doc.close()

    # Add realistic handwritten-style squiggle strokes directly on signature lines before scanning
    draw = ImageDraw.Draw(img)
    w, h = img.size
    sig_y = int(h * 0.668)
    # Left signature stroke
    pts_left = [(int(w * 0.22), sig_y), (int(w * 0.25), sig_y - 10), (int(w * 0.28), sig_y + 3),
                (int(w * 0.31), sig_y - 8), (int(w * 0.35), sig_y + 2), (int(w * 0.39), sig_y - 5)]
    draw.line(pts_left, fill=(30, 52, 110), width=2)
    # Right signature stroke
    pts_right = [(int(w * 0.62), sig_y + 2), (int(w * 0.65), sig_y - 9), (int(w * 0.69), sig_y + 3),
                 (int(w * 0.73), sig_y - 11), (int(w * 0.77), sig_y + 1), (int(w * 0.81), sig_y - 4)]
    draw.line(pts_right, fill=(25, 45, 98), width=2)

    # Rotate slightly (1.45 deg) with warm paper off-white fill
    paper_bg = (245, 243, 237)
    rotated = img.rotate(1.45, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=paper_bg)

    # Subtle paper tone + low-amplitude Gaussian noise + tiny optical blur + gentle contrast
    rng = np.random.default_rng(20261015)
    arr = np.asarray(rotated, dtype=np.float32)
    # Slight warm tint (real flatbed scanner paper)
    arr[:, :, 0] *= 0.985
    arr[:, :, 1] *= 0.980
    arr[:, :, 2] *= 0.962
    # Gentle vertical scanner lighting vignette near top edge
    grad = np.linspace(0.95, 1.0, arr.shape[0], dtype=np.float32)[:, None, None]
    arr *= grad
    # Subtle grain (sigma = 4.8) — clearly human-readable, authentic scan texture
    noise = rng.normal(0.0, 4.8, size=arr.shape).astype(np.float32)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)

    scanned_img = Image.fromarray(arr, mode="RGB")
    scanned_img = scanned_img.filter(ImageFilter.GaussianBlur(radius=0.35))
    scanned_img = ImageEnhance.Contrast(scanned_img).enhance(1.06)

    scanned_jpg = tmp_dir / "_contract_scan_150dpi.jpg"
    scanned_img.save(scanned_jpg, format="JPEG", quality=88)

    # Wrap ONLY the raster image into a PDF with ZERO embedded text layer
    out_pdf = fitz.open()
    rect = fitz.Rect(0, 0, letter[0], letter[1])
    out_page = out_pdf.new_page(width=letter[0], height=letter[1])
    out_page.insert_image(rect, filename=str(scanned_jpg))
    out_pdf.save(str(pdf_path), deflate=True)
    out_pdf.close()

    # Sanity check: verify ZERO text layer in scanned-contract.pdf
    verify_doc = fitz.open(str(pdf_path))
    extracted_raw = verify_doc[0].get_text("text").strip()
    verify_doc.close()
    assert extracted_raw == "", f"scanned-contract.pdf unexpectedly contained text layer: {extracted_raw!r}"

    ground_truth = """# MUTUAL NON-DISCLOSURE AGREEMENT
## EXHIBIT A: CONFIDENTIALITY, SECURITY & DATA PROTECTION

Agreement Reference: NDA-2026-0891 | Effective Date: October 15, 2026

This Mutual Non-Disclosure Agreement ("Agreement") is entered into as of October 15, 2026, by and between **Meridian Systems Inc.**, a Delaware corporation with principal offices at 400 Mission Street, San Francisco, CA 94105 ("Disclosing Party"), and **Helios Analytics Ltd.**, a corporation with principal offices at 88 King Street West, Toronto, ON M5H 3T9 ("Receiving Party").

## 1. Definition of Confidential Information
Confidential Information means any non-public technical, financial, legal, or commercial data disclosed in written, electronic, or visual form, including source code, benchmark datasets, customer records, pricing schedules, and proprietary model weights. Information marked "Confidential" or reasonably understood to be confidential under the circumstances of disclosure is protected under this Agreement.

## 2. Non-Use, Encryption & Zero-Training Obligations
The Receiving Party shall (a) use Confidential Information solely to evaluate the Proposed Transaction; (b) protect all electronic files using AES-256 encryption at rest and TLS 1.3 in transit; (c) strictly refrain from uploading, retaining, or using Confidential Information to train any third-party foundation model; and (d) notify the Disclosing Party in writing within seventy-two (72) hours of discovering any unauthorized access or suspected security incident.

## 3. Term, Return of Materials & Survival
This Agreement remains in effect for three (3) years from the Effective Date. Upon written request, the Receiving Party shall destroy or return all copies within fifteen (15) business days and provide written certification of destruction. Confidentiality obligations regarding trade secrets shall survive for five (5) years after termination.

## 4. Governing Law & Counterparts
This Agreement shall be governed by and construed in accordance with the laws of the State of Delaware, USA, without regard to conflict-of-law principles. Electronic or scanned counterparts carry full legal force.

**IN WITNESS WHEREOF**, the duly authorized representatives of both parties execute this Agreement:

### MERIDIAN SYSTEMS INC.
- Name: Elena Rostova
- Title: VP of Legal & Compliance
- Date: 2026-10-15
- Email: legal@meridian-sys.example

### HELIOS ANALYTICS LTD.
- Name: Marcus Chen
- Title: Chief Technology Officer
- Date: 2026-10-15
- Email: security@helios-analytics.example
"""
    key_cells = [
        "NDA-2026-0891",
        "October 15, 2026",
        "Meridian Systems Inc.",
        "Helios Analytics Ltd.",
        "AES-256",
        "TLS 1.3",
        "72",
        "15",
        "Delaware",
        "Elena Rostova",
        "Marcus Chen",
        "legal@meridian-sys.example",
        "security@helios-analytics.example",
    ]
    return ground_truth.strip(), key_cells


def render_webp_preview(pdf_path: Path, webp_path: Path, dpi: int = 135) -> dict:
    """Render page 1 of a PDF to a crisp WebP thumbnail for the side-by-side viewer."""
    doc = fitz.open(str(pdf_path))
    page = doc[0]
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    # Resize neatly to max width 960px for crisp retina display + fast load
    max_w = 960
    if img.width > max_w:
        ratio = max_w / img.width
        img = img.resize((max_w, int(img.height * ratio)), Image.Resampling.LANCZOS)
    img.save(webp_path, format="WEBP", quality=86, method=6)
    pages = len(doc)
    doc.close()
    return {
        "pages": pages,
        "pdfBytes": pdf_path.stat().st_size,
        "previewWidth": img.width,
        "previewHeight": img.height,
        "previewBytes": webp_path.stat().st_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=str, required=True, help="Output directory for samples, ground_truth, previews")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    samples_dir = out_dir / "samples"
    previews_dir = samples_dir / "previews"
    gt_dir = out_dir / "ground_truth"
    tmp_dir = out_dir / "_tmp"
    for d in (samples_dir, previews_dir, gt_dir, tmp_dir):
        d.mkdir(parents=True, exist_ok=True)

    cjk_reg, cjk_bold = register_cjk_font()

    specs = [
        ("invoice-en", "invoice-en.pdf", "B2B SaaS Invoice (EN)", "B2B 企业账单（英文）", "native", "en", True),
        ("financial-table-zh", "financial-table-zh.pdf", "Quarterly Earnings Table (ZH/EN)", "季度财报合并指标表（中英双语）", "native", "zh", True),
        ("arxiv-math-2col", "arxiv-math-2col.pdf", "Two-Column arXiv ML Paper", "双栏学术论文与公式（英文）", "native", "en", False),
        ("scanned-contract", "scanned-contract.pdf", "150-DPI Scanned Legal NDA", "150-DPI 扫描版保密协议（纯图像）", "scanned", "en", False),
    ]

    manifest = []
    for doc_id, filename, title_en, title_zh, pdf_type, lang, is_table_doc in specs:
        pdf_path = samples_dir / filename
        webp_path = previews_dir / f"{doc_id}.webp"
        gt_path = gt_dir / f"{doc_id}.md"

        if doc_id == "invoice-en":
            gt_md, key_cells = build_invoice_en(pdf_path)
        elif doc_id == "financial-table-zh":
            gt_md, key_cells = build_financial_table_zh(pdf_path, cjk_reg, cjk_bold)
        elif doc_id == "arxiv-math-2col":
            gt_md, key_cells = build_arxiv_math_2col(pdf_path)
        elif doc_id == "scanned-contract":
            gt_md, key_cells = build_scanned_contract(pdf_path, tmp_dir)
        else:
            raise ValueError(doc_id)

        gt_path.write_text(gt_md, encoding="utf-8")
        info = render_webp_preview(pdf_path, webp_path)
        entry = {
            "id": doc_id,
            "filename": filename,
            "pdfUrl": f"/samples/{filename}",
            "previewUrl": f"/samples/previews/{doc_id}.webp",
            "titleEn": title_en,
            "titleZh": title_zh,
            "pdfType": pdf_type,
            "language": lang,
            "hasComplexTable": is_table_doc,
            "groundTruthChars": len(gt_md),
            "keyCells": key_cells,
            **info,
        }
        manifest.append(entry)
        print(f"[generated] {filename}: {info['pdfBytes']} B, preview={info['previewWidth']}x{info['previewHeight']} ({info['previewBytes']} B)")

    (out_dir / "samples_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] Wrote manifest to {out_dir / 'samples_manifest.json'}")


if __name__ == "__main__":
    main()
