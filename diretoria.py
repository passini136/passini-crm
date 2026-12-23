"""Visão da Diretoria — meta x realizado do grupo, por unidade e por mês.

Substitui a planilha "01_METAS GRUPO - 2026.xlsx" dentro do CRM, para diretoria
e sócios. Só Diretor e Administrador enxergam (a checagem fica no endpoint).

FONTES, em ordem de confiança:
  * Realizado do ano corrente: Custo x Venda oficial (fact_unit_summary.net_value),
    o mesmo número do Executivo — líquido de devolução e cancelamento.
  * Meta: goals_unit (o que está cadastrado no CRM). Se o mês não tiver meta no
    CRM, usa a da planilha e marca a fonte.
  * Dias úteis: calendário do CRM da PRÓPRIA unidade (feriado municipal desconta
    só dela). Para o ano anterior, os dias da planilha.
  * Ano anterior (2025): a planilha, carregada uma vez em `diretoria_referencia`.
    Se o CRM tiver o mês no Custo x Venda, o CRM vence.

DECISÕES QUE A PLANILHA NÃO TINHA E QUE MUDAM A LEITURA:
  1. Crescimento comparado POR DIA ÚTIL. Novembro de 2026 tem 19 dias, o de
     2025 também, mas julho de 2026 tem 23 contra 22: comparar o mês cheio
     credita ao time um dia que foi do calendário.
  2. % do grupo só com unidades que TÊM meta. Zona Norte (implantação, sem
     meta) aparece em linha própria e soma no realizado total, mas não infla o
     atingimento.
  3. Mês corrente é PROJETADO pelo ritmo da unidade (real/dia × dias do mês),
     nunca comparado pelo valor parcial — senão todo dia 3 é um desastre.
  4. Projeção do ANO = meses fechados + mês corrente projetado + meses futuros
     no ritmo dos últimos 3 meses fechados. Não usa a meta dos meses futuros:
     "vai bater porque a meta diz que vai" não é projeção.
"""
from __future__ import annotations

import csv
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any, Callable

SUPERMETA_PADRAO = 0.0625
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
ROTULO_UNIDADE = {
    "MATRIZ": "Matriz (São Leopoldo)", "LAJEADO": "Lajeado", "PELOTAS": "Pelotas",
    "ZONA SUL": "Porto Alegre – Zona Sul", "ZONA NORTE": "Porto Alegre – Zona Norte",
    "XANGRILA": "Xangri-Lá",
}


# ── Tabelas ──────────────────────────────────────────────────────────────────

