# -*- coding: utf-8 -*-
"""Motor da Pesquisa de Prioridades 2027 (CRM Passini).

O conteúdo (perguntas, tipos de peça, regras de frota) está em
pesquisa_content.py. Aqui ficam schema, seed, leitura e gravação.

Duas decisões que valem explicar:

1. UMA RESPOSTA POR PESSOA, não por cadastro. 27 das 64 pessoas têm cadastro
   repetido em people_records; a unicidade é por person_key, senão a mesma
   pessoa responde duas vezes e aparece duas vezes na lista de pendentes.

2. receita_ref e cobertura_ref ficam CONGELADAS em survey_frota na data da
   extração. A matriz percepção x realidade não pode depender de o Radar estar
   de pé no dia da consolidação.
"""
from __future__ import annotations

import csv
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import pesquisa_content as conteudo

CSV_FROTAS_PADRAO = "/srv/passini/apps/radar-rupturas/exports/frotas_pesquisa_2027.csv"


def _agora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# --------------------------------------------------------------- schema ---
def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS survey (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            codigo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            periodo TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'rascunho',
            abre_em TEXT,
            fecha_em TEXT,
            publico TEXT NOT NULL DEFAULT 'ambos',
            criado_em TEXT NOT NULL,
            UNIQUE(company_id, codigo)
        );

        CREATE TABLE IF NOT EXISTS survey_question (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            survey_id INTEGER NOT NULL,
            codigo TEXT NOT NULL,
            tela INTEGER NOT NULL,
            ordem INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            ajuda TEXT NOT NULL DEFAULT '',
            min_escolhas INTEGER NOT NULL DEFAULT 0,
            max_escolhas INTEGER NOT NULL DEFAULT 0,
            texto_label TEXT NOT NULL DEFAULT '',
            texto_obrigatorio INTEGER NOT NULL DEFAULT 0,
            texto_min_chars INTEGER NOT NULL DEFAULT 0,
            UNIQUE(survey_id, codigo)
        );

        CREATE TABLE IF NOT EXISTS survey_option (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            survey_id INTEGER NOT NULL,
            escopo TEXT NOT NULL,
            codigo TEXT NOT NULL,
            label TEXT NOT NULL,
            grupo TEXT NOT NULL DEFAULT '',
            universal INTEGER NOT NULL DEFAULT 0,
            principal INTEGER NOT NULL DEFAULT 0,
            so_pesada INTEGER NOT NULL DEFAULT 0,
            ordem INTEGER NOT NULL DEFAULT 0,
            UNIQUE(survey_id, escopo, codigo)
        );

        CREATE TABLE IF NOT EXISTS survey_option_alfa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            option_id INTEGER NOT NULL,
            item_group TEXT NOT NULL DEFAULT '',
            item_type TEXT NOT NULL DEFAULT '',
            item_subgroup TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS survey_frota (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            survey_id INTEGER NOT NULL,
            unidade TEXT NOT NULL,
            frota TEXT NOT NULL,
            linha TEXT NOT NULL DEFAULT 'L',
            ordem INTEGER NOT NULL DEFAULT 0,
            rank_radar INTEGER,
            receita_ref REAL,
            qtd_ref REAL,
            solicitacoes_ref REAL,
            cobertura_ref REAL,
            origem_lista TEXT NOT NULL DEFAULT '',
            UNIQUE(survey_id, unidade, frota)
        );

        CREATE TABLE IF NOT EXISTS survey_response (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            survey_id INTEGER NOT NULL,
            company_id INTEGER NOT NULL,
            person_key TEXT NOT NULL,
            person_name TEXT NOT NULL DEFAULT '',
            people_record_id INTEGER,
            unidade TEXT NOT NULL DEFAULT '',
            papel TEXT NOT NULL DEFAULT '',
            iniciado_em TEXT NOT NULL,
            atualizado_em TEXT NOT NULL,
            finalizado_em TEXT,
            pontos_creditados INTEGER NOT NULL DEFAULT 0,
            UNIQUE(survey_id, person_key)
        );

        CREATE TABLE IF NOT EXISTS survey_answer (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            response_id INTEGER NOT NULL,
            question_code TEXT NOT NULL,
            option_id INTEGER,
            posicao INTEGER,
            texto_livre TEXT
        );

        CREATE TABLE IF NOT EXISTS survey_answer_frota (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            response_id INTEGER NOT NULL,
            survey_frota_id INTEGER,
            frota_texto TEXT NOT NULL DEFAULT '',
            posicao INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS survey_answer_mix (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            response_id INTEGER NOT NULL,
            escopo TEXT NOT NULL,
            survey_frota_id INTEGER,
            frota_texto TEXT NOT NULL DEFAULT '',
            option_id INTEGER NOT NULL
        );

        CREATE INDEX IF NOT EXISTS ix_survey_frota_unidade
            ON survey_frota(survey_id, unidade, ordem);
        CREATE INDEX IF NOT EXISTS ix_survey_answer_resp
            ON survey_answer(response_id, question_code);
        CREATE INDEX IF NOT EXISTS ix_survey_answer_frota_resp
            ON survey_answer_frota(response_id, posicao);
        CREATE INDEX IF NOT EXISTS ix_survey_answer_mix_resp
            ON survey_answer_mix(response_id, escopo);
        CREATE INDEX IF NOT EXISTS ix_survey_option_alfa_opt
            ON survey_option_alfa(option_id);
        """
    )
    conn.commit()


# ----------------------------------------------------------------- seed ---
def _survey_id(conn: sqlite3.Connection, company_id: int, criar: bool = True) -> int | None:
    linha = conn.execute(
        "SELECT id FROM survey WHERE company_id = ? AND codigo = ?",
        (company_id, conteudo.PESQUISA_CODIGO),
    ).fetchone()
    if linha:
        return linha[0]
    if not criar:
        return None
    cur = conn.execute(
        "INSERT INTO survey (company_id, codigo, titulo, periodo, status, publico, criado_em)"
        " VALUES (?, ?, ?, ?, 'rascunho', 'ambos', ?)",
        (company_id, conteudo.PESQUISA_CODIGO, conteudo.PESQUISA_TITULO,
         conteudo.PESQUISA_PERIODO, _agora()),
    )
    return int(cur.lastrowid)


def seed_estrutura(conn: sqlite3.Connection, company_id: int) -> dict[str, int]:
    """Perguntas e opções. Idempotente: pode rodar quantas vezes precisar."""
    sid = _survey_id(conn, company_id)
    for ordem, p in enumerate(conteudo.PERGUNTAS, 1):
        conn.execute(
            """INSERT INTO survey_question
                 (survey_id, codigo, tela, ordem, tipo, titulo, ajuda, min_escolhas,
                  max_escolhas, texto_label, texto_obrigatorio, texto_min_chars)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(survey_id, codigo) DO UPDATE SET
                 tela=excluded.tela, ordem=excluded.ordem, tipo=excluded.tipo,
                 titulo=excluded.titulo, ajuda=excluded.ajuda,
                 min_escolhas=excluded.min_escolhas, max_escolhas=excluded.max_escolhas,
                 texto_label=excluded.texto_label,
                 texto_obrigatorio=excluded.texto_obrigatorio,
                 texto_min_chars=excluded.texto_min_chars""",
            (sid, p["codigo"], p["tela"], ordem, p["tipo"], p["titulo"], p["ajuda"],
             p["min_escolhas"], p["max_escolhas"], p["texto_label"],
             p["texto_obrigatorio"], p["texto_min_chars"]),
        )

    def grava_opcao(escopo: str, codigo: str, label: str, grupo: str = "",
                    universal: int = 0, principal: int = 0, so_pesada: int = 0,
                    ordem: int = 0) -> int:
        conn.execute(
            """INSERT INTO survey_option
                 (survey_id, escopo, codigo, label, grupo, universal, principal,
                  so_pesada, ordem)
               VALUES (?,?,?,?,?,?,?,?,?)
               ON CONFLICT(survey_id, escopo, codigo) DO UPDATE SET
                 label=excluded.label, grupo=excluded.grupo,
                 universal=excluded.universal, principal=excluded.principal,
                 so_pesada=excluded.so_pesada, ordem=excluded.ordem""",
            (sid, escopo, codigo, label, grupo, universal, principal, so_pesada, ordem),
        )
        return int(conn.execute(
            "SELECT id FROM survey_option WHERE survey_id=? AND escopo=? AND codigo=?",
            (sid, escopo, codigo)).fetchone()[0])

    for i, (codigo, label, grupo, univ, princ, pesada, alfa) in enumerate(
            conteudo.TIPOS_PECA, 1):
        oid = grava_opcao("P2", codigo, label, grupo, univ, princ, pesada, i)
        conn.execute("DELETE FROM survey_option_alfa WHERE option_id = ?", (oid,))
        for grp, tipo, sub in alfa:
            conn.execute(
                "INSERT INTO survey_option_alfa (option_id, item_group, item_type,"
                " item_subgroup) VALUES (?,?,?,?)", (oid, grp, tipo, sub))

    # Opção que saiu do conteúdo precisa sair do banco, senão continua aparecendo
    # na tela e contando na consolidação. O que apontava para ela vai junto.
    vivos = [t[0] for t in conteudo.TIPOS_PECA]
    marcas = ",".join("?" * len(vivos))
    mortos = [r[0] for r in conn.execute(
        f"SELECT id FROM survey_option WHERE survey_id = ? AND escopo = 'P2'"
        f" AND codigo NOT IN ({marcas})", [sid, *vivos])]
    for oid in mortos:
        conn.execute("DELETE FROM survey_option_alfa WHERE option_id = ?", (oid,))
        conn.execute("DELETE FROM survey_answer WHERE option_id = ?", (oid,))
        conn.execute("DELETE FROM survey_option WHERE id = ?", (oid,))
    # O mix por frota deixou de existir: a pergunta virou um ranking único.
    conn.execute("DELETE FROM survey_answer_mix")

    for escopo, lista in (("P3", conteudo.OPCOES_P3), ("P4", conteudo.OPCOES_P4),
                          ("P5", conteudo.OPCOES_P5), ("P6_TAG", conteudo.ETIQUETAS_P6)):
        for i, label in enumerate(lista, 1):
            grava_opcao(escopo, f"{escopo}_{i:02d}", label, ordem=i)

    conn.commit()
    return {
        "perguntas": len(conteudo.PERGUNTAS),
        "tipos_peca": len(conteudo.TIPOS_PECA),
        "opcoes": len(conteudo.OPCOES_P3) + len(conteudo.OPCOES_P4)
                  + len(conteudo.OPCOES_P5) + len(conteudo.ETIQUETAS_P6),
    }


def _ler_csv_frotas(caminho: str) -> dict[str, list[dict[str, Any]]]:
    """Lê o CSV do Radar. Unifica grafia e soma o que era a mesma máquina."""
    arquivo = Path(caminho)
    if not arquivo.exists():
        raise FileNotFoundError(f"CSV do Radar não encontrado: {caminho}")
    por_unidade: dict[str, dict[str, dict[str, Any]]] = {}
    with arquivo.open(encoding="utf-8-sig", newline="") as fh:
        for linha in csv.DictReader(fh, delimiter=";"):
            unidade = conteudo.chave_unidade(linha.get("unidade"))
            frota = conteudo.normalizar_frota(linha.get("frota") or "")
            if not unidade or not frota:
                continue

            def num(chave: str) -> float:
                try:
                    return float((linha.get(chave) or "0").replace(",", "."))
                except (TypeError, ValueError):
                    return 0.0

            atual = por_unidade.setdefault(unidade, {}).get(frota)
            novo = {
                "frota": frota,
                "rank": int(num("rank")) or 999,
                "receita": num("receita"),
                "qtd": num("qtd_vendida"),
                "solic": num("solicitacoes"),
                "cobertura": num("cobertura"),
            }
            if atual is None:
                por_unidade[unidade][frota] = novo
            else:
                # grafia duplicada: soma volume, mantém o rank e a cobertura
                # do registro de maior receita.
                if novo["receita"] > atual["receita"]:
                    novo["receita"] += atual["receita"]
                    novo["qtd"] += atual["qtd"]
                    novo["solic"] += atual["solic"]
                    novo["rank"] = min(novo["rank"], atual["rank"])
                    por_unidade[unidade][frota] = novo
                else:
                    atual["receita"] += novo["receita"]
                    atual["qtd"] += novo["qtd"]
                    atual["solic"] += novo["solic"]
                    atual["rank"] = min(atual["rank"], novo["rank"])
    return {u: sorted(v.values(), key=lambda r: r["rank"]) for u, v in por_unidade.items()}


def seed_frotas(conn: sqlite3.Connection, company_id: int,
                caminho_csv: str = CSV_FROTAS_PADRAO) -> dict[str, int]:
    """Carrega as listas de frota por unidade. Substitui o que já existia."""
    sid = _survey_id(conn, company_id)
    bruto = _ler_csv_frotas(caminho_csv)
    resultado: dict[str, int] = {}

    unidades = set(bruto) | set(conteudo.LISTA_HERDADA)
    for unidade in sorted(unidades):
        origem = conteudo.LISTA_HERDADA.get(unidade, "")
        base = bruto.get(origem or unidade, [])
        if not base:
            continue
        proprios = {r["frota"]: r for r in bruto.get(unidade, [])}
        itens: list[dict[str, Any]] = []
        vistos: set[str] = set()
        cotas = dict(getattr(conteudo, "COTA_POR_LINHA", {"L": 45, "MP": 25}))
        usados = {"L": 0, "MP": 0}
        for registro in base:
            nome = registro["frota"]
            categoria = "L" if conteudo.classificar_linha(nome) == "L" else "MP"
            if usados[categoria] >= cotas.get(categoria, 45):
                continue
            usados[categoria] += 1
            # Na lista herdada os números de referência são os da PRÓPRIA
            # unidade quando ela já vendeu a frota; se nunca vendeu, ficam
            # vazios — melhor nulo do que número de outra unidade.
            ref = proprios.get(nome) if origem else registro
            itens.append({"frota": nome, "ref": ref, "rank": registro["rank"],
                          "origem": origem})
            vistos.add(nome)
        for nome in conteudo.FROTAS_LOCAIS.get(unidade, []):
            nome = conteudo.normalizar_frota(nome)
            if nome in vistos:
                continue
            # frota própria da unidade: não é herdada, mesmo numa lista herdada.
            itens.append({"frota": nome, "ref": proprios.get(nome), "rank": None,
                          "origem": ""})
            vistos.add(nome)

        # Atualiza no lugar em vez de apagar e recriar: o id da frota é o que a
        # resposta do vendedor guarda. Apagar a lista para recarregá-la deixaria
        # toda resposta já dada apontando para id que não existe mais.
        for ordem, item in enumerate(itens, 1):
            ref = item["ref"] or {}
            conn.execute(
                """INSERT INTO survey_frota
                     (survey_id, unidade, frota, linha, ordem, rank_radar, receita_ref,
                      qtd_ref, solicitacoes_ref, cobertura_ref, origem_lista)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(survey_id, unidade, frota) DO UPDATE SET
                     linha=excluded.linha, ordem=excluded.ordem,
                     rank_radar=excluded.rank_radar, receita_ref=excluded.receita_ref,
                     qtd_ref=excluded.qtd_ref, solicitacoes_ref=excluded.solicitacoes_ref,
                     cobertura_ref=excluded.cobertura_ref,
                     origem_lista=excluded.origem_lista""",
                (sid, unidade, item["frota"],
                 conteudo.classificar_linha(item["frota"]), ordem,
                 ref.get("rank") if ref else None,
                 ref.get("receita") if ref else None,
                 ref.get("qtd") if ref else None,
                 ref.get("solic") if ref else None,
                 ref.get("cobertura") if ref else None,
                 item.get("origem", "")),
            )
        # Frota que saiu da lista: some junto com o que apontava para ela, senão
        # fica resposta órfã que a consolidação conta e não sabe nomear.
        nomes = [i["frota"] for i in itens]
        marcas = ",".join("?" * len(nomes))
        saindo = [r[0] for r in conn.execute(
            f"SELECT id FROM survey_frota WHERE survey_id = ? AND unidade = ?"
            f" AND frota NOT IN ({marcas})", [sid, unidade, *nomes])]
        for fid in saindo:
            conn.execute("DELETE FROM survey_answer_frota WHERE survey_frota_id = ?", (fid,))
            conn.execute("DELETE FROM survey_answer_mix WHERE survey_frota_id = ?", (fid,))
            conn.execute("DELETE FROM survey_frota WHERE id = ?", (fid,))
        resultado[unidade] = len(itens)
        if saindo:
            resultado[unidade + " (saíram)"] = len(saindo)
    conn.commit()
    return resultado


# ---------------------------------------------------------------- leitura ---
def _pesquisa_aberta(conn: sqlite3.Connection, company_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM survey WHERE company_id = ? AND codigo = ?",
        (company_id, conteudo.PESQUISA_CODIGO)).fetchone()


def _resposta(conn: sqlite3.Connection, survey_id: int, person_key: str,
              criar: bool = False, ctx: dict[str, Any] | None = None) -> sqlite3.Row | None:
    linha = conn.execute(
        "SELECT * FROM survey_response WHERE survey_id = ? AND person_key = ?",
        (survey_id, person_key)).fetchone()
    if linha or not criar:
        return linha
    ctx = ctx or {}
    conn.execute(
        """INSERT INTO survey_response
             (survey_id, company_id, person_key, person_name, people_record_id,
              unidade, papel, iniciado_em, atualizado_em)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (survey_id, ctx.get("company_id"), person_key, ctx.get("person_name", ""),
         ctx.get("people_record_id"), conteudo.chave_unidade(ctx.get("unidade")),
         ctx.get("papel", ""), _agora(), _agora()),
    )
    conn.commit()
    return conn.execute(
        "SELECT * FROM survey_response WHERE survey_id = ? AND person_key = ?",
        (survey_id, person_key)).fetchone()


