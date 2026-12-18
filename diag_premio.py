"""Confere a chave de positivados da premiação de um vendedor.

Uso no servidor:
  /srv/passini/venv/crm/bin/python diag_premio.py "THIELLY"
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if not os.environ.get("PASSINI_CRM_DATA"):
    for candidate in ("/srv/passini/data/crm", "/srv/passini/data"):
        if (Path(candidate) / "passini_dashboard.db").exists():
            os.environ["PASSINI_CRM_DATA"] = candidate
            break

import backend  # noqa: E402

alvo = " ".join(sys.argv[1:]).strip()
if not alvo:
    sys.exit('Informe parte do nome: diag_premio.py "THIELLY"')
conn = backend.get_connection()
cid = conn.execute("SELECT id FROM companies ORDER BY id LIMIT 1").fetchone()["id"]
comp = backend._comp_atual()
nomes = sorted({r["internal_seller_name"] for r in conn.execute(
    "SELECT DISTINCT internal_seller_name FROM crm_client_profiles WHERE company_id = ? "
    "AND UPPER(internal_seller_name) LIKE ?", (cid, f"%{alvo.upper()}%")).fetchall()})
print("Competência:", comp)
print("Nomes no cadastro de clientes:", nomes or "nenhum")
ult = conn.execute("SELECT MAX(competence) AS c FROM crm_client_summary WHERE company_id = ?", (cid,)).fetchone()["c"]
n_mes = conn.execute("SELECT COUNT(DISTINCT client_code) AS n FROM crm_client_summary WHERE company_id = ? "
                     "AND competence = ?", (cid, comp)).fetchone()["n"]
print(f"Resumo de clientes: última competência {ult}; clientes com linha em {comp}: {n_mes}")
compraram = backend.premio_compraram(conn, cid, comp)
print("Clientes da empresa com compra no mês:", len(compraram))
for nome in nomes:
    cods, origem = backend.premio_carteira(conn, cid, comp, nome)
    pos = cods & compraram
    print(f"\n{nome}: carteira {len(cods)} ({origem}) · positivados {len(pos)}")
    print("  exemplo de códigos da carteira:", sorted(cods)[:5])
    print("  exemplo de códigos com compra :", sorted(compraram)[:5])
    meta, origem_meta = backend.premio_meta_positivacao(conn, cid, comp, nome)
    print(f"  meta {meta} ({origem_meta})")
