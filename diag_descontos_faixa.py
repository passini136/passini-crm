# -*- coding: utf-8 -*-
"""Distribuicao do faturamento por FAIXA DE DESCONTO, por unidade e por mes.
SOMENTE LEITURA no banco do CRM. Gerado em 26/11/2026.

Rodar no servidor:
  cd /srv/passini/apps/crm-comercial && /srv/passini/venv/crm/bin/python diag_descontos_faixa.py 6

O argumento (6) e a quantidade de competencias mais recentes a analisar.
Regra do desconto: % = Desconto / (Bruto + Desconto), porque no relatorio 030
a coluna Bruto JA vem com o desconto aplicado.
"""
import os, sys, glob, json, sqlite3, collections

N_MESES = int(sys.argv[1]) if len(sys.argv) > 1 else 6
ROOT = os.path.dirname(os.path.abspath(__file__))

cands = []
if os.environ.get("PASSINI_CRM_DATA"):
    cands.append(os.path.join(os.environ["PASSINI_CRM_DATA"], "passini_dashboard.db"))
cands += ["/srv/passini/data/crm/passini_dashboard.db",
          os.path.join(ROOT, "runtime_data", "passini_dashboard.db"),
          "/tmp/PassiniDashboardV2/passini_dashboard.db"]
cands += sorted(glob.glob("/srv/passini/data/**/passini_dashboard.db", recursive=True))
DB = next((p for p in cands if os.path.exists(p) and os.path.getsize(p) > 100000), None)
if not DB:
    print("NAO ENCONTREI o banco do CRM. Procurei em:")
    for p in cands:
        print("  ", p)
    sys.exit(1)
print("banco:", DB, round(os.path.getsize(DB) / 1e6, 1), "MB")

con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)

BANDS = [(0, 5, "0-5%"), (6, 10, "6-10%"), (11, 15, "11-15%"), (16, 17, "16-17%"),
         (18, 19, "18-19%"), (20, 21, "20-21%"), (22, 26, "22-26%"), (27, 28, "27-28%"),
         (29, 30, "29-30%"), (31, 34, "31-34%"), (35, 999, "35%+")]
LAB = [b[2] for b in BANDS]


def faixa(p):
    r = int(round(p))
    if r < 0:
        r = 0
    for lo, hi, l in BANDS:
        if lo <= r <= hi:
            return l
    return LAB[-1]


MAPA = {
    'ADRIANO ROSE ALVES (VENDAS)': 'XANGRILA',
    'ALESSANA DE AGUIAR ANDRIOLI (VENDAS)': 'MATRIZ',
    'ANA LUISA FUNCIONARIA': 'MATRIZ',
    'ANDREI BRAGA (VENDAS)': 'PELOTAS',
    'ANNA CAROLINA VIEIRA FALCAO TUCHTENHGEN (VENDAS)': 'PELOTAS',
    'AUGUSTO KRAUSS (VENDAS)': 'MATRIZ',
    'CARLOS RENAN LEAL DA SILVA FUNCIONARIO': 'MATRIZ',
    'CARLOS VANDERLEI RAASCH (VENDAS)': 'PELOTAS',
    'CEZAR DA ROCHA GASPARY JUNIOR (VENDAS)': 'LAJEADO',
    'CHRISTIAN NIADA MEDEIROS LIMA': 'XANGRILA',
    'CLEBER ALVES OLIVEIRA (VENDAS)': 'PORTOALEGRE',
    'CLEZIO DE OLIVEIRA PETER': 'PELOTAS',
    'CRISTIAN ROBERTO LEITES (VENDAS)': 'XANGRILA',
    'DANIELA DA COSTA (VENDAS)': 'XANGRILA',
    'DEMETRIOS MAICA ALMEIDA (VENDAS)': 'PORTOALEGRE',
    'DENER LEAL CHAGAS (VENDAS)': 'PELOTAS',
    'EDUARDO PINHEIRO DE MELO (VENDAS)': 'MATRIZ',
    'EDUARDO SILVA AZEVEDO (VENDAS)': 'PORTOALEGRE',
    'ELEANDRO DA SILVA (TELEVENDAS)': 'MATRIZ',
    'ELIANE SILVEIRA CUCCHI (TELEVENDAS)': 'MATRIZ',
    'ERIKA ROSSETTO SANTOS': 'PORTOALEGRE',
    'FABIANO DE SOUZA (VENDAS)': 'LAJEADO',
    'FILIPE DOS SANTOS (VENDAS)': 'PELOTAS',
    'GABRIEL MARCOS DRESCH (VENDAS)': 'LAJEADO',
    'GABRIEL ZARNOTT OLIVEIRA (VENDAS)': 'PELOTAS',
    'GABRIELY GROHE DOS SANTOS (VENDAS)': 'PORTOALEGRE',
    'GLADIR ROHR': 'MATRIZ',
    'IGOR NATANIEL WUNSCH (VENDAS)': 'LAJEADO',
    'JANDIRA MOLLER (TELEVENDAS)': 'MATRIZ',
    'JEAN LUCAS SILVA DE SOUZA (VENDAS)': 'PORTOALEGRE',
    'JEFERSON TERRES MEDEIROS (VENDAS)': 'MATRIZ',
    'JENIFER GIOVANELLA (VENDAS)': 'PORTOALEGRE',
    'JONATHAN BARCELLOS DE ALMADA': 'PORTOALEGRE',
    'JOSE CARLOS ROXO (VENDAS)': 'MATRIZ',
    'JOSE LUIS XAVIER RAMOS (GERENTE)': 'LAJEADO',
    'JOSE VALNEI DE VARGAS (VENDAS)': 'MATRIZ',
    'LAZARO DA SILVA DE OLIVEIRA (VENDAS)': 'PELOTAS',
    'LEANDRO LUIZ SANTOS DA SILVA (VENDAS)': 'PORTOALEGRE',
    'LEONARDO FRAGA SANTOS (VENDAS)': 'MATRIZ',
    'LEONEL RODRIGUES  (VENDAS)': 'MATRIZ',
    'MARCELO DA CRUZ SANTOS (VENDAS NAC)': 'MATRIZ',
    'MARCELO PASSINI': 'MATRIZ',
    'MARCELO ROSSNER (VENDAS)': 'LAJEADO',
    'MARCOS RODRIGO LIMA REIS (VENDAS)': 'LAJEADO',
    'MATEUS JOSE ZYTKOSKI (VENDAS)': 'MATRIZ',
    'MATHEUS FERNANDO DORNELES BARBOSA (VENDAS)': 'XANGRILA',
    'MATHEUS RODINEI FLORES PEREIRA (VENDAS DIG)': 'MATRIZ',
    'MATHEUS RODRINEI FLORES PEREIRA (VENDAS DIG)': 'MATRIZ',
    'MURILO BAUER TEIXEIRA (VENDAS)': 'XANGRILA',
    'NATHAN MARTINS PEGLOW (VENDAS)': 'PORTOALEGRE',
    'NICOLAS DA SILVA (VENDAS)': 'LAJEADO',
    'PATRICK HENRIQUE BALPARDA (TELEVEVENDAS)': 'MATRIZ',
    'PRISCILA ESTELEN WEISS MARQUES (VENDAS)': 'XANGRILA',
    'PRISCILA GONCALVES INACIO': 'PORTOALEGRE',
    'RENAN KIELING (TELEVENDAS)': 'MATRIZ',
    'RIAN DIAS DE SOUZA (VENDAS)': 'PELOTAS',
    'RONEI BORGES RIBEIRO (VENDAS)': 'PELOTAS',
    'RUAN MICHEL DE SOUZA (VENDAS)': 'LAJEADO',
    'TALES MAURI DOS SANTOS (VENDAS)': 'PORTOALEGRE',
    'THIAGO DOS SANTOS MARQUES (VENDAS)': 'PORTOALEGRE',
    'THIELLY HENRIQUES ROCHA (VENDAS)': 'PORTOALEGRE',
    'TIAGO RODRIGUES (VENDAS)': 'MATRIZ',
    'VICTOR HUGO PORTO HESSLER (VENDAS)': 'PELOTAS',
    'VINICIUS BANDEIRA RODRIGUES (VENDAS)': 'PORTOALEGRE',
    'VINICIUS DE MATTOS DOS SANTOS (VENDAS)': 'XANGRILA',
    'VLADIMIR DE LIMA': 'MATRIZ',
    'VLADIMIR LIMA': 'MATRIZ',
}

