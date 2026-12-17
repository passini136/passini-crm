"""
Exporta a positivação por vendedor, mês a mês, para Excel.

Uso no servidor:
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/exportar_positivacao.py

Gera /tmp/positivacao_vendedores_2026.xlsx com duas abas:
  1. "Positivados jan-dez": vendedor x mês, clientes da carteira que compraram.
  2. "Detalhe jun-dez": vendedor, unidade, carteira, positivados, faturados,
     ativos / pré-inativos / inativos e faturamento líquido, por mês
     (dezembro é parcial, até o último dia importado).

Definições (as mesmas do CRM):
  - Carteira: clientes com o vendedor como vendedor interno no cadastro ATUAL
    (o CRM não guarda a carteira de meses passados).
  - Positivados da carteira: clientes da carteira com faturamento no mês,
    pelo consolidado por cliente (código do cliente) daquele mês.
    É o número da premiação (mínimo de 51).
  - Clientes faturados: clientes únicos que o vendedor faturou no mês, de
    carteira ou não (inclui balcão e apoio).
  - Faturamento líquido: o do ranking de vendedores do Executivo.

Não altera nada no banco.
"""
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

if not os.environ.get("PASSINI_CRM_DATA"):
    for candidate in ("/srv/passini/data/crm", "/srv/passini/data"):
        if (Path(candidate) / "passini_dashboard.db").exists():
            os.environ["PASSINI_CRM_DATA"] = candidate
            break

import backend  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

