"""
Por que um usuário não entra na V2? Mostra a unidade que o CRM enxerga para
ele, as unidades liberadas para a prévia e o resultado final.

Uso:
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/diag_v2_acesso.py thielly

Não altera nada.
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

termo = (sys.argv[1] if len(sys.argv) > 1 else "").lower()
conn = backend.get_connection()
cid = conn.execute("SELECT id FROM companies LIMIT 1").fetchone()["id"]
print("Unidades liberadas para a prévia V2:", sorted(backend.unidades_liberadas(conn, cid, "layout2027")) or "nenhuma")
for u in conn.execute("SELECT * FROM users WHERE is_active = 1").fetchall():
    u = dict(u)
    if termo and termo not in (u["username"] or "").lower() and termo not in (u["full_name"] or "").lower():
        continue
    perfil = backend.get_access_profile_for_user(conn, u)
    print("\nUsuário:", u["username"], "|", u["full_name"], "| papel:", u["role"])
    print("  unidades no login (vínculo):", backend.linked_units_for_user(u))
    try:
        print("  unidade de exibição (cadastro de pessoas):", backend.unidade_de_exibicao(conn, cid, u))
    except Exception as e:  # noqa: BLE001
        print("  unidade de exibição: erro", e)
    print("  unidades que o CRM considera:", sorted(backend.unidades_do_usuario(conn, u)) or "nenhuma")
    print("  acesso:", backend.acesso_versoes(conn, u, perfil))