def normalizar_unidades(conn: sqlite3.Connection) -> int:
    """Põe as respostas já gravadas na mesma chave de unidade.

    Quem respondeu antes desta correção guardou a unidade como o cadastro
    escreve ("01 MATRIZ", "ZONA SUL"). Sem isso, a consolidação mostraria a
    mesma unidade em duas linhas, cada uma com parte das respostas.
    """
    ajustadas = 0
    for linha in conn.execute(
            "SELECT DISTINCT unidade FROM survey_response WHERE unidade <> ''"):
        bruta = linha[0]
        canonica = conteudo.chave_unidade(bruta)
        if canonica and canonica != bruta:
            cur = conn.execute(
                "UPDATE survey_response SET unidade = ? WHERE unidade = ?",
                (canonica, bruta))
            ajustadas += cur.rowcount
    if ajustadas:
        conn.commit()
    return ajustadas


def estado(conn: sqlite3.Connection, ctx: dict[str, Any]) -> dict[str, Any]:
    company_id = ctx["company_id"]
    pesquisa = _pesquisa_aberta(conn, company_id)
    if pesquisa is None:
        return {"disponivel": False, "motivo": "A pesquisa ainda não foi criada."}
    if pesquisa["status"] != "aberta" and not ctx.get("pode_administrar"):
        return {"disponivel": False,
                "motivo": "A pesquisa não está aberta para resposta."}
    sid = pesquisa["id"]
    unidade = conteudo.chave_unidade(ctx.get("unidade"))

    perguntas = [dict(r) for r in conn.execute(
        "SELECT codigo, tela, ordem, tipo, titulo, ajuda, min_escolhas, max_escolhas,"
        " texto_label, texto_obrigatorio, texto_min_chars FROM survey_question"
        " WHERE survey_id = ? ORDER BY ordem", (sid,))]

    opcoes: dict[str, list[dict[str, Any]]] = {}
    for r in conn.execute(
            "SELECT id, escopo, codigo, label, grupo, universal, principal, so_pesada"
            " FROM survey_option WHERE survey_id = ? ORDER BY escopo, ordem", (sid,)):
        opcoes.setdefault(r["escopo"], []).append(dict(r))

    frotas = [dict(r) for r in conn.execute(
        "SELECT id, frota, linha, ordem, receita_ref, cobertura_ref, origem_lista"
        " FROM survey_frota WHERE survey_id = ? AND unidade = ? ORDER BY ordem",
        (sid, unidade))]

    resposta = _resposta(conn, sid, ctx["person_key"])
    rascunho: dict[str, Any] = {"p1": [], "p2": [], "p3": [], "p4": [], "p5": [],
                                "p6": [], "p7": [], "textos": {}, "finalizado": False}
    if resposta is not None:
        rid = resposta["id"]
        rascunho["finalizado"] = bool(resposta["finalizado_em"])
        rascunho["p1"] = [{"frotaId": r["survey_frota_id"], "frotaTexto": r["frota_texto"]}
                          for r in conn.execute(
                              "SELECT survey_frota_id, frota_texto FROM survey_answer_frota"
                              " WHERE response_id = ? ORDER BY posicao", (rid,))]
        for r in conn.execute(
                "SELECT question_code, option_id, posicao, texto_livre FROM survey_answer"
                " WHERE response_id = ? ORDER BY question_code, posicao", (rid,)):
            codigo = r["question_code"].lower()
            if r["option_id"]:
                rascunho.setdefault(codigo, [])
                if isinstance(rascunho[codigo], list):
                    rascunho[codigo].append(r["option_id"])
            if r["texto_livre"]:
                rascunho["textos"][codigo] = r["texto_livre"]

    # Quem administra pode olhar a lista de qualquer unidade. Serve para
    # conferir as 6 listas antes de abrir, e para o diretor, cujo cadastro não
    # tem unidade base — sem isso a tela 1 vinha vazia para ele.
    unidades = []
    if ctx.get("pode_administrar"):
        unidades = [r[0] for r in conn.execute(
            "SELECT DISTINCT unidade FROM survey_frota WHERE survey_id = ?"
            " ORDER BY unidade", (sid,))]

    aviso = ""
    if not frotas:
        aviso = (f"Não encontrei a lista de frotas da unidade "
                 f"{ctx.get('unidade') or 'não identificada'}. Avise a Diretoria "
                 f"Comercial — as outras perguntas você já pode responder.")

    return {
        "disponivel": True,
        "avisoFrotas": aviso,
        "pesquisa": {"titulo": pesquisa["titulo"], "periodo": pesquisa["periodo"],
                     "status": pesquisa["status"], "fechaEm": pesquisa["fecha_em"]},
        "unidade": unidade,
        "podeAdministrar": bool(ctx.get("pode_administrar")),
        "podeAcompanhar": bool(ctx.get("pode_administrar"))
                          or bool(ctx.get("eh_gestor"))
                          or "GERENTE" in str(ctx.get("papel") or "").upper(),
        "podeVerRespostas": bool(ctx.get("pode_administrar"))
                            or bool(ctx.get("eh_gestor"))
                            or "GERENTE" in str(ctx.get("papel") or "").upper(),
        "unidades": unidades,
        "perguntas": perguntas,
        "opcoes": opcoes,
        "frotas": frotas,
        "rascunho": rascunho,
    }


