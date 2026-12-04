"""Consolida a Pesquisa de Prioridades 2027 num Excel.

Uso (venv do CRM, no servidor):
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/relatorio_pesquisa.py
    /srv/passini/venv/crm/bin/python /srv/passini/apps/crm-comercial/relatorio_pesquisa.py --adesao

--adesao imprime na tela quem respondeu e quem falta, por unidade. Sem
argumento, gera o Excel completo em exports/.

PESO DA POSIÇÃO: (máximo de escolhas da pergunta + 1) − posição. Em P1, que
aceita 10, o 1º lugar vale 10 e o 10º vale 1. Quem marcou 5 e quem marcou 10
têm o mesmo peso no topo: a ordem manda mais que a quantidade.

A unicidade é por person_key: 27 das 64 pessoas têm cadastro repetido em
people_records e por id apareceriam duas vezes na lista de pendentes.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

PASTA_ENV_PADRAO = Path("/srv/passini/config/env")


def carregar_env(caminho: str = "") -> Path | None:
    candidatos = [Path(caminho)] if caminho else (
        sorted(PASTA_ENV_PADRAO.glob("*.env")) if PASTA_ENV_PADRAO.is_dir() else [])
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
            chave, valor = chave.strip(), valor.strip().strip('"').strip("'")
            if chave.startswith("PASSINI_") and chave not in os.environ:
                os.environ[chave] = valor
                achou = True
        if achou:
            return arquivo
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Relatório da Pesquisa de Prioridades 2027")
    ap.add_argument("--adesao", action="store_true", help="só a adesão, na tela")
    ap.add_argument("--pessoas", action="store_true",
                    help="lista o cadastro ativo e diz quem entra na conta da pesquisa")
    ap.add_argument("--env", default="")
    ap.add_argument("--company", type=int, default=0)
    args = ap.parse_args()

    carregar_env(args.env)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import backend  # noqa: PLC0415
    import pesquisa  # noqa: PLC0415

    with closing(backend.get_connection()) as conn:
        company_id = args.company or conn.execute(
            "SELECT id FROM companies ORDER BY id LIMIT 1").fetchone()["id"]
        survey = conn.execute(
            "SELECT * FROM survey WHERE company_id = ? AND codigo = ?",
            (company_id, pesquisa.conteudo.PESQUISA_CODIGO)).fetchone()
        if survey is None:
            print("Pesquisa não encontrada.")
            return 1
        if args.pessoas:
            print(f"{'NOME':<44}{'PAPEL':<22}{'UNIDADE':<14}{'CONTA?':<8}CHAVE")
            vistos = {}
            for linha in conn.execute(
                    "SELECT person_name, role_classification, base_unit, is_active, valid_to"
                    "  FROM people_records WHERE company_id = ? ORDER BY person_name",
                    (company_id,)):
                papel = backend.normalize_upper(linha["role_classification"] or "")
                ativo = linha["is_active"] == 1 and not (linha["valid_to"] or "")
                conta = ativo and ("VENDEDOR" in papel or "GERENTE" in papel)
                chave = backend.person_key(linha["person_name"])
                marca = "SIM" if conta else ("inativo" if not ativo else "não")
                if conta and chave in vistos:
                    marca = "DUPLICADO"
                elif conta:
                    vistos[chave] = linha["person_name"]
                print(f"{(linha['person_name'] or '')[:43]:<44}"
                      f"{(linha['role_classification'] or '(sem papel)')[:21]:<22}"
                      f"{(linha['base_unit'] or '(sem unidade)')[:13]:<14}{marca:<8}{chave}")
            print(f"\nNa conta da pesquisa: {len(vistos)} pessoa(s)")
            return 0

        sid = survey["id"]
        ajustadas = pesquisa.normalizar_unidades(conn)
        if ajustadas:
            print(f"(unidade normalizada em {ajustadas} resposta(s))")
        pessoas = backend.pesquisa_pessoas_esperadas(conn, company_id)
        resumo = pesquisa.adesao(conn, company_id, pessoas)

        print(f"Pesquisa: {survey['titulo']} · {survey['status']}"
              + (f" · fecha {survey['fecha_em']}" if survey["fecha_em"] else ""))
        print(f"{'UNIDADE':<14}{'ENVIOU':>7}{'ABERTO':>8}{'TOTAL':>7}{'%':>6}   PENDENTES")
        for unidade in sorted(resumo.get("unidades", {})):
            b = resumo["unidades"][unidade]
            pend = ", ".join(b["pendentes"][:6]) + ("…" if len(b["pendentes"]) > 6 else "")
            print(f"{unidade:<14}{b['enviados']:>7}{b['emAndamento']:>8}{b['total']:>7}"
                  f"{b['percentual']:>5.0f}%   {pend}")
        if args.adesao:
            return 0

        # ---------------------------------------------------------------- Excel
        from openpyxl import Workbook  # noqa: PLC0415
        from openpyxl.styles import Alignment, Font, PatternFill  # noqa: PLC0415

        maximos = {r["codigo"]: r["max_escolhas"] for r in conn.execute(
            "SELECT codigo, max_escolhas FROM survey_question WHERE survey_id = ?", (sid,))}
        wb = Workbook()
        cab = Font(bold=True, color="FFFFFF")
        fundo = PatternFill("solid", fgColor="15577D")

        def aba(titulo, colunas, linhas, larguras=None):
            ws = wb.create_sheet(titulo[:31])
            ws.append(colunas)
            for i, c in enumerate(ws[1], 1):
                c.font, c.fill = cab, fundo
                ws.column_dimensions[c.column_letter].width = (larguras or [])[i-1] \
                    if larguras and i <= len(larguras) else 18
            for linha in linhas:
                ws.append(linha)
            ws.freeze_panes = "A2"
            for row in ws.iter_rows(min_row=2):
                for c in row:
                    if isinstance(c.value, str) and len(c.value) > 60:
                        c.alignment = Alignment(wrap_text=True, vertical="top")
            return ws

        aba("Adesao", ["Unidade", "Enviaram", "Em aberto", "Total", "%", "Pendentes"],
            [[u, b["enviados"], b["emAndamento"], b["total"], b["percentual"],
              ", ".join(b["pendentes"])] for u, b in sorted(resumo.get("unidades", {}).items())],
            [16, 10, 10, 8, 8, 80])

        # --- frotas: percepção x realidade
        peso_p1 = (maximos.get("P1", 10) or 10) + 1
        frotas = defaultdict(lambda: {"peso": 0, "citacoes": 0, "primeiros": 0})
        for r in conn.execute(
                """SELECT resp.unidade, f.frota, f.linha, f.receita_ref, f.cobertura_ref,
                          f.origem_lista, a.posicao
                     FROM survey_answer_frota a
                     JOIN survey_response resp ON resp.id = a.response_id
                     LEFT JOIN survey_frota f ON f.id = a.survey_frota_id
                    WHERE resp.survey_id = ? AND resp.finalizado_em IS NOT NULL""", (sid,)):
            nome = r["frota"] or "(fora da lista)"
            chave = (r["unidade"], nome)
            d = frotas[chave]
            d["peso"] += max(0, peso_p1 - (r["posicao"] or peso_p1))
            d["citacoes"] += 1
            d["primeiros"] += 1 if r["posicao"] == 1 else 0
            d["linha"] = r["linha"] or ""
            d["receita"] = r["receita_ref"]
            d["cobertura"] = r["cobertura_ref"]
            d["herdada"] = "sim" if (r["origem_lista"] or "") else ""
        aba("Frotas", ["Unidade", "Frota", "Linha", "Peso", "Citações", "Em 1º",
                       "Receita 12m", "Cobertura %", "Lista herdada"],
            [[u, f, d.get("linha", ""), d["peso"], d["citacoes"], d["primeiros"],
              d.get("receita"), d.get("cobertura"), d.get("herdada", "")]
             for (u, f), d in sorted(frotas.items(), key=lambda x: (x[0][0], -x[1]["peso"]))],
            [14, 26, 8, 8, 10, 8, 14, 12, 12])

        # --- opções rankeadas (P2 a P5) e etiquetas
        for codigo, titulo in (("P2", "Pecas"), ("P3", "Unidade"),
                               ("P4", "Rotina"), ("P5", "Desenvolvimento")):
            peso_max = (maximos.get(codigo, 10) or 10) + 1
            acc = defaultdict(lambda: {"peso": 0, "citacoes": 0, "primeiros": 0})
            for r in conn.execute(
                    """SELECT resp.unidade, o.label, a.posicao
                         FROM survey_answer a
                         JOIN survey_response resp ON resp.id = a.response_id
                         JOIN survey_option o ON o.id = a.option_id
                        WHERE resp.survey_id = ? AND a.question_code = ?
                          AND resp.finalizado_em IS NOT NULL""", (sid, codigo)):
                d = acc[(r["unidade"], r["label"])]
                d["peso"] += max(0, peso_max - (r["posicao"] or peso_max))
                d["citacoes"] += 1
                d["primeiros"] += 1 if r["posicao"] == 1 else 0
            aba(titulo, ["Unidade", "Opção", "Peso", "Citações", "Em 1º"],
                [[u, lab, d["peso"], d["citacoes"], d["primeiros"]]
                 for (u, lab), d in sorted(acc.items(), key=lambda x: (x[0][0], -x[1]["peso"]))],
                [14, 46, 8, 10, 8])

        # --- textos abertos, com quem escreveu
        etiquetas = defaultdict(list)
        for r in conn.execute(
                """SELECT a.response_id, a.question_code, o.label
                     FROM survey_answer a JOIN survey_option o ON o.id = a.option_id
                     JOIN survey_response resp ON resp.id = a.response_id
                    WHERE resp.survey_id = ? AND a.question_code IN ('P6','P7')""", (sid,)):
            etiquetas[(r["response_id"], r["question_code"])].append(r["label"])
        rotulos = {"P2": "Sugestão sobre o mix", "P3": "Ação fora da lista",
                   "P4": "Compromisso para 2027", "P5": "Apoio que falta",
                   "P6": "Marketing", "P7": "Promoção"}
        linhas = []
        for r in conn.execute(
                """SELECT resp.unidade, resp.person_name, resp.papel, a.response_id,
                          a.question_code, a.texto_livre
                     FROM survey_answer a
                     JOIN survey_response resp ON resp.id = a.response_id
                    WHERE resp.survey_id = ? AND a.texto_livre IS NOT NULL
                      AND resp.finalizado_em IS NOT NULL
                    ORDER BY a.question_code, resp.unidade""", (sid,)):
            linhas.append([rotulos.get(r["question_code"], r["question_code"]),
                           r["unidade"], r["person_name"], r["papel"],
                           ", ".join(etiquetas.get((r["response_id"], r["question_code"]), [])),
                           r["texto_livre"]])
        aba("Textos", ["Pergunta", "Unidade", "Pessoa", "Papel", "Etiquetas", "Resposta"],
            linhas, [22, 14, 26, 10, 30, 100])

        wb.remove(wb["Sheet"])
        pasta = Path(os.path.dirname(os.path.abspath(__file__))) / "exports"
        pasta.mkdir(exist_ok=True)
        saida = pasta / f"pesquisa_2027_{datetime.now():%Y%m%d_%H%M}.xlsx"
        wb.save(saida)
        print(f"\nExcel: {saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
