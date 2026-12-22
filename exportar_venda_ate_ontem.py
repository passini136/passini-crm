"""
Venda diaria e mensal por unidade, de uma data ate ONTEM — para atualizar o
estudo "Realizado 4T2026 x Metas 1T2027" fora do CRM.

Uso no servidor:
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/exportar_venda_ate_ontem.py
    (opcional: --desde 2026-10-01)

Gera, em auto-import/exportacoes/ (aparece no X:\\exportacoes no Windows):
    faturamento_diario_unidade.csv       dia x unidade (regua DETALHADO)
    faturamento_mensal_duas_reguas.csv   mes x unidade: detalhado + custo-venda + meta
Mesmas colunas dos arquivos enviados em 09/12/2026. Separador ';', decimal com
ponto, UTF-8 com BOM.

A unidade da venda vem do vendedor vigente no mes (build_seller_unit_map), a
mesma regra das telas. SOMENTE LEITURA: nao grava nada no banco.
"""
import csv
import os
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if not os.environ.get("PASSINI_CRM_DATA"):
    for candidate in ("/srv/passini/data/crm", "/srv/passini/data"):
        if (Path(candidate) / "passini_dashboard.db").exists():
            os.environ["PASSINI_CRM_DATA"] = candidate
            break

import backend as b  # noqa: E402

args = sys.argv[1:]
desde = args[args.index("--desde") + 1] if "--desde" in args else "2026-10-01"
ontem = (b.today_in_brazil() - timedelta(days=1)).isoformat()

conn = b.get_connection()
cid = conn.execute("SELECT id FROM companies LIMIT 1").fetchone()["id"]
saida = b.AUTO_IMPORT_BASE / "exportacoes"
saida.mkdir(parents=True, exist_ok=True)

mapas: dict[str, dict] = {}


def unidade(vend: str, comp: str) -> str:
    if comp not in mapas:
        mapas[comp] = b.build_seller_unit_map(conn, cid, comp)
    m = mapas[comp]
    return (m.get(b.person_key(vend)) or m.get(b.short_person_key(vend))
            or "(SEM UNIDADE)")


# ---------------------------------------------------------------- diario
dia_un = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0, 0])
cli_dia = defaultdict(set)
bruto_mes = defaultdict(float)
cli_mes = defaultdict(set)
for r in conn.execute(
        "SELECT date(issue_date) dia, substr(competence,1,7) comp, TRIM(seller_name) vend, "
        "TRIM(client_name) cli, SUM(net_value) liq, SUM(gross_value) bruto, "
        "SUM(discount_value) descto, SUM(return_value) dev, SUM(quantity) qtd, COUNT(*) linhas "
        "FROM fact_sales_detail WHERE company_id = ? "
        "AND date(issue_date) BETWEEN ? AND ? GROUP BY 1,2,3,4", (cid, desde, ontem)):
    u = unidade(r["vend"] or "", r["comp"])
    a = dia_un[(r["dia"], u)]
    a[0] += r["liq"] or 0; a[1] += r["bruto"] or 0; a[2] += r["descto"] or 0
    a[3] += r["dev"] or 0; a[4] += r["qtd"] or 0; a[5] += r["linhas"]
    cli_dia[(r["dia"], u)].add(r["cli"])
    bruto_mes[(r["comp"], u)] += r["bruto"] or 0
    cli_mes[(r["comp"], u)].add(r["cli"])


def escrever(nome, cab, linhas):
    with open(saida / nome, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cab)
        n = 0
        for l in linhas:
            w.writerow(l)
            n += 1
    print(f"  {nome}: {n} linhas")


escrever("faturamento_diario_unidade.csv",
         ["dia", "unidade", "valor_liquido", "valor_bruto", "desconto", "devolucao",
          "quantidade", "linhas_nf", "clientes_distintos"],
         ([d, u, round(v[0], 2), round(v[1], 2), round(v[2], 2), round(v[3], 2),
           round(v[4], 2), v[5], len(cli_dia[(d, u)])] for (d, u), v in sorted(dia_un.items())))

# ---------------------------------------------------------------- mensal (duas reguas)
comps = sorted({c for c, _ in bruto_mes} | {
    r[0] for r in conn.execute(
        "SELECT DISTINCT competence FROM fact_unit_summary WHERE company_id = ? AND competence >= ?",
        (cid, desde[:7]))})
linhas = []
for comp in comps:
    of = {b.normalize_unit(r["unit_name"]): r for r in conn.execute(
        "SELECT unit_name, SUM(sale_value) venda, SUM(return_value) dev, SUM(net_value) liq, "
        "SUM(cost_value) custo, SUM(profit_value) lucro FROM fact_unit_summary "
        "WHERE company_id = ? AND competence = ? GROUP BY unit_name", (cid, comp))}
    metas = {b.normalize_unit(r["unit_name"]): float(r["revenue_goal"] or 0) for r in conn.execute(
        "SELECT unit_name, revenue_goal FROM goals_unit WHERE company_id = ? AND competence = ?",
        (cid, comp))}
    unidades = sorted({u for c, u in bruto_mes if c == comp} | set(of))
    tot = defaultdict(float)
    tot_cli = set()
    for u in unidades:
        o = of.get(u)
        meta = metas.get(u) or None
        liq = float(o["liq"] or 0) if o else None
        custo = float(o["custo"] or 0) if o else None
        linhas.append([comp, u, round(bruto_mes.get((comp, u), 0), 2),
                       round(float(o["venda"] or 0), 2) if o else "",
                       round(float(o["dev"] or 0), 2) if o else "",
                       round(liq, 2) if o else "", round(custo, 2) if o else "",
                       round(float(o["lucro"] or 0), 2) if o else "",
                       len(cli_mes.get((comp, u), ())), meta or "", "",
                       round(100 * liq / meta, 2) if (o and meta) else "",
                       round(100 * (liq - custo) / custo, 2) if (o and custo) else ""])
        if u != "(SEM UNIDADE)":
            tot["bruto"] += bruto_mes.get((comp, u), 0)
            tot_cli |= cli_mes.get((comp, u), set())
            if o:
                for k, col in (("venda", "venda"), ("dev", "dev"), ("liq", "liq"),
                               ("custo", "custo"), ("lucro", "lucro")):
                    tot[k] += float(o[col] or 0)
            tot["meta"] += meta or 0
    linhas.append([comp, "GRUPO", round(tot["bruto"], 2), round(tot["venda"], 2), round(tot["dev"], 2),
                   round(tot["liq"], 2), round(tot["custo"], 2), round(tot["lucro"], 2), len(tot_cli),
                   tot["meta"] or "", "",
                   round(100 * tot["liq"] / tot["meta"], 2) if tot["meta"] else "",
                   round(100 * (tot["liq"] - tot["custo"]) / tot["custo"], 2) if tot["custo"] else ""])

escrever("faturamento_mensal_duas_reguas.csv",
         ["competencia", "unidade", "bruto_detalhado", "venda_bruta_custovenda", "devolucao",
          "venda_liquida", "custo", "lucro_bruto", "clientes", "meta", "supermeta",
          "atingimento_meta_pct", "margem_sobre_custo_pct"], linhas)

ult = conn.execute("SELECT MAX(date(issue_date)) d FROM fact_sales_detail WHERE company_id = ?",
                   (cid,)).fetchone()["d"]
print(f"\nPeriodo: {desde} ate {ontem} | ultima nota no banco: {ult}")
print(f"Arquivos em: {saida}")