# --------------------------------------------------------------- gravação ---
def _opcoes_validas(conn: sqlite3.Connection, sid: int, escopo: str) -> set[int]:
    return {r[0] for r in conn.execute(
        "SELECT id FROM survey_option WHERE survey_id = ? AND escopo = ?", (sid, escopo))}


def _frotas_validas(conn: sqlite3.Connection, sid: int, unidade: str) -> set[int]:
    return {r[0] for r in conn.execute(
        "SELECT id FROM survey_frota WHERE survey_id = ? AND unidade = ?", (sid, unidade))}


def _lista_ints(valor: Any, permitidos: set[int], limite: int) -> list[int]:
    """Filtra o que o front mandou: só ids desta pesquisa, sem repetir."""
    saida: list[int] = []
    for item in (valor or [])[:limite]:
        try:
            num = int(item)
        except (TypeError, ValueError):
            continue
        if num in permitidos and num not in saida:
            saida.append(num)
    return saida


def salvar(conn: sqlite3.Connection, ctx: dict[str, Any], dados: dict[str, Any],
           finalizar: bool = False) -> tuple[int, dict[str, Any]]:
    company_id = ctx["company_id"]
    pesquisa = _pesquisa_aberta(conn, company_id)
    if pesquisa is None:
        return 404, {"error": "Pesquisa não encontrada."}
    if pesquisa["status"] != "aberta":
        return 403, {"error": "A pesquisa não está aberta para resposta."}
    sid = pesquisa["id"]
    unidade = conteudo.chave_unidade(ctx.get("unidade"))
    if not unidade:
        return 400, {"error": "Não consegui identificar a sua unidade no cadastro. "
                              "Fale com a Diretoria Comercial."}

    resposta = _resposta(conn, sid, ctx["person_key"], criar=True, ctx=ctx)
    if resposta is None:
        return 500, {"error": "Não consegui abrir a sua resposta."}
    if resposta["finalizado_em"]:
        return 409, {"error": "A sua pesquisa já foi enviada."}
    rid = resposta["id"]

    frotas_ok = _frotas_validas(conn, sid, unidade)

    if "p1" in dados:
        conn.execute("DELETE FROM survey_answer_frota WHERE response_id = ?", (rid,))
        posicao = 0
        livres = 0
        for item in (dados.get("p1") or [])[:10]:
            fid = item.get("frotaId") if isinstance(item, dict) else item
            texto = (item.get("frotaTexto") or "").strip() if isinstance(item, dict) else ""
            posicao += 1
            if fid and int(fid) in frotas_ok:
                conn.execute(
                    "INSERT INTO survey_answer_frota (response_id, survey_frota_id,"
                    " frota_texto, posicao) VALUES (?,?,'',?)", (rid, int(fid), posicao))
            elif texto and livres < 2:
                livres += 1
                conn.execute(
                    "INSERT INTO survey_answer_frota (response_id, survey_frota_id,"
                    " frota_texto, posicao) VALUES (?,NULL,?,?)",
                    (rid, conteudo.normalizar_frota(texto), posicao))
            else:
                posicao -= 1

    textos = dados.get("textos") or {}
    for codigo in ("P2", "P3", "P4", "P5", "P6", "P7"):
        chave = codigo.lower()
        tem_opcoes = chave in dados
        tem_texto = chave in textos
        if not tem_opcoes and not tem_texto:
            continue
        conn.execute("DELETE FROM survey_answer WHERE response_id = ? AND"
                     " question_code = ?", (rid, codigo))
        escopo = {"P6": "P6_TAG", "P7": "P2"}.get(codigo, codigo)
        limite = {"P2": 25, "P3": 5, "P4": 3, "P5": 3, "P6": 1, "P7": 3}[codigo]
        for posicao, oid in enumerate(
                _lista_ints(dados.get(chave), _opcoes_validas(conn, sid, escopo), limite), 1):
            conn.execute(
                "INSERT INTO survey_answer (response_id, question_code, option_id,"
                " posicao, texto_livre) VALUES (?,?,?,?,NULL)", (rid, codigo, oid, posicao))
        texto = (textos.get(chave) or "").strip()
        if texto:
            conn.execute(
                "INSERT INTO survey_answer (response_id, question_code, option_id,"
                " posicao, texto_livre) VALUES (?,?,NULL,NULL,?)",
                (rid, codigo, texto[:4000]))

    conn.execute("UPDATE survey_response SET atualizado_em = ? WHERE id = ?",
                 (_agora(), rid))
    conn.commit()

    if not finalizar:
        return 200, {"ok": True, "salvo": True}

    pendencias = validar(conn, sid, rid)
    if pendencias:
        return 400, {"error": "Faltou responder:", "pendencias": pendencias}
    conn.execute("UPDATE survey_response SET finalizado_em = ?, atualizado_em = ?"
                 " WHERE id = ?", (_agora(), _agora(), rid))
    conn.commit()
    return 200, {"ok": True, "finalizado": True}


