"""Cria e atualiza a Pesquisa de Prioridades 2027 no banco do CRM.

Uso (venv do CRM, no servidor):
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/seed_pesquisa.py
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/seed_pesquisa.py --abrir --fecha 2026-12-16

É IDEMPOTENTE. Rodar de novo atualiza texto de pergunta, rótulo de opção e as
listas de frota sem apagar nenhuma resposta já dada — as respostas apontam para
o id da opção, e o id é preservado pelo ON CONFLICT ... DO UPDATE.

POR QUE ESTE SCRIPT CARREGA O ENV ANTES DE IMPORTAR O BACKEND

O backend resolve o diretório do banco no momento do import, lendo
PASSINI_CRM_DATA. Essa variável existe no serviço systemd, não na sessão SSH.
Rodado na mão sem ela, o backend não acha o banco de produção, cria um vazio em
/tmp/PassiniDashboardV2 e o script morre em "no such table: companies" — erro
que parece de schema e é de caminho. Então: lê o env do serviço primeiro,
importa o backend depois.

A lista de frotas vem do CSV do módulo Frotas do Radar. Gere o CSV antes:
    cd /srv/passini/apps/radar-rupturas && \\
      /srv/passini/venv/radar/bin/python extrair_frotas_pesquisa.py
"""
from __future__ import annotations

import argparse
import os
import sys
from contextlib import closing
from pathlib import Path

PASTA_ENV_PADRAO = Path("/srv/passini/config/env")


def carregar_env(caminho: str = "") -> Path | None:
    """Exporta as variáveis PASSINI_* do env file do serviço, se houver."""
    if caminho:
        candidatos = [Path(caminho)]
    elif PASTA_ENV_PADRAO.is_dir():
        candidatos = sorted(PASTA_ENV_PADRAO.glob("*.env"))
    else:
        candidatos = []
    for arquivo in candidatos:
        try:
            texto = arquivo.read_text(encoding="utf-8")
        except OSError:
            continue
        achou = False
        for linha in texto.splitlines():
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, valor = linha.split("=", 1)
            chave = chave.strip()
            valor = valor.strip().strip('"').strip("'")
            if chave.startswith("PASSINI_") and chave not in os.environ:
                os.environ[chave] = valor
                achou = True
        if achou:
            return arquivo
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Seed da Pesquisa de Prioridades 2027")
    ap.add_argument("--csv", default="", help="CSV de frotas por unidade gerado pelo Radar")
    ap.add_argument("--env", default="", help="env file do serviço (padrão: /srv/passini/config/env/*.env)")
    ap.add_argument("--data-dir", default="", help="força o diretório do banco")
    ap.add_argument("--abrir", action="store_true", help="deixa a pesquisa aberta para resposta")
    ap.add_argument("--fechar", action="store_true", help="encerra a pesquisa")
    ap.add_argument("--fecha", default="", help="data limite, formato AAAA-MM-DD")
    ap.add_argument("--company", type=int, default=0, help="id da empresa")
    ap.add_argument("--limpar-resposta", default="",
                    help="apaga a resposta de quem o nome casar (teste antes de abrir)")
    ap.add_argument("--sem-frotas", action="store_true",
                    help="atualiza só perguntas e opções, sem tocar nas listas de frota")
    args = ap.parse_args()

    if args.data_dir:
        os.environ["PASSINI_CRM_DATA"] = args.data_dir
        print(f"diretório do banco forçado: {args.data_dir}")
    else:
        usado = carregar_env(args.env)
        print(f"env do serviço: {usado}" if usado else
              "env do serviço: não encontrado (seguindo com o ambiente atual)")

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import backend  # noqa: PLC0415 — depois do env, de propósito
    import pesquisa  # noqa: PLC0415

    print(f"banco: {backend.DB_PATH}")
    if not Path(backend.DB_PATH).exists():
        print("ERRO: esse arquivo de banco não existe. O serviço usa outro caminho.")
        print("Veja qual com:  systemctl cat passini-crm | grep -i environment")
        print("E rode de novo com:  --data-dir <diretorio>")
        return 1

    with closing(backend.get_connection()) as conn:
        existe = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='companies'").fetchone()
        if not existe:
            print("ERRO: o banco não tem a tabela companies — este não é o banco do CRM.")
            print("Confira o caminho acima contra o que o serviço usa:")
            print("  systemctl cat passini-crm | grep -i environment")
            return 1

        pesquisa.init_schema(conn)
        company_id = args.company
        if not company_id:
            linha = conn.execute("SELECT id, name FROM companies ORDER BY id LIMIT 1").fetchone()
            if linha is None:
                print("ERRO: nenhuma empresa cadastrada.")
                return 1
            company_id = linha["id"]
            print(f"empresa: {linha['name']} (id {company_id})")

        if args.limpar_resposta:
            alvo = args.limpar_resposta.strip().upper()
            linhas = conn.execute(
                "SELECT r.id, r.person_name, r.person_key FROM survey_response r"
                " JOIN survey s ON s.id = r.survey_id"
                " WHERE s.company_id = ? AND s.codigo = ?",
                (company_id, pesquisa.conteudo.PESQUISA_CODIGO)).fetchall()
            achados = [l for l in linhas
                       if alvo in (l["person_name"] or "").upper()
                       or alvo in (l["person_key"] or "").upper()]
            if not achados:
                print(f"nenhuma resposta casou com \"{args.limpar_resposta}\"")
            for l in achados:
                for tabela in ("survey_answer", "survey_answer_frota", "survey_answer_mix"):
                    conn.execute(f"DELETE FROM {tabela} WHERE response_id = ?", (l["id"],))
                conn.execute("DELETE FROM survey_response WHERE id = ?", (l["id"],))
                print(f"resposta apagada: {l['person_name']} ({l['person_key']})")
            conn.commit()

        resumo = pesquisa.seed_estrutura(conn, company_id)
        print(f"perguntas: {resumo['perguntas']} | tipos de peça: {resumo['tipos_peca']}"
              f" | outras opções: {resumo['opcoes']}")

        if not args.sem_frotas:
            try:
                frotas = pesquisa.seed_frotas(conn, company_id,
                                              args.csv or pesquisa.CSV_FROTAS_PADRAO)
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

        status = "aberta" if args.abrir else ("fechada" if args.fechar else None)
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