comps = [r[0] for r in con.execute(
    "select distinct competence from fact_sales_detail order by competence desc limit ?",
    (N_MESES,)).fetchall()][::-1]
print("competencias:", comps)

UO = ["GRUPO", "MATRIZ", "PELOTAS", "LAJEADO", "PORTOALEGRE", "XANGRILA", "SEM_MAPA"]
saida = {}
sem_mapa = collections.Counter()

for comp in comps:
    acc = collections.defaultdict(collections.Counter)
    tot = collections.Counter()
    dsc = collections.Counter()
    q = ("select seller_name, sum(gross_value), sum(discount_value) "
         "from fact_sales_detail where competence = ? and gross_value > 0 "
         "group by seller_name, cast(round(discount_value * 100.0 / "
         "nullif(gross_value + discount_value, 0)) as int)")
    for seller, g, d in con.execute(q, (comp,)).fetchall():
        g = float(g or 0)
        d = float(d or 0)
        if g <= 0:
            continue
        nome = (seller or "").strip().upper()
        u = MAPA.get(nome)
        if not u:
            u = "SEM_MAPA"
            sem_mapa[nome] += g
        f = faixa(d * 100.0 / (g + d) if (g + d) > 0 else 0.0)
        for k in (u, "GRUPO"):
            acc[k][f] += g
            tot[k] += g
            dsc[k] += d
    saida[comp] = {u: {"fat": tot[u], "desc": dsc[u], "faixas": dict(acc[u])} for u in acc}
    print("=" * 118)
    print("COMPETENCIA " + comp)
    print("UNIDADE".ljust(12) + "FATURAM.".rjust(11) + "DESC".rjust(7) + "".join(l.rjust(8) for l in LAB))
    for u in UO:
        if u not in acc:
            continue
        t = tot[u]
        dm = dsc[u] * 100.0 / (t + dsc[u]) if (t + dsc[u]) > 0 else 0.0
        linha = u.ljust(12) + "{:10.2f}M".format(t / 1e6) + "{:6.1f}%".format(dm)
        linha += "".join("{:6.1f}%".format(acc[u].get(l, 0.0) * 100.0 / t) for l in LAB)
        print(linha)

if sem_mapa:
    print("")
    print("VENDEDORES SEM UNIDADE NO MAPA (me diga a unidade de cada um):")
    for s, v in sem_mapa.most_common(40):
        print("   {:9.1f}k  {}".format(v / 1e3, s))

print("")
print("JSON>>" + json.dumps(saida, ensure_ascii=False))