ANO = "2026"
MESES_PIVO = [f"{ANO}-{m:02d}" for m in range(1, 13)]
MESES_DETALHE = [f"{ANO}-{m:02d}" for m in range(6, 13)]
SAIDA = Path(os.environ.get("SAIDA_POSITIVACAO", "/tmp/positivacao_vendedores_2026.xlsx"))
ROTULO = {f"{ANO}-{m:02d}": n for m, n in zip(range(1, 13),
          ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"])}

conn = backend.get_connection()
cid = conn.execute("SELECT id FROM companies LIMIT 1").fetchone()["id"]
competencias = set(backend.query_competences(conn, cid))


# Clientes que compraram em cada mês, pelo consolidado por cliente do Alfa
# (crm_client_summary, chave client_code). A carteira do CRM NÃO serve aqui:
# ela sempre mede "comprou no mês" no mês mais recente importado, qualquer que
# seja o mês pedido — por isso a primeira versão repetia o mesmo número.
compraram: dict[str, set[str]] = {}
for r in conn.execute(
        "SELECT competence, client_code, SUM(net_value) AS v FROM crm_client_summary "
        "WHERE company_id = ? AND competence LIKE ? GROUP BY competence, client_code",
        (cid, f"{ANO}-%")).fetchall():
    if float(r["v"] or 0) > 0:
        compraram.setdefault(r["competence"], set()).add(backend.normalize_client_key(r["client_code"]))
print("Meses com consolidado por cliente:", ", ".join(sorted(compraram)) or "nenhum")

_carteira_cache: dict[str, tuple[set[str], dict[str, int]]] = {}


def carteira_do_vendedor(nome: str) -> tuple[set[str], dict[str, int]]:
    """Códigos da carteira (vendedor interno no cadastro, todas as grafias) e
    a situação de hoje (ativo / pré-inativo / inativo)."""
    chave = backend.person_key(nome)
    if chave in _carteira_cache:
        return _carteira_cache[chave]
    cond, params = backend.seller_filter_sql(
        conn, cid, nome, "UPPER(TRIM(COALESCE(internal_seller_name, '')))", maiusculas=True)
    codigos = {backend.normalize_client_key(r["client_code"]) for r in conn.execute(
        f"SELECT client_code FROM crm_client_profiles WHERE company_id = ? AND {cond}",
        (cid, *params)).fetchall() if r["client_code"]}
    status = {"ATIVO": 0, "PRE_INATIVO": 0, "INATIVO": 0}
    f2 = backend.build_filters_from_query({})
    f2["seller_name"] = nome
    try:
        for c in backend.list_crm_clients(conn, cid, f2, attach_context=False):
            cod = backend.normalize_upper(c.get("statusCode"))
            if cod in status:
                status[cod] += 1
    except Exception as erro:  # noqa: BLE001
        print(f"  [aviso] situação da carteira de {nome}: {erro}")
    _carteira_cache[chave] = (codigos, status)
    return codigos, status


def numeros_do_mes(comp: str) -> list[dict]:
    filtros = backend.build_filters_from_query({})
    filtros["competence_start"] = comp
    filtros["competence_end"] = comp
    dados = backend.get_dashboard_data_cached(conn, cid, filtros)
    no_mes = compraram.get(comp, set())
    linhas = []
    for r in dados.get("sellerRanking", []):
        nome = r.get("sellerName") or ""
        if not nome:
            continue
        codigos, status = carteira_do_vendedor(nome)
        linhas.append({
            "vendedor": nome,
            "unidade": backend.normalize_unit(r.get("baseUnit")) or "",
            "carteira": len(codigos),
            "positivados": len(codigos & no_mes),
            "faturados": int(r.get("distinctClients") or 0),
            "ativos": status["ATIVO"],
            "pre": status["PRE_INATIVO"],
            "inativos": status["INATIVO"],
            "faturamento": round(float(r.get("revenueNet") or 0), 2),
        })
    return linhas


por_mes: dict[str, list[dict]] = {}
for comp in MESES_PIVO:
    if comp not in competencias:
        print(f"{comp}: sem faturamento importado — pulando")
        continue
    print(f"{comp}: calculando…", flush=True)
    por_mes[comp] = numeros_do_mes(comp)
    print(f"{comp}: {len(por_mes[comp])} vendedores")

CAB = Font(bold=True, color="FFFFFF")
FUNDO = PatternFill("solid", fgColor="1F3A5F")


def cabecalho(ws, titulos):
    ws.append(titulos)
    for i in range(1, len(titulos) + 1):
        cel = ws.cell(row=1, column=i)
        cel.font, cel.fill = CAB, FUNDO
        cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.freeze_panes = "C2"


def larguras(ws, valores):
    for i, w in enumerate(valores, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


wb = Workbook()
ws = wb.active
ws.title = "Positivados jan-dez"
meses = [m for m in MESES_PIVO if m in por_mes]
cabecalho(ws, ["Vendedor", "Unidade"] + [ROTULO[m] + ("*" if m == f"{ANO}-12" else "") for m in meses])
pessoas: dict[str, dict] = {}
for m in meses:
    for l in por_mes[m]:
        p = pessoas.setdefault(backend.person_key(l["vendedor"]), {"nome": l["vendedor"], "unidade": "", "m": {}})
        p["unidade"] = l["unidade"] or p["unidade"]
        p["m"][m] = l["positivados"]
for p in sorted(pessoas.values(), key=lambda x: (x["unidade"], x["nome"])):
    ws.append([p["nome"], p["unidade"]] + [p["m"].get(m, "") for m in meses])
larguras(ws, [38, 14] + [8] * len(meses))
ws.append([])
ws.append(["Positivados = clientes da carteira ATUAL do vendedor com faturamento no mês (consolidado por cliente). * dezembro parcial."])
ws.append(["Mês em branco ou zerado para todos = consolidado por cliente daquele mês não importado."])

ws2 = wb.create_sheet("Detalhe jun-dez")
cabecalho(ws2, ["Vendedor", "Unidade", "Mês", "Clientes na carteira", "Positivados da carteira",
                "% positivação", "Clientes faturados (únicos)", "Ativos (hoje)", "Pré-inativos (hoje)", "Inativos (hoje)",
                "Faturamento líquido (R$)"])
for m in MESES_DETALHE:
    if m not in por_mes:
        continue
    for l in sorted(por_mes[m], key=lambda x: (x["unidade"], x["vendedor"])):
        pct = l["positivados"] / l["carteira"] if l["carteira"] else None
        ws2.append([l["vendedor"], l["unidade"], ROTULO[m] + ("/26 (parcial)" if m.endswith("-12") else "/26"),
                    l["carteira"], l["positivados"], pct, l["faturados"], l["ativos"], l["pre"],
                    l["inativos"], l["faturamento"]])
for linha in ws2.iter_rows(min_row=2):
    linha[5].number_format = "0.0%"
    linha[10].number_format = '#,##0.00'
larguras(ws2, [38, 14, 16, 12, 13, 11, 13, 9, 11, 9, 16])

wb.save(SAIDA)
print(f"\nPronto: {SAIDA}")