# Em que passo da tela cada pergunta aparece — a pendência precisa dizer onde
# voltar, senão a pessoa relê as seis telas procurando o que faltou.
PASSO_DA_PERGUNTA = {"P1": 1, "P2": 2, "P3": 3, "P4": 4, "P5": 5, "P6": 6, "P7": 6}


def validar(conn: sqlite3.Connection, sid: int, rid: int) -> list[str]:
    """Checa os mínimos. Devolve a lista de pendências em linguagem de gente."""
    faltas: list[str] = []
    regras = {r["codigo"]: r for r in conn.execute(
        "SELECT codigo, min_escolhas, max_escolhas, texto_obrigatorio, texto_min_chars,"
        " texto_label FROM survey_question WHERE survey_id = ?", (sid,))}

    frotas = [r[0] for r in conn.execute(
        "SELECT COALESCE(survey_frota_id, 0) FROM survey_answer_frota"
        " WHERE response_id = ? ORDER BY posicao", (rid,))]
    minimo_p1 = regras.get("P1", {"min_escolhas": 5})["min_escolhas"]
    if len(frotas) < minimo_p1:
        faltas.append(f"Passo 1: escolher pelo menos {minimo_p1} frotas"
                      f" (você marcou {len(frotas)})")

    for codigo in ("P2", "P3", "P4", "P5", "P6", "P7"):
        regra = regras.get(codigo)
        if regra is None:
            continue
        escolhas = conn.execute(
            "SELECT COUNT(*) FROM survey_answer WHERE response_id = ? AND"
            " question_code = ? AND option_id IS NOT NULL", (rid, codigo)).fetchone()[0]
        passo = PASSO_DA_PERGUNTA.get(codigo, "")
        if escolhas < regra["min_escolhas"]:
            faltas.append(f"Passo {passo}: escolher pelo menos"
                          f" {regra['min_escolhas']} opções (você marcou {escolhas})")
        if regra["texto_obrigatorio"]:
            linha = conn.execute(
                "SELECT texto_livre FROM survey_answer WHERE response_id = ? AND"
                " question_code = ? AND texto_livre IS NOT NULL", (rid, codigo)).fetchone()
            texto = (linha[0] if linha else "") or ""
            if len(texto.strip()) < regra["texto_min_chars"]:
                faltas.append(f"Passo {passo}: escrever \"{regra['texto_label']}\""
                              f" com pelo menos {regra['texto_min_chars']} caracteres"
                              f" (você escreveu {len(texto.strip())})")
    return faltas


