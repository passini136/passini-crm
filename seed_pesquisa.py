"""Cria e atualiza a Pesquisa de Prioridades 2027 no banco do CRM.

Uso (venv do CRM, no servidor):
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/seed_pesquisa.py
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/seed_pesquisa.py --abrir --fecha 2026-12-16

É IDEMPOTENTE. Rodar de novo atualiza texto de pergunta, rótulo de opção e as
listas de frota sem apagar nenhuma resposta já dada — as respostas apontam para
o id da opção, e o id é preservado pelo ON CONFLICT ... DO UPDATE.

A lista de frotas vem do CSV do módulo Frotas do Radar. Gere o CSV antes:
    cd /srv/passini/apps/radar-rupturas && \\
      /srv/passini/venv/radar/bin/python extrair_frotas_pesquisa.py
"""
from __future__ import annotations

import argparse
import os
import sys
from contextlib import closing

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import backend  # noqa: E402
import pesquisa  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Seed da Pesquisa de Prioridades 2027")
    ap.add_argument("--csv", default=pesquisa.CSV_FROTAS_PADRAO,
                    help="CSV de frotas por unidade gerado pelo Radar")
    ap.add_argument("--abrir", action="store_true",
                    help="deixa a pesquisa aberta para resposta")
    ap.add_argument("--fechar", action="store_true",
                    help="encerra a pesquisa (ninguém mais responde)")
    ap.add_argument("--fecha", default="", help="data limite, formato AAAA-MM-DD")
    ap.add_argument("--company", type=int, default=0, help="id da empresa")
    ap.add_argument("--sem-frotas", action="store_true",
                    help="atualiza só perguntas e opções, sem tocar nas listas de frota")
    args = ap.parse_args()

    print(f"banco: {backend.DB_PATH}")
    with closing(backend.get_connection()) as conn:
        pesquisa.init_schema(conn)
        company_id = args.company
        if not company_id:
            linha = conn.execute("SELECT id, name FROM companies ORDER BY id LIMIT 1").fetchone()
            if linha is None:
                print("ERRO: nenhuma empresa cadastrada.")
                return 1
            company_id = linha["id"]
            print(f"empresa: {linha['name']} (id {company_id})")

        resumo = pesquisa.seed_estrutura(conn, company_id)
        print(f"perguntas: {resumo['perguntas']} | tipos de peça: {resumo['tipos_peca']}"
              f" | outras opções: {resumo['opcoes']}")

        if not args.sem_frotas:
            try:
                frotas = pesquisa.seed_frotas(conn, company_id, args.csv)
            except FileNotFoundError as erro:
                print(f"ERRO: {erro}")
                print("Gere o CSV no Radar antes (veja o cabeçalho deste arquivo).")
                return 1
            for unidade in sorted(frotas):
                herdada = conn.execute(
                    "SELECT COUNT(*) FROM survey_frota f JOIN survey s ON s.id = f.survey_id"
                    " WHERE s.company_id = ? AND f.unidade = ? AND f.origem_lista <> ''",
                    (company_id, unidade)).fetchone()[0]
                marca = f"  ({herdada} herdadas)" if herdada else ""
                print(f"  {unidade:<12} {frotas[unidade]:>3} frotas{marca}")
            porlinha = conn.execute(
                "SELECT f.linha, COUNT(*) n FROM survey_frota f JOIN survey s"
                " ON s.id = f.survey_id WHERE s.company_id = ? GROUP BY f.linha",
                (company_id,)).fetchall()
            print("  linha: " + " | ".join(f"{r['linha']}={r['n']}" for r in porlinha))

        status = None
        if args.abrir:
            status = "aberta"
        elif args.fechar:
            status = "fechada"
        if status or args.fecha:
            campos, valores = [], []
            if status:
                campos.append("status = ?")
                valores.append(status)
            if args.fecha:
                campos.append("fecha_em = ?")
                valores.append(args.fecha)
            valores.extend([company_id, pesquisa.conteudo.PESQUISA_CODIGO])
            conn.execute(f"UPDATE survey SET {', '.join(campos)}"
                         " WHERE company_id = ? AND codigo = ?", valores)
            conn.commit()

        atual = conn.execute(
            "SELECT status, fecha_em FROM survey WHERE company_id = ? AND codigo = ?",
            (company_id, pesquisa.conteudo.PESQUISA_CODIGO)).fetchone()
        print(f"situação: {atual['status']}"
              + (f" | fecha em {atual['fecha_em']}" if atual["fecha_em"] else ""))
        respostas = conn.execute(
            "SELECT COUNT(*) t, SUM(CASE WHEN finalizado_em IS NOT NULL THEN 1 ELSE 0 END) f"
            " FROM survey_response r JOIN survey s ON s.id = r.survey_id"
            " WHERE s.company_id = ?", (company_id,)).fetchone()
        print(f"respostas: {respostas['t'] or 0} iniciadas, {respostas['f'] or 0} enviadas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
