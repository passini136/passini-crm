"""
Por que o filtro de Vendedor da Carteira (CRM > Clientes) não traz clientes.

Somente leitura. Uso no servidor:
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/diag_carteira_vendedor.py "KEVIN"
"""
import os, sys
from pathlib import Path
sys.path.insert(0, "/srv/passini/apps/crm-comercial")
if not os.environ.get("PASSINI_CRM_DATA"):
    for c in ("/srv/passini/data/crm", "/srv/passini/data"):
        if (Path(c) / "passini_dashboard.db").exists():
            os.environ["PASSINI_CRM_DATA"] = c
            break
import backend as b  # noqa: E402

termo = (sys.argv[1] if len(sys.argv) > 1 else "KEVIN").upper()
like = f"%{termo}%"
conn = b.get_connection()
cid = conn.execute("SELECT id FROM companies ORDER BY id LIMIT 1").fetchone()[0]

def q(sql, *p):
    try:
        return [tuple(r) for r in conn.execute(sql, p).fetchall()]
    except Exception as e:
        return [("ERRO", str(e))]

print("=== 1. Cadastro de pessoas (people_records) ===")
for r in q("SELECT * FROM people_records WHERE UPPER(person_name) LIKE ?", like): print(" ", r)

print("\n=== 2. Cadastro de clientes: vendedor INTERNO (define a carteira) ===")
for r in q("SELECT internal_seller_name, COUNT(*) FROM crm_client_profiles WHERE company_id=? AND UPPER(internal_seller_name) LIKE ? GROUP BY 1", cid, like): print(" ", r)
print("  vendedor EXTERNO com o termo:")
for r in q("SELECT external_seller_name, COUNT(*) FROM crm_client_profiles WHERE company_id=? AND UPPER(external_seller_name) LIKE ? GROUP BY 1", cid, like): print(" ", r)
print("  última atualização do cadastro de clientes:", q("SELECT MAX(updated_at) FROM crm_client_profiles WHERE company_id=?", cid))

print("\n=== 3. Faturamento com o termo (quem emitiu a nota) ===")
for r in q("SELECT competence, seller_name, COUNT(DISTINCT client_name), ROUND(SUM(net_value),2) FROM fact_sales_detail WHERE UPPER(seller_name) LIKE ? GROUP BY 1,2 ORDER BY 1 DESC LIMIT 12", like): print(" ", r)
print("  resumo por cliente (crm_client_summary):")
for r in q("SELECT competence, seller_name, COUNT(DISTINCT client_code) FROM crm_client_summary WHERE company_id=? AND UPPER(seller_name) LIKE ? GROUP BY 1,2 ORDER BY 1 DESC LIMIT 6", cid, like): print(" ", r)

print("\n=== 4. Grafias que o filtro considera iguais ===")
nomes = [r[0] for r in q("SELECT DISTINCT seller_name FROM fact_sales_detail WHERE UPPER(seller_name) LIKE ?", like)]
nomes += [r[0] for r in q("SELECT DISTINCT person_name FROM people_records WHERE UPPER(person_name) LIKE ?", like)]
for n in sorted(set(x for x in nomes if x)):
    print(f"  {n!r} ->", b.seller_name_variants(conn, cid, n))

print("\n=== 5. Reproduz a tela (sem recorte de usuário) ===")
for n in sorted(set(x for x in nomes if x)):
    for unidade in ("",):
        f = {"seller_name": n, "unit_name": unidade}
        try:
            rows = b.crm_base_client_rows(conn, cid, f)
            print(f"  vendedor={n!r}: {len(rows)} clientes na carteira;",
                  "unidades:", sorted({str(r.get('unitName')) for r in rows})[:5])
        except Exception as e:
            print("  ERRO", n, e)
