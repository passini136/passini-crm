"""
Pontuação mensal da premiação por vendedor no ano — base da prévia do
Vendedor Destaque.

Uso no servidor:
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/exportar_destaque_ano.py 2026

Mesma apuração da tela de Premiação (seller_award_result), mês a mês, sem
recorte de usuário. Imprime uma linha por vendedor:
    UNIDADE;VENDEDOR;VENDEDOR?;AAAA-MM=pontos;...
Não altera nada.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, "/srv/passini/apps/crm-comercial")
if not os.environ.get("PASSINI_CRM_DATA"):
    for candidate in ("/srv/passini/data/crm", "/srv/passini/data"):
        if (Path(candidate) / "passini_dashboard.db").exists():
            os.environ["PASSINI_CRM_DATA"] = candidate
            break

import backend as b  # noqa: E402

ano = next((a for a in sys.argv[1:] if a.isdigit() and len(a) == 4), "2026")
conn = b.get_connection()
cid = conn.execute("SELECT id FROM companies LIMIT 1").fetchone()["id"]
meses = [m for m in b.query_competences(conn, cid) if m.startswith(ano)]

linhas = {}
for mes in meses:
    mapa = b.build_seller_unit_map(conn, cid, mes)
    nomes = [b.normalize_whitespace(r["seller_name"]) for r in conn.execute(
        "SELECT DISTINCT seller_name FROM fact_vendor_summary "
        "WHERE company_id = ? AND competence = ?", (cid, mes)).fetchall()
        if b.normalize_whitespace(r["seller_name"])]
    ating = {}
    for nome in nomes:
        unidade = mapa.get(b.person_key(nome)) or mapa.get(b.short_person_key(nome)) or ""
        if unidade not in ating:
            ating[unidade] = b.unit_goal_attainment(conn, cid, unidade, mes)
        r = b.seller_award_result(conn, cid, nome, mes, ating[unidade])
        perfil = b.classify_seller(conn, cid, nome, mes,
                                   tem_meta=r["revenueGoal"] > 0, unidade=unidade)
        l = linhas.setdefault(b.person_key(nome), {"nome": nome, "unidade": unidade,
                                                   "vend": False, "pts": {}})
        l["unidade"] = unidade or l["unidade"]
        l["vend"] = l["vend"] or perfil["isSeller"]
        l["pts"][mes] = (r["points"], round(r["goalPct"] or 0, 1))

print("MESES;" + ";".join(meses))
for l in sorted(linhas.values(), key=lambda x: (x["unidade"], x["nome"])):
    cel = ";".join(f"{m[5:]}={l['pts'][m][0]}/{l['pts'][m][1]}" for m in meses if m in l["pts"])
    print(f"{l['unidade']};{l['nome']};{'S' if l['vend'] else 'N'};{cel}")
