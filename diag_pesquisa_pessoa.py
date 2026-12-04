"""
Mostra exatamente o que falta para alguém conseguir ENVIAR a Pesquisa 2027.

Somente leitura. Uso no servidor:
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/diag_pesquisa_pessoa.py "JONATHAN"
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, "/srv/passini/apps/crm-comercial")
if not os.environ.get("PASSINI_CRM_DATA"):
    for c in ("/srv/passini/data/crm", "/srv/passini/data"):
        if (Path(c) / "passini_dashboard.db").exists():
            os.environ["PASSINI_CRM_DATA"] = c
            break
import backend as b  # noqa: E402
import pesquisa  # noqa: E402

termo = (sys.argv[1] if len(sys.argv) > 1 else "JONATHAN").upper()
conn = b.get_connection()

respostas = conn.execute(
    "SELECT r.*, s.codigo FROM survey_response r JOIN survey s ON s.id = r.survey_id "
    "WHERE UPPER(r.person_name) LIKE ? OR UPPER(r.person_key) LIKE ?",
    (f"%{termo}%", f"%{termo}%")).fetchall()
if not respostas:
    print("Nenhuma resposta iniciada com esse nome. A pessoa nunca salvou um passo.")
    for r in conn.execute("SELECT username, role, full_name, linked_person_name FROM users WHERE UPPER(username) LIKE ? "
                          "OR UPPER(COALESCE(full_name,'')) LIKE ?", (f"%{termo}%", f"%{termo}%")):
        print("  usuário:", tuple(r))
    sys.exit(0)

for r in respostas:
    print("=" * 70)
    print(f"Pessoa: {r['person_name']}  | chave: {r['person_key']}  | papel: {r['papel']}  | unidade: {r['unidade']}")
    print(f"Iniciou: {r['iniciado_em']}  | última gravação: {r['atualizado_em']}  | enviada: {r['finalizado_em'] or 'NÃO'}")
    rid, sid = r["id"], r["survey_id"]

    print("\nRegras da pesquisa (mínimos):")
    for q in conn.execute("SELECT codigo, min_escolhas, max_escolhas, texto_obrigatorio, texto_min_chars, "
                          "texto_label FROM survey_question WHERE survey_id = ? ORDER BY codigo", (sid,)):
        print(f"  {q['codigo']}: mín {q['min_escolhas']} / máx {q['max_escolhas']}"
              + (f" + texto '{q['texto_label']}' ≥ {q['texto_min_chars']} caracteres" if q["texto_obrigatorio"] else ""))

    print("\nO que está gravado:")
    n_fro = conn.execute("SELECT COUNT(*) FROM survey_answer_frota WHERE response_id = ?", (rid,)).fetchone()[0]
    print(f"  P1 frotas: {n_fro}")
    for q in conn.execute(
            "SELECT question_code, SUM(option_id IS NOT NULL) n_opcoes, "
            "MAX(LENGTH(TRIM(COALESCE(texto_livre,'')))) n_texto "
            "FROM survey_answer WHERE response_id = ? GROUP BY question_code ORDER BY question_code", (rid,)):
        print(f"  {q['question_code']}: {q['n_opcoes']} opção(ões), texto com {q['n_texto'] or 0} caracteres")

    falta = pesquisa.validar(conn, sid, rid)
    print("\nRESULTADO:", "pode enviar — nada faltando" if not falta else "FALTA:")
    for f in falta:
        print("  -", f)
