"""PDF da Visão da Diretoria — resumo dos indicadores do ano para sócios.

Recebe o MESMO dicionário que a tela recebe (diretoria.painel): o PDF e a tela
não podem dar números diferentes, então não há cálculo aqui, só desenho.

Duas páginas em A4 paisagem:
  1. O ano: indicadores, pontos de atenção e unidades lado a lado.
  2. Mês a mês: % da meta e crescimento por dia útil, mais os trimestres.
"""
from __future__ import annotations

import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

AZ = colors.HexColor("#0f3044"); CIN = colors.HexColor("#5b6b78")
LINHA = colors.HexColor("#d5dde3"); FUNDO = colors.HexColor("#eef4fa")
BOM = (colors.HexColor("#1e6b34"), colors.HexColor("#e6f4ea"))
ATENCAO = (colors.HexColor("#8a5300"), colors.HexColor("#fef3d6"))
RUIM = (colors.HexColor("#a4262c"), colors.HexColor("#fce8e6"))
NEUTRO = (CIN, colors.white)

S = dict(
    t=ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=17, textColor=AZ, leading=21),
    st=ParagraphStyle("st", fontName="Helvetica", fontSize=9, textColor=CIN, leading=12),
    h=ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=11.5, textColor=AZ, leading=14, spaceBefore=6, spaceAfter=4),
    p=ParagraphStyle("p", fontName="Helvetica", fontSize=8.5, leading=11),
    nota=ParagraphStyle("nota", fontName="Helvetica", fontSize=7.2, textColor=CIN, leading=9.5),
    kt=ParagraphStyle("kt", fontName="Helvetica", fontSize=7.5, textColor=CIN, leading=9),
    kv=ParagraphStyle("kv", fontName="Helvetica-Bold", fontSize=15, textColor=AZ, leading=18),
    kp=ParagraphStyle("kp", fontName="Helvetica", fontSize=7.5, textColor=CIN, leading=9),
)


# ── formatação ───────────────────────────────────────────────────────────────

def _mi(v: float | None) -> str:
    if v is None:
        return "–"
    a = abs(v)
    if a >= 1e6:
        return f"R$ {v / 1e6:.2f} mi".replace(".", ",")
    if a >= 1e3:
        return f"R$ {v / 1e3:.0f} mil"
    return f"R$ {v:.0f}"


def _r(v: float | None) -> str:
    return "–" if v is None else "R$ " + f"{v:,.0f}".replace(",", ".")


def _p(v: float | None, casas: int = 1) -> str:
    return "–" if v is None else f"{v * 100:.{casas}f}%".replace(".", ",")


def _c(v: float | None) -> str:
    if v is None:
        return "–"
    return ("+" if v > 0 else "") + _p(v)


def _cor_meta(p: float | None):
    if p is None:
        return NEUTRO
    return BOM if p >= 1 else (ATENCAO if p >= 0.9 else RUIM)


def _cor_cresc(v: float | None):
    if v is None:
        return NEUTRO
    return BOM if v >= 0.05 else (ATENCAO if v >= 0 else RUIM)


def _icone(cor) -> str:
    # Cor nunca sozinha (impressão em preto e branco e daltonismo).
    # As fontes-padrão do PDF (Helvetica) não têm os triângulos — sairiam
    # como quadrados. O número já diz o que importa; a cor só reforça.
    return ""


# ── blocos ───────────────────────────────────────────────────────────────────

def _cartao(titulo: str, valor: str, rodape: str, cor) -> Table:
    tx, bg = cor
    v = ParagraphStyle("v", parent=S["kv"], textColor=tx if cor is not NEUTRO else AZ)
    t = Table([[Paragraph(titulo, S["kt"])], [Paragraph(valor, v)], [Paragraph(rodape, S["kp"])]],
              colWidths=[62 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg if cor is not NEUTRO else FUNDO),
        ("LINEBEFORE", (0, 0), (0, -1), 3, tx if cor is not NEUTRO else AZ),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _grade_cartoes(cartoes: list[Table]) -> Table:
    linhas = [cartoes[i:i + 4] for i in range(0, len(cartoes), 4)]
    for l in linhas:
        while len(l) < 4:
            l.append("")
    t = Table(linhas, colWidths=[66 * mm] * 4)
    t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def _estilo_tabela(n_linhas: int, ultima_total: bool = True) -> list:
    est = [
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.5), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 0), (-1, 0), AZ),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 7.8),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINHA),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if ultima_total:
        est += [("FONT", (0, n_linhas - 1), (-1, n_linhas - 1), "Helvetica-Bold", 7.8),
                ("BACKGROUND", (0, n_linhas - 1), (-1, n_linhas - 1), FUNDO),
                ("LINEABOVE", (0, n_linhas - 1), (-1, n_linhas - 1), 0.8, AZ)]
    return est