def adesao(conn: sqlite3.Connection, company_id: int,
           pessoas: list[dict[str, Any]]) -> dict[str, Any]:
    """Painel de pendentes. As pessoas vêm do backend (people_records),
    já deduplicadas por person_key — 27 de 64 têm cadastro repetido."""
    pesquisa = _pesquisa_aberta(conn, company_id)
    if pesquisa is None:
        return {"disponivel": False}
    sid = pesquisa["id"]
    respostas = {r["person_key"]: r for r in conn.execute(
        "SELECT person_key, unidade, finalizado_em, atualizado_em FROM survey_response"
        " WHERE survey_id = ?", (sid,))}
    por_unidade: dict[str, dict[str, Any]] = {}
    for pessoa in pessoas:
        unidade = (pessoa.get("unidade") or "SEM UNIDADE").upper()
        bloco = por_unidade.setdefault(unidade, {"total": 0, "enviados": 0,
                                                 "emAndamento": 0, "pendentes": []})
        bloco["total"] += 1
        resposta = respostas.get(pessoa.get("person_key"))
        if resposta and resposta["finalizado_em"]:
            bloco["enviados"] += 1
        elif resposta:
            bloco["emAndamento"] += 1
            bloco["pendentes"].append(pessoa.get("person_name", ""))
        else:
            bloco["pendentes"].append(pessoa.get("person_name", ""))
    for bloco in por_unidade.values():
        bloco["percentual"] = round(bloco["enviados"] / bloco["total"] * 100, 1) \
            if bloco["total"] else 0.0
    return {"disponivel": True, "status": pesquisa["status"], "unidades": por_unidade}