def garantir_tabelas(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS diretoria_referencia (
            company_id INTEGER NOT NULL,
            ano INTEGER NOT NULL,
            mes INTEGER NOT NULL,
            unit_name TEXT NOT NULL,
            indicador TEXT NOT NULL,      -- META | REALIZADO | DIAS_UTEIS | REALIZADO_PLANILHA
            valor REAL NOT NULL,
            fonte TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (company_id, ano, mes, unit_name, indicador)
        );
        CREATE TABLE IF NOT EXISTS diretoria_parametros (
            company_id INTEGER NOT NULL,
            chave TEXT NOT NULL,
            valor TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (company_id, chave)
        );
        """
    )


def carregar_referencia_inicial(conn: sqlite3.Connection, company_id: int, arquivo: Path, agora: str) -> int:
    """Carrega a planilha de metas uma vez. INSERT OR IGNORE: o que já está no
    banco (inclusive correção feita depois) nunca é sobrescrito pelo seed."""
    if not arquivo.exists():
        return 0
    n = 0
    with arquivo.open(encoding="utf-8") as fo:
        for linha in csv.DictReader(fo, delimiter=";"):
            cur = conn.execute(
                "INSERT OR IGNORE INTO diretoria_referencia "
                "(company_id, ano, mes, unit_name, indicador, valor, fonte, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (company_id, int(linha["ano"]), int(linha["mes"]), linha["unidade"],
                 linha["indicador"], float(linha["valor"]), "planilha 01_METAS GRUPO - 2026", agora))
            n += cur.rowcount
    return n


def supermeta_pct(conn: sqlite3.Connection, company_id: int) -> float:
    row = conn.execute(
        "SELECT valor FROM diretoria_parametros WHERE company_id = ? AND chave = 'supermeta_pct'",
        (company_id,)).fetchone()
    try:
        return float(row[0]) if row else SUPERMETA_PADRAO
    except (TypeError, ValueError):
        return SUPERMETA_PADRAO


def salvar_supermeta(conn: sqlite3.Connection, company_id: int, pct: float, agora: str) -> None:
    if not (0 <= pct <= 0.5):
        raise ValueError("Supermeta deve ficar entre 0% e 50%.")
    conn.execute(
        "INSERT INTO diretoria_parametros (company_id, chave, valor, updated_at) VALUES (?, 'supermeta_pct', ?, ?) "
        "ON CONFLICT(company_id, chave) DO UPDATE SET valor = excluded.valor, updated_at = excluded.updated_at",
        (company_id, str(pct), agora))


# ── Cálculo ──────────────────────────────────────────────────────────────────

def _div(a: float | None, b: float | None) -> float | None:
    if a is None or not b:
        return None
    return a / b


def _cresc(a: float | None, b: float | None) -> float | None:
    r = _div(a, b)
    return None if r is None else r - 1


def painel(
    conn: sqlite3.Connection,
    company_id: int,
    ano: int,
    unidades: list[str],
    calendario: Callable[[str, str], dict[str, Any]],
    normalize_unit: Callable[[str], str],
    hoje: date,
) -> dict[str, Any]:
    """Tudo o que a tela precisa, num JSON só.

    `calendario(competencia, unidade)` devolve o get_business_calendar do CRM
    (total e decorridos, com corte em ONTEM).
    """
    anterior = ano - 1
    comps = [f"{ano}-{m:02d}" for m in range(1, 13)]
    comps_ant = [f"{anterior}-{m:02d}" for m in range(1, 13)]
    sm = supermeta_pct(conn, company_id)
    comp_hoje = hoje.strftime("%Y-%m")

    # Custo x Venda oficial, ano corrente e anterior, numa consulta
    marc = ",".join("?" for _ in comps + comps_ant)
    oficial: dict[tuple[str, str], dict[str, float]] = {}
    for r in conn.execute(
        f"SELECT competence, unit_name, SUM(net_value) liq, SUM(sale_value) venda, "
        f"SUM(profit_value) lucro, SUM(return_value) dev "
        f"FROM fact_unit_summary WHERE company_id = ? AND competence IN ({marc}) "
        f"GROUP BY competence, unit_name", [company_id, *comps, *comps_ant]):
        u = normalize_unit(r[1])
        d = oficial.setdefault((r[0], u), {"liq": 0.0, "venda": 0.0, "lucro": 0.0, "dev": 0.0})
        d["liq"] += float(r[2] or 0); d["venda"] += float(r[3] or 0)
        d["lucro"] += float(r[4] or 0); d["dev"] += float(r[5] or 0)

    metas_crm: dict[tuple[str, str], float] = {}
    for r in conn.execute(
        f"SELECT competence, unit_name, SUM(revenue_goal) FROM goals_unit "
        f"WHERE company_id = ? AND competence IN ({','.join('?' for _ in comps)}) "
        f"GROUP BY competence, unit_name", [company_id, *comps]):
        if float(r[2] or 0) > 0:
            metas_crm[(r[0], normalize_unit(r[1]))] = float(r[2])

    ref: dict[tuple[int, int, str, str], float] = {}
    for r in conn.execute(
        "SELECT ano, mes, unit_name, indicador, valor FROM diretoria_referencia "
        "WHERE company_id = ? AND ano IN (?, ?)", (company_id, ano, anterior)):
        ref[(int(r[0]), int(r[1]), normalize_unit(r[2]), r[3])] = float(r[4])

    divergencias: list[dict[str, Any]] = []
    linhas: dict[str, list[dict[str, Any]]] = {}

    for u in unidades:
        meses = []
        for i, comp in enumerate(comps):
            m = i + 1
            comp_ant = comps_ant[i]
            fechado = comp < comp_hoje
            corrente = comp == comp_hoje
            futuro = comp > comp_hoje

            # meta
            meta = metas_crm.get((comp, u))
            fonte_meta = "CRM"
            meta_planilha = ref.get((ano, m, u, "META"))
            if meta is None and meta_planilha:
                meta, fonte_meta = meta_planilha, "planilha"
            elif meta is not None and meta_planilha and abs(meta - meta_planilha) > 1:
                divergencias.append({"tipo": "META", "unidade": u, "competencia": comp,
                                     "crm": meta, "planilha": meta_planilha,
                                     "texto": "Meta do CRM diferente da planilha (vale a do CRM)."})

            # dias úteis
            cal = calendario(comp, u) or {}
            dias = int(cal.get("totalWorkingDays") or 0) or None
            dec = int(cal.get("elapsedWorkingDays") or 0)
            dias_planilha = ref.get((ano, m, u, "DIAS_UTEIS"))
            if dias and dias_planilha and int(dias_planilha) != dias:
                divergencias.append({"tipo": "DIAS_UTEIS", "unidade": u, "competencia": comp,
                                     "crm": dias, "planilha": int(dias_planilha),
                                     "texto": "Dias úteis do calendário do CRM diferentes da planilha (vale o CRM)."})

            # realizado
            of = oficial.get((comp, u))
            real = of["liq"] if of and not futuro else None
            if real is not None and corrente and dec == 0:
                real = None  # dia 1: ainda não há dia útil decorrido para ler ritmo
            real_plan = ref.get((ano, m, u, "REALIZADO_PLANILHA"))
            if real is not None and real_plan and fechado and abs(real - real_plan) / real_plan > 0.005:
                divergencias.append({"tipo": "REALIZADO", "unidade": u, "competencia": comp,
                                     "crm": round(real, 2), "planilha": real_plan,
                                     "texto": "Realizado do CRM (Custo x Venda) diferente do lançado na planilha."})

            dias_base = dec if corrente else dias
            real_dia = _div(real, dias_base)
            proj = real if fechado else (real_dia * dias if (corrente and real_dia and dias) else None)
            margem = _div(of["lucro"], of["venda"]) if of and of["venda"] and not futuro else None
            dev_pct = _div(of["dev"], of["venda"]) if of and of["venda"] and not futuro else None

            # ano anterior
            of_ant = oficial.get((comp_ant, u))
            real_ant = of_ant["liq"] if of_ant else ref.get((anterior, m, u, "REALIZADO"))
            fonte_ant = "CRM" if of_ant else ("planilha" if real_ant is not None else None)
            dias_ant = ref.get((anterior, m, u, "DIAS_UTEIS"))
            if of_ant and not dias_ant:
                cal_ant = calendario(comp_ant, u) or {}
                dias_ant = cal_ant.get("totalWorkingDays")
            real_dia_ant = _div(real_ant, dias_ant)

            meses.append({
                "mes": m, "rotulo": MESES[i], "competencia": comp,
                "situacao": "fechado" if fechado else ("corrente" if corrente else "futuro"),
                "meta": meta, "fonteMeta": fonte_meta if meta is not None else None,
                "supermeta": meta * (1 + sm) if meta else None,
                "diasUteis": dias, "diasDecorridos": dec if corrente else (dias if fechado else 0),
                "metaDia": _div(meta, dias),
                "realizado": real, "realDia": real_dia, "projecao": proj,
                "pctMeta": _div(real, meta) if fechado else None,
                "pctProjecao": _div(proj, meta),
                "pctSupermeta": _div(proj, meta * (1 + sm) if meta else None),
                "margem": margem, "devolucao": dev_pct,
                "realizadoAnterior": real_ant, "fonteAnterior": fonte_ant,
                "diasUteisAnterior": int(dias_ant) if dias_ant else None,
                "realDiaAnterior": real_dia_ant,
                "crescReal": _cresc(real, real_ant) if fechado else None,
                "crescDia": _cresc(real_dia, real_dia_ant),
                "crescExigido": _cresc(meta, real_ant),
            })
        linhas[u] = meses

    def resumo_unidade(ms: list[dict[str, Any]]) -> dict[str, Any]:
        """Acumulados do ano de UMA unidade. O grupo é a soma destes."""
        fech = [x for x in ms if x["situacao"] == "fechado"]
        corr = next((x for x in ms if x["situacao"] == "corrente"), None)
        fut = [x for x in ms if x["situacao"] == "futuro"]
        meta_ano = sum(x["meta"] or 0 for x in ms)
        real_fech = sum(x["realizado"] or 0 for x in fech)
        real_corr = (corr or {}).get("realizado") or 0
        proj_corr = (corr or {}).get("projecao") or 0
        meta_fech = sum(x["meta"] or 0 for x in fech)
        meta_corr = 0.0
        if corr and corr["meta"] and corr["diasUteis"]:
            meta_corr = corr["meta"] * corr["diasDecorridos"] / corr["diasUteis"]
        # Ritmo dos últimos 3 meses fechados (R$ por dia útil) projeta o futuro
        ult = fech[-3:]
        ritmo3 = _div(sum(x["realizado"] or 0 for x in ult), sum(x["diasUteis"] or 0 for x in ult))
        dias_fut = sum(x["diasUteis"] or 0 for x in fut)
        dias_rest = dias_fut + (((corr["diasUteis"] or 0) - (corr["diasDecorridos"] or 0)) if corr else 0)
        proj_ano = real_fech + proj_corr + (ritmo3 or 0) * dias_fut
        # Ano anterior "a calendário igual": o realizado de cada mês anterior
        # convertido para os dias úteis deste ano. Só meses fechados.
        ant_fech = sum(x["realizadoAnterior"] or 0 for x in fech)
        ant_aj = sum((x["realDiaAnterior"] or 0) * (x["diasUteis"] or 0) for x in fech
                     if x["realDiaAnterior"] is not None)
        realizado = real_fech + real_corr
        return {
            "metaAno": meta_ano, "realizadoAno": realizado, "realizadoFechado": real_fech,
            "metaFechada": meta_fech, "metaAteHoje": meta_fech + meta_corr,
            "projecaoAno": proj_ano, "diasUteisRestantes": dias_rest,
            "realizadoAnteriorMesmosMeses": ant_fech, "anteriorCalendarioIgual": ant_aj,
            "ritmoUltimos3": ritmo3, "mesesRitmo": [x["competencia"] for x in ult],
        }

    def completar(r: dict[str, Any]) -> dict[str, Any]:
        """Índices calculados a partir das somas — valem para unidade e grupo."""
        falta = max(r["metaAno"] - r["realizadoAno"], 0)
        r.update({
            "supermetaAno": r["metaAno"] * (1 + sm),
            "pctRitmo": _div(r["realizadoAno"], r["metaAteHoje"]),
            "pctMetaFechada": _div(r["realizadoFechado"], r["metaFechada"]),
            "pctProjecaoAno": _div(r["projecaoAno"], r["metaAno"]),
            "pctSupermetaAno": _div(r["projecaoAno"], r["metaAno"] * (1 + sm)),
            "faltaMetaAno": falta,
            "necessarioPorDia": _div(falta, r["diasUteisRestantes"]),
            "crescMesmosMeses": _cresc(r["realizadoFechado"], r["realizadoAnteriorMesmosMeses"]),
            "crescPorDia": _cresc(r["realizadoFechado"], r["anteriorCalendarioIgual"]),
        })
        return r

    unidades_out = []
    for u in unidades:
        ms = linhas[u]
        tem_meta = any(x["meta"] for x in ms)
        tem_dado = any(x["realizado"] for x in ms)
        if not tem_meta and not tem_dado:
            continue
        res = completar(resumo_unidade(ms))
        venda = sum((oficial.get((x["competencia"], u)) or {}).get("venda", 0) for x in ms if x["situacao"] != "futuro")
        lucro = sum((oficial.get((x["competencia"], u)) or {}).get("lucro", 0) for x in ms if x["situacao"] != "futuro")
        dev = sum((oficial.get((x["competencia"], u)) or {}).get("dev", 0) for x in ms if x["situacao"] != "futuro")
        res["margemAno"] = _div(lucro, venda)
        res["devolucaoAno"] = _div(dev, venda)
        unidades_out.append({"unidade": u, "rotulo": ROTULO_UNIDADE.get(u, u.title()),
                             "temMeta": tem_meta, "meses": ms, "resumo": res})

    com_meta = [x["meses"] for x in unidades_out if x["temMeta"]]
    somaveis = ["metaAno", "realizadoAno", "realizadoFechado", "metaFechada", "metaAteHoje",
                "projecaoAno", "realizadoAnteriorMesmosMeses", "anteriorCalendarioIgual"]
    grupo: dict[str, Any] = {k: 0.0 for k in somaveis}
    for x in unidades_out:
        if x["temMeta"]:
            for k in somaveis:
                grupo[k] += x["resumo"][k] or 0
    # Dias restantes do grupo: os da unidade com mais dias (o grupo trabalha
    # enquanto qualquer loja estiver aberta) — usado só no "R$ por dia útil".
    grupo["diasUteisRestantes"] = max((x["resumo"]["diasUteisRestantes"] for x in unidades_out
                                       if x["temMeta"]), default=0)
    completar(grupo)
    total_real = sum(x["resumo"]["realizadoAno"] for x in unidades_out)
    for x in unidades_out:
        x["resumo"]["representatividade"] = _div(x["resumo"]["realizadoAno"], total_real)
    venda_g = sum(d["venda"] for (c, _u), d in oficial.items() if c.startswith(str(ano)))
    lucro_g = sum(d["lucro"] for (c, _u), d in oficial.items() if c.startswith(str(ano)))
    dev_g = sum(d["dev"] for (c, _u), d in oficial.items() if c.startswith(str(ano)))
    grupo["margemAno"] = _div(lucro_g, venda_g)
    grupo["devolucaoAno"] = _div(dev_g, venda_g)
    grupo["realizadoTotalComImplantacao"] = total_real

    # Série mensal do grupo (unidades com meta) + linha de implantação
    def soma_mes(lista: list[list[dict[str, Any]]], i: int) -> dict[str, Any]:
        xs = [ms[i] for ms in lista]
        meta = sum(x["meta"] or 0 for x in xs) or None
        real = sum(x["realizado"] or 0 for x in xs) if any(x["realizado"] is not None for x in xs) else None
        proj = sum(x["projecao"] or 0 for x in xs) if any(x["projecao"] is not None for x in xs) else None
        ant = sum(x["realizadoAnterior"] or 0 for x in xs) if any(x["realizadoAnterior"] for x in xs) else None
        dias = xs[0]["diasUteis"] if xs else None
        dias_ant = xs[0]["diasUteisAnterior"] if xs else None
        sit = xs[0]["situacao"] if xs else "futuro"
        dec = xs[0]["diasDecorridos"] if xs else 0
        real_dia = _div(real, dec if sit == "corrente" else dias)
        return {"mes": i + 1, "rotulo": MESES[i], "competencia": comps[i], "situacao": sit,
                "meta": meta, "supermeta": meta * (1 + sm) if meta else None,
                "realizado": real, "projecao": proj,
                "pctMeta": _div(real, meta) if sit == "fechado" else None,
                "pctProjecao": _div(proj, meta), "pctSupermeta": _div(proj, meta * (1 + sm) if meta else None),
                "realizadoAnterior": ant, "crescReal": _cresc(real, ant) if sit == "fechado" else None,
                "crescDia": _cresc(real_dia, _div(ant, dias_ant)),
                "crescExigido": _cresc(meta, ant),
                "gap": (proj - meta) if (proj is not None and meta) else None}

    grupo_meses = [soma_mes(com_meta, i) for i in range(12)] if com_meta else []
    trimestres = []
    for t in range(4):
        idx = range(t * 3, t * 3 + 3)
        por_unidade = []
        for x in unidades_out:
            ms = [x["meses"][i] for i in idx]
            meta = sum(m["meta"] or 0 for m in ms) or None
            proj = sum(m["projecao"] or 0 for m in ms) if any(m["projecao"] is not None for m in ms) else None
            ant = sum(m["realizadoAnterior"] or 0 for m in ms) or None
            fechado = all(m["situacao"] == "fechado" for m in ms)
            por_unidade.append({"unidade": x["unidade"], "meta": meta, "realizado": proj,
                                "pctMeta": _div(proj, meta), "fechado": fechado,
                                "crescReal": _cresc(proj, ant) if fechado else None})
        gm = [grupo_meses[i] for i in idx] if grupo_meses else []
        meta_g = sum(m["meta"] or 0 for m in gm) or None
        proj_g = sum(m["projecao"] or 0 for m in gm) if any(m["projecao"] is not None for m in gm) else None
        ant_g = sum(m["realizadoAnterior"] or 0 for m in gm) or None
        fech_g = bool(gm) and all(m["situacao"] == "fechado" for m in gm)
        trimestres.append({"trimestre": t + 1, "rotulo": f"{t + 1}º tri", "unidades": por_unidade,
                           "grupo": {"meta": meta_g, "realizado": proj_g, "pctMeta": _div(proj_g, meta_g),
                                     "fechado": fech_g, "crescReal": _cresc(proj_g, ant_g) if fech_g else None}})

    alertas = _alertas(unidades_out, grupo, grupo_meses)
    corte = max((comp for (comp, _u) in oficial if comp.startswith(str(ano))), default=None)
    return {
        "ano": ano, "anoAnterior": anterior, "supermetaPct": sm,
        "hoje": hoje.isoformat(), "competenciaAtual": comp_hoje, "ultimaCompetenciaComDado": corte,
        "grupo": grupo, "grupoMeses": grupo_meses, "unidades": unidades_out,
        "trimestres": trimestres, "alertas": alertas, "divergencias": divergencias,
        "fontes": {
            "realizado": "Custo x Venda oficial do CRM (líquido de devolução e cancelamento)",
            "meta": "Metas por unidade cadastradas no CRM; mês sem meta no CRM usa a planilha",
            "anoAnterior": f"{anterior}: planilha 01_METAS GRUPO, salvo meses que o CRM já tenha",
            "diasUteis": "Calendário do CRM por unidade (feriados nacionais, RS e municipais)",
        },
    }


def _brl(v: float | None) -> str:
    return "R$ " + f"{(v or 0):,.0f}".replace(",", ".")


def _p(v: float | None) -> str:
    return f"{(v or 0) * 100:.1f}".replace(".", ",") + "%"


def _alertas(unidades: list[dict[str, Any]], grupo: dict[str, Any], gm: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Leitura automática — frases curtas para a reunião, do mais grave ao menos."""
    out: list[dict[str, str]] = []
    pr = grupo.get("pctProjecaoAno")
    if pr is not None:
        nivel = "bad" if pr < 0.9 else ("warn" if pr < 1 else "good")
        out.append({"nivel": nivel, "texto":
                    f"No ritmo dos últimos 3 meses, o grupo fecha o ano em {_p(pr)} da meta. "
                    f"Faltam {_brl(grupo.get('faltaMetaAno'))} — "
                    f"{_brl(grupo.get('necessarioPorDia'))} por dia útil restante."})
    for u in sorted(unidades, key=lambda x: x["resumo"].get("pctRitmo") or 9):
        r = u["resumo"]
        if not u["temMeta"]:
            out.append({"nivel": "neutral", "unidade": u["unidade"], "texto":
                        f"{u['rotulo']}: sem meta no ano — fica fora do atingimento do grupo."})
            continue
        p = r.get("pctRitmo")
        if p is not None and p < 0.9:
            out.append({"nivel": "bad", "unidade": u["unidade"], "texto": f"{u['rotulo']}: {_p(p)} da meta até hoje."})
        cd = r.get("crescPorDia")
        if cd is not None and cd < 0:
            out.append({"nivel": "warn", "unidade": u["unidade"], "texto":
                        f"{u['rotulo']}: vende {_p(abs(cd))} MENOS por dia útil que no ano anterior (meses fechados)."})
    fech = [m for m in gm if m["situacao"] == "fechado" and m.get("crescExigido") is not None and m.get("crescDia") is not None]
    if fech:
        exig = sum(m["crescExigido"] for m in fech) / len(fech)
        real = sum(m["crescDia"] for m in fech) / len(fech)
        if exig - real > 0.05:
            out.append({"nivel": "warn", "texto":
                        f"A meta pediu em média {_p(exig)} de crescimento sobre o ano anterior; "
                        f"o grupo entregou {_p(real)} por dia útil nos {len(fech)} meses fechados."})
    return out