def _pintar(est: list, col: int, lin: int, cor) -> None:
    if cor is NEUTRO:
        return
    tx, bg = cor
    est += [("BACKGROUND", (col, lin), (col, lin), bg), ("TEXTCOLOR", (col, lin), (col, lin), tx)]


def _rodape(c, doc, gerado: str, ano: int) -> None:
    c.saveState()
    c.setFont("Helvetica", 7)
    c.setFillColor(CIN)
    c.drawString(12 * mm, 7 * mm, f"Passini Distribuidora de Autopeças · Meta x Realizado {ano} · uso interno da diretoria")
    c.drawRightString(A4[1] - 12 * mm, 7 * mm, f"Gerado em {gerado} · página {doc.page}")
    c.restoreState()


# ── documento ────────────────────────────────────────────────────────────────

def resumo_diretoria(d: dict[str, Any], gerado: str) -> bytes:
    buf = io.BytesIO()
    ano, ant = d["ano"], d["anoAnterior"]
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=10 * mm, bottomMargin=12 * mm,
                            title=f"Meta x Realizado {ano} — Diretoria", author="CRM Passini")
    g = d.get("grupo") or {}
    unidades = d.get("unidades") or []
    gm = d.get("grupoMeses") or []
    corrente = next((m for m in gm if m["situacao"] == "corrente"), None)
    el: list[Any] = []

    # ── Página 1 ──────────────────────────────────────────────────────────────
    el.append(Paragraph(f"Meta x Realizado {ano} — Resumo da Diretoria", S["t"]))
    el.append(Paragraph(
        f"Dados até {d.get('ultimaCompetenciaComDado') or '-'} (corte em ontem) · comparação com {ant} · "
        f"% do grupo considera só as unidades com meta · supermeta = meta + {_p(d.get('supermetaPct'), 2)}",
        S["st"]))
    el.append(Spacer(1, 5))

    cartoes = [
        _cartao("Realizado no ano", _mi(g.get("realizadoAno")), f"Meta até hoje: {_mi(g.get('metaAteHoje'))}",
                _cor_meta(g.get("pctRitmo"))),
        _cartao("% da meta até hoje", _p(g.get('pctRitmo')),
                f"Meses fechados: {_p(g.get('pctMetaFechada'))}", _cor_meta(g.get("pctRitmo"))),
        _cartao("Projeção do ano", _mi(g.get("projecaoAno")),
                f"{_p(g.get('pctProjecaoAno'))} da meta anual de {_mi(g.get('metaAno'))}",
                _cor_meta(g.get("pctProjecaoAno"))),
        _cartao(f"Crescimento vs {ant} (por dia útil)",
                _c(g.get('crescPorDia')),
                f"Mês cheio: {_c(g.get('crescMesmosMeses'))}", _cor_cresc(g.get("crescPorDia"))),
        _cartao("Falta para a meta anual", _mi(g.get("faltaMetaAno")),
                f"{_r(g.get('necessarioPorDia'))} por dia útil restante", NEUTRO),
        _cartao("Margem bruta do ano", _p(g.get("margemAno")),
                f"Devolução: {_p(g.get('devolucaoAno'))}", NEUTRO),
        _cartao(f"Mês em curso ({corrente['rotulo']}/{ano})" if corrente else "Mês em curso",
                _p(corrente.get("pctProjecao")) if corrente else "–",
                f"Projeção: {_mi(corrente.get('projecao'))}" if corrente else "",
                _cor_meta(corrente.get("pctProjecao")) if corrente else NEUTRO),
        _cartao("Supermeta do ano", _mi(g.get("supermetaAno")),
                f"Projeção atinge {_p(g.get('pctSupermetaAno'))}", NEUTRO),
    ]
    el.append(_grade_cartoes(cartoes))

    alertas = d.get("alertas") or []
    if alertas:
        el.append(Paragraph("Pontos de atenção", S["h"]))
        mapa = {"good": BOM, "warn": ATENCAO, "bad": RUIM}
        linhas = []
        for a in alertas[:7]:
            cor = mapa.get(a.get("nivel"), NEUTRO)
            linhas.append([Paragraph(f"<font color='{cor[0].hexval()}'><b>{ {id(BOM): 'OK', id(ATENCAO): '!', id(RUIM): '!!'}.get(id(cor), '·') }</b></font>", S["p"]),
                           Paragraph(a.get("texto", ""), S["p"])])
        t = Table(linhas, colWidths=[6 * mm, 255 * mm])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5), ("LEFTPADDING", (0, 0), (-1, -1), 2)]))
        el.append(t)

    el.append(Paragraph(f"Unidades — acumulado de {ano}", S["h"]))
    cab = ["Unidade", "Meta ano", "Realizado", "% até hoje", "Projeção ano", "% proj.",
           f"Cresc. vs {ant}", "R$/dia p/ meta", "Margem", "Peso"]
    linhas = [cab]
    pint: list[tuple[int, int, Any]] = []
    for u in unidades:
        r = u.get("resumo") or {}
        tm = u.get("temMeta")
        i = len(linhas)
        nome = u["rotulo"] + ("" if tm else " (implantação)")
        linhas.append([nome, _mi(r.get("metaAno")) if tm else "–", _mi(r.get("realizadoAno")),
                       _p(r.get("pctRitmo")) if tm else "–", _mi(r.get("projecaoAno")),
                       _p(r.get("pctProjecaoAno")) if tm else "–", _c(r.get("crescPorDia")),
                       _r(r.get("necessarioPorDia")) if tm else "–", _p(r.get("margemAno")),
                       _p(r.get("representatividade"))])
        if tm:
            pint += [(3, i, _cor_meta(r.get("pctRitmo"))), (5, i, _cor_meta(r.get("pctProjecaoAno")))]
        pint.append((6, i, _cor_cresc(r.get("crescPorDia"))))
    i = len(linhas)
    linhas.append(["Grupo (unidades com meta)", _mi(g.get("metaAno")), _mi(g.get("realizadoAno")),
                   _p(g.get("pctRitmo")), _mi(g.get("projecaoAno")), _p(g.get("pctProjecaoAno")),
                   _c(g.get("crescPorDia")), _r(g.get("necessarioPorDia")), _p(g.get("margemAno")), ""])
    pint += [(3, i, _cor_meta(g.get("pctRitmo"))), (5, i, _cor_meta(g.get("pctProjecaoAno"))),
             (6, i, _cor_cresc(g.get("crescPorDia")))]
    est = _estilo_tabela(len(linhas))
    for c_, l_, cor in pint:
        _pintar(est, c_, l_, cor)
    t = Table(linhas, colWidths=[56 * mm, 24 * mm, 24 * mm, 20 * mm, 26 * mm, 18 * mm, 24 * mm, 26 * mm, 18 * mm, 16 * mm],
              repeatRows=1)
    t.setStyle(TableStyle(est))
    el.append(t)
    el.append(Spacer(1, 4))
    el.append(Paragraph(
        "Realizado: Custo x Venda oficial (líquido de devolução e cancelamento). "
        "% até hoje: realizado ÷ meta proporcional aos dias úteis decorridos. "
        "Projeção do ano: meses fechados + mês atual projetado + meses restantes no ritmo dos últimos 3 meses fechados. "
        f"Crescimento por dia útil: compara com {ant} na mesma quantidade de dias úteis, sem o efeito de calendário. "
        f"Realizado total com unidades em implantação: {_mi(g.get('realizadoTotalComImplantacao'))}.",
        S["nota"]))

    # ── Página 2 ──────────────────────────────────────────────────────────────
    el.append(PageBreak())
    el.append(Paragraph(f"Mês a mês — {ano}", S["t"]))
    el.append(Paragraph("Mês fechado: realizado ÷ meta. Mês em curso (*): projeção pelo ritmo de dias úteis ÷ meta. "
                        "Meses futuros mostram a meta em R$ mil.", S["st"]))
    rot = [m["rotulo"] for m in gm] or ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
    larg = [50 * mm] + [17.5 * mm] * 12

    def matriz(titulo: str, valor, cor) -> list:
        linhas = [["Unidade", *rot]]
        est_p: list[tuple[int, int, Any]] = []
        fontes = [(u["rotulo"], u["meses"]) for u in unidades] + [("Grupo", gm)]
        for nome, ms in fontes:
            i = len(linhas)
            lin = [nome]
            for j, m in enumerate(ms):
                txt, c_ = valor(m), cor(m)
                lin.append(txt)
                est_p.append((j + 1, i, c_))
            linhas.append(lin)
        est = _estilo_tabela(len(linhas))
        for c_, l_, cr in est_p:
            _pintar(est, c_, l_, cr)
        t = Table(linhas, colWidths=larg, repeatRows=1)
        t.setStyle(TableStyle(est))
        return [Paragraph(titulo, S["h"]), t]

    def v_meta(m):
        if m["situacao"] == "futuro":
            return f"{m['meta'] / 1e3:,.0f}".replace(",", ".") if m.get("meta") else "–"
        p = m.get("pctProjecao") if m["situacao"] == "corrente" else m.get("pctMeta")
        return (_p(p) + (" *" if m["situacao"] == "corrente" else "")) if p is not None else "–"

    def c_meta(m):
        if m["situacao"] == "futuro":
            return NEUTRO
        return _cor_meta(m.get("pctProjecao") if m["situacao"] == "corrente" else m.get("pctMeta"))

    def v_cresc(m):
        return "–" if m["situacao"] == "futuro" else _c(m.get("crescDia"))

    def c_cresc(m):
        return NEUTRO if m["situacao"] == "futuro" else _cor_cresc(m.get("crescDia"))

    el += matriz("% da meta", v_meta, c_meta)
    el += matriz(f"Crescimento por dia útil vs {ant}", v_cresc, c_cresc)

    tri = d.get("trimestres") or []
    if tri:
        linhas = [["Unidade", *[f"{t['rotulo']} meta" for t in tri], *[f"{t['rotulo']} %" for t in tri]]]
        pint = []
        for u in unidades:
            i = len(linhas)
            xs = [next((y for y in t["unidades"] if y["unidade"] == u["unidade"]), {}) for t in tri]
            linhas.append([u["rotulo"], *[_mi(x.get("meta")) for x in xs],
                           *[(_p(x.get("pctMeta")) + ("" if x.get("fechado") else " *")) if x.get("realizado") is not None and x.get("meta") else "–" for x in xs]])
            for j, x in enumerate(xs):
                if x.get("realizado") is not None and x.get("meta"):
                    pint.append((1 + len(tri) + j, i, _cor_meta(x.get("pctMeta"))))
        i = len(linhas)
        gs = [t["grupo"] for t in tri]
        linhas.append(["Grupo", *[_mi(x.get("meta")) for x in gs],
                       *[(_p(x.get("pctMeta")) + ("" if x.get("fechado") else " *")) if x.get("realizado") is not None and x.get("meta") else "–" for x in gs]])
        for j, x in enumerate(gs):
            if x.get("realizado") is not None and x.get("meta"):
                pint.append((1 + len(tri) + j, i, _cor_meta(x.get("pctMeta"))))
        est = _estilo_tabela(len(linhas))
        for c_, l_, cr in pint:
            _pintar(est, c_, l_, cr)
        t = Table(linhas, colWidths=[50 * mm] + [26 * mm] * len(tri) + [26 * mm] * len(tri), repeatRows=1)
        t.setStyle(TableStyle(est))
        el.append(KeepTogether([Paragraph("Trimestres", S["h"]), t]))

    el.append(Spacer(1, 5))
    el.append(Paragraph("Cores: verde = na meta ou crescendo 5% ou mais · amarelo = entre 90% e 100% da meta ou "
                        "crescimento de 0% a 5% · vermelho = abaixo de 90% da meta ou queda. Fontes: " + " · ".join(
                            f"{k}: {v}" for k, v in (d.get("fontes") or {}).items()), S["nota"]))

    doc.build(el, onFirstPage=lambda c, dd: _rodape(c, dd, gerado, ano),
              onLaterPages=lambda c, dd: _rodape(c, dd, gerado, ano))
    return buf.getvalue()