def respostas(conn: sqlite3.Connection, company_id: int,
              unidades_vis: list[str] | None = None) -> dict[str, Any]:
    """Respostas pessoa a pessoa e consolidado das opcoes marcadas.

    unidades_vis None libera a empresa inteira (Diretor/Administrador); uma
    lista restringe (Gerente ve a propria unidade). O peso e o mesmo do
    relatorio em Excel -- (max_escolhas + 1) - posicao -- para que a tela e o
    arquivo nunca divirjam: duas contas diferentes para o mesmo numero viram
    discussao de planilha na reuniao.
    """
    pesq = _pesquisa_aberta(conn, company_id)
    if pesq is None:
        return {"disponivel": False}
    sid = pesq["id"]

    perguntas = [dict(r) for r in conn.execute(
        "SELECT codigo, titulo, tipo, max_escolhas, texto_label, ordem"
        "  FROM survey_question WHERE survey_id = ? ORDER BY ordem", (sid,))]
    maximos = {p["codigo"]: (p["max_escolhas"] or 10) for p in perguntas}

    filtro = ""
    args: list[Any] = [sid]
    if unidades_vis is not None:
        if not unidades_vis:
            return {"disponivel": True, "pessoas": [], "consolidado": {},
                    "perguntas": perguntas, "respondentes": {}}
        filtro = " AND unidade IN (%s)" % ",".join("?" * len(unidades_vis))
        args.extend(unidades_vis)

    linhas = list(conn.execute(
        "SELECT id, person_key, person_name, unidade, papel, finalizado_em,"
        "       atualizado_em FROM survey_response"
        " WHERE survey_id = ?" + filtro +
        " ORDER BY unidade, person_name", tuple(args)))
    ids = [r["id"] for r in linhas]
    if not ids:
        return {"disponivel": True, "pessoas": [], "consolidado": {},
                "perguntas": perguntas, "respondentes": {},
                "titulo": pesq["titulo"], "status": pesq["status"]}
    marca = ",".join("?" * len(ids))

    # Frotas marcadas, na ordem em que a pessoa priorizou.
    frotas_por_resp: dict[int, list[dict[str, Any]]] = {}
    for r in conn.execute(
            "SELECT a.response_id, a.posicao, a.frota_texto, f.frota, f.linha,"
            "       f.receita_ref, f.cobertura_ref, f.origem_lista"
            "  FROM survey_answer_frota a"
            "  LEFT JOIN survey_frota f ON f.id = a.survey_frota_id"
            " WHERE a.response_id IN (%s) ORDER BY a.response_id, a.posicao" % marca,
            tuple(ids)):
        frotas_por_resp.setdefault(r["response_id"], []).append({
            "posicao": r["posicao"],
            "nome": r["frota"] or (r["frota_texto"] or "(fora da lista)"),
            "linha": r["linha"] or "",
            "foraDaLista": r["frota"] is None,
            "receita": r["receita_ref"],
            "cobertura": r["cobertura_ref"],
            "herdada": (r["origem_lista"] or "").lower().startswith("herd"),
        })

    # Opcoes marcadas e textos livres.
    opcoes_por_resp: dict[int, dict[str, list[dict[str, Any]]]] = {}
    textos_por_resp: dict[int, dict[str, str]] = {}
    for r in conn.execute(
            "SELECT a.response_id, a.question_code, a.posicao, a.texto_livre,"
            "       o.label, o.grupo"
            "  FROM survey_answer a"
            "  LEFT JOIN survey_option o ON o.id = a.option_id"
            " WHERE a.response_id IN (%s)"
            " ORDER BY a.response_id, a.question_code, a.posicao" % marca,
            tuple(ids)):
        codigo = (r["question_code"] or "").upper()
        if r["label"]:
            opcoes_por_resp.setdefault(r["response_id"], {}) \
                .setdefault(codigo, []).append(
                    {"label": r["label"], "grupo": r["grupo"] or "",
                     "posicao": r["posicao"]})
        if r["texto_livre"]:
            textos_por_resp.setdefault(r["response_id"], {})[codigo] = r["texto_livre"]

    pessoas = []
    respondentes: dict[str, dict[str, int]] = {}
    for r in linhas:
        unidade = (r["unidade"] or "SEM UNIDADE").upper()
        bloco = respondentes.setdefault(unidade, {"enviaram": 0, "pelaMetade": 0})
        if r["finalizado_em"]:
            bloco["enviaram"] += 1
        else:
            bloco["pelaMetade"] += 1
        pessoas.append({
            "nome": r["person_name"] or r["person_key"],
            "unidade": unidade,
            "papel": r["papel"] or "",
            "enviado": bool(r["finalizado_em"]),
            "quando": (r["finalizado_em"] or r["atualizado_em"] or "")[:16].replace("T", " "),
            "frotas": frotas_por_resp.get(r["id"], []),
            "opcoes": opcoes_por_resp.get(r["id"], {}),
            "textos": textos_por_resp.get(r["id"], {}),
        })

    # ---- consolidado ----
    # Conta so quem ENVIOU. Resposta pela metade ainda muda de ordem, e entrar
    # no ranking com ela distorce o topo justamente onde a ordem pesa mais.
    def _novo() -> dict[str, Any]:
        return {"peso": 0, "citacoes": 0, "primeiros": 0}

    enviados = [p for p in pessoas if p["enviado"]]
    cons_frotas: dict[str, dict[str, dict[str, Any]]] = {}
    peso_p1 = maximos.get("P1", 10) + 1
    for p in enviados:
        for un in (p["unidade"], "TOTAL"):
            alvo = cons_frotas.setdefault(un, {})
            for f in p["frotas"]:
                d = alvo.setdefault(f["nome"], _novo())
                d["peso"] += max(0, peso_p1 - (f["posicao"] or peso_p1))
                d["citacoes"] += 1
                d["primeiros"] += 1 if f["posicao"] == 1 else 0
                d["linha"] = f["linha"]
                d["receita"] = f["receita"]
                d["cobertura"] = f["cobertura"]
                d["herdada"] = f["herdada"]

    cons_opcoes: dict[str, dict[str, dict[str, dict[str, Any]]]] = {}
    for p in enviados:
        for codigo, itens in p["opcoes"].items():
            peso_max = maximos.get(codigo, 10) + 1
            for un in (p["unidade"], "TOTAL"):
                alvo = cons_opcoes.setdefault(codigo, {}).setdefault(un, {})
                for item in itens:
                    d = alvo.setdefault(item["label"], _novo())
                    d["peso"] += max(0, peso_max - (item["posicao"] or peso_max))
                    d["citacoes"] += 1
                    d["primeiros"] += 1 if item["posicao"] == 1 else 0
                    d["grupo"] = item["grupo"]

    def _ordenar(mapa: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        saida = []
        for rotulo, d in mapa.items():
            linha = dict(d)
            linha["label"] = rotulo
            saida.append(linha)
        saida.sort(key=lambda x: (-x["peso"], -x["citacoes"], x["label"]))
        return saida

    consolidado = {
        "frotas": {un: _ordenar(m) for un, m in cons_frotas.items()},
        "opcoes": {cod: {un: _ordenar(m) for un, m in por_un.items()}
                   for cod, por_un in cons_opcoes.items()},
    }
    return {
        "disponivel": True,
        "titulo": pesq["titulo"],
        "status": pesq["status"],
        "fechaEm": pesq["fecha_em"],
        "perguntas": perguntas,
        "pessoas": pessoas,
        "respondentes": respondentes,
        "baseConsolidado": len(enviados),
        "consolidado": consolidado,
    }


# ------------------------------------------------------------------ rota ---
def rota(conn: sqlite3.Connection, ctx: dict[str, Any], metodo: str, path: str,
         dados: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    try:
        if metodo == "GET" and path == "/api/crm/pesquisa/estado":
            escolhida = conteudo.chave_unidade((dados or {}).get("unidade"))
            if escolhida and ctx.get("pode_administrar"):
                ctx = dict(ctx, unidade=escolhida)
            return 200, estado(conn, ctx)
        if metodo == "POST" and path == "/api/crm/pesquisa/rascunho":
            return salvar(conn, ctx, dados, finalizar=False)
        if metodo == "POST" and path == "/api/crm/pesquisa/enviar":
            return salvar(conn, ctx, dados, finalizar=True)
    except sqlite3.Error as erro:
        print(f"[pesquisa] {erro}", flush=True)
        return 500, {"error": "Não consegui gravar. Tente de novo."}
    return 404, {"error": "Rota não encontrada."}
