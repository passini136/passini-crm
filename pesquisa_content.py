# -*- coding: utf-8 -*-
"""Conteúdo da Pesquisa de Prioridades 2027.

Separado do motor (pesquisa.py) de propósito: mudar o texto de uma pergunta,
incluir um tipo de peça ou corrigir um rótulo é editar ESTE arquivo e reiniciar
o serviço. O motor não precisa ser tocado.

As opções da P2 não são texto livre: cada uma aponta para o cadastro do Alfa
(item_group / item_type / item_subgroup). É isso que faz a resposta do vendedor
virar filtro direto no estoque, sem de-para manual depois.
"""

PESQUISA_CODIGO = "prioridades-2027"
PESQUISA_TITULO = "Pesquisa de Prioridades 2027"
PESQUISA_PERIODO = "2027"

# ---------------------------------------------------------------- perguntas ---
# tela: as duas abertas dividem a última tela; P2 tem duas etapas na mesma tela.
PERGUNTAS = [
    {
        "codigo": "P1", "tela": 1, "tipo": "rank",
        "titulo": "Quais são as 10 frotas que não podem faltar peça na sua unidade?",
        "ajuda": "Coloque em ordem: a nº 1 é a que mais dói perder venda. "
                 "Frota é marca e modelo, sem distinção de ano. Escolha de 5 a 10.",
        "min_escolhas": 5, "max_escolhas": 10,
        "texto_label": "", "texto_obrigatorio": 0, "texto_min_chars": 0,
    },
    {
        "codigo": "P2", "tela": 2, "tipo": "rank_aberto",
        "titulo": "Quais tipos de peça não podemos dizer que não temos?",
        "ajuda": "Clique para incluir. A ordem conta: a 1ª é a que mais faz falta. "
                 "Pode marcar até as 25, mas comece pelas que realmente não podem faltar.",
        "min_escolhas": 5, "max_escolhas": 25,
        "texto_label": "Sugestão ou observação sobre o mix, em geral ou de alguma frota",
        "texto_obrigatorio": 0, "texto_min_chars": 0,
    },
    {
        "codigo": "P3", "tela": 3, "tipo": "rank_aberto",
        "titulo": "O que a sua unidade pode fazer diferente em 2027 para vender mais?",
        "ajuda": "Escolha 5 e coloque em ordem de prioridade.",
        "min_escolhas": 5, "max_escolhas": 5,
        "texto_label": "A ação mais importante para a sua unidade que não está na lista",
        "texto_obrigatorio": 0, "texto_min_chars": 0,
    },
    {
        "codigo": "P4", "tela": 4, "tipo": "rank_aberto",
        "titulo": "O que VOCÊ vai fazer em 2027 que não fez em 2026?",
        "ajuda": "Pense na sua rotina. Escolha 3 e coloque em ordem.",
        "min_escolhas": 3, "max_escolhas": 3,
        "texto_label": "Escreva em uma frase o seu compromisso nº 1 para 2027",
        "texto_obrigatorio": 1, "texto_min_chars": 30,
    },
    {
        "codigo": "P5", "tela": 5, "tipo": "rank_aberto",
        "titulo": "O que você precisa aprender ou dominar melhor em 2027?",
        "ajuda": "Escolha 3 e coloque em ordem.",
        "min_escolhas": 3, "max_escolhas": 3,
        "texto_label": "Onde você mais sente falta de apoio da empresa para isso",
        "texto_obrigatorio": 0, "texto_min_chars": 0,
    },
    {
        "codigo": "P6", "tela": 6, "tipo": "aberta",
        "titulo": "O que o Marketing pode fazer para te ajudar a vender mais?",
        "ajuda": "Diga uma ação concreta: o que fazer, para quem e onde. Coisas que "
                 "costumam faltar: material para mostrar ao cliente, divulgação para a "
                 "oficina, anúncio de peça parada, oferta para quem já comprou.",
        "min_escolhas": 1, "max_escolhas": 1,
        "texto_label": "Escreva aqui a sua sugestão para o Marketing",
        "texto_obrigatorio": 1, "texto_min_chars": 80,
    },
    {
        "codigo": "P7", "tela": 6, "tipo": "aberta",
        "titulo": "Que promoção funcionaria melhor na sua unidade?",
        "ajuda": "Em 2027 a promoção é do Comercial de cada unidade, e promover é mais "
                 "do que baixar preço: pode ser dar destaque a uma linha ou marca que "
                 "gira bem aqui, ou abrir espaço para uma que ainda não vendemos e tem "
                 "potencial. Diga o que promover, para quem, e por que funciona aqui. "
                 "Exemplos: combo das peças do mesmo serviço, marca em destaque na "
                 "semana, linha que o cliente nem sabe que temos, kit de manutenção, "
                 "item da semana com preço fechado, condição especial para oficina "
                 "cadastrada.",
        "min_escolhas": 0, "max_escolhas": 3,
        "texto_label": "Escreva aqui a promoção que você propõe",
        "texto_obrigatorio": 1, "texto_min_chars": 80,
    },
]

# ------------------------------------------------- P2: tipos de peça (Alfa) ---
# (codigo, rótulo na tela, grupo, universal, principal, só_pesada,
#  [(item_group, item_type, item_subgroup)])
# item_group vazio = qualquer grupo; item_subgroup vazio = qualquer subgrupo.
# ATENÇÃO: item_type sozinho NÃO identifica a peça. ROLAMENTO existe em
# SUSPENSAO (roda), TRANSMISSAO (câmbio) e MOTOR EXT. (correia); CILINDRO em
# FREIO e EMBREAGEM; JUNTA em TRANSMISSAO é homocinética. A chave é o par
# grupo + tipo. O subgrupo só é confiável nas quatro bombas.
TIPOS_PECA = [
    # (codigo, rótulo na tela, grupo, universal, principal, só_pesada,
    #  [(item_group, item_type, item_subgroup)])
    # 25 tipos, escolhidos por participação no faturamento, SEM químicos (óleo,
    # aditivo, fluido e graxa saíram a pedido do Felipe: giram sozinhos e
    # roubariam as primeiras posições de um ranking que é sobre peça).
    # item_group vazio = qualquer grupo; item_subgroup vazio = qualquer subgrupo.
    # ATENÇÃO: item_type sozinho NÃO identifica a peça. ROLAMENTO existe em
    # SUSPENSAO (roda), TRANSMISSAO (câmbio) e MOTOR EXT. (correia); CILINDRO em
    # FREIO e EMBREAGEM; JUNTA em TRANSMISSAO é homocinética. A chave é o par
    # grupo + tipo. O subgrupo só é confiável nas bombas.
    ("AMORTECEDOR", "Amortecedor", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "AMORTECEDOR", "")]),
    ("SETOR_DIRECAO", "Setor / caixa de direção", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "SETOR", "")]),
    ("ROLAMENTO_RODA", "Rolamento de roda", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "ROLAMENTO", "")]),
    ("COXIM_AMORT", "Coxim de amortecedor", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "COXIM", "")]),
    ("BALANCA", "Balança / bandeja", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "BALANCA", "")]),
    ("PIVO", "Pivô", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "PIVO", "")]),
    ("PONTEIRA", "Ponteira de direção", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "PONTEIRA", "")]),
    ("CUBO_RODA", "Cubo de roda", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "CUBO", "")]),
    ("KIT_BATENTE", "Kit batente e coifa", "Suspensão e direção", 0, 1, 0,
     [("SUSPENSAO", "KITS BATENTE", "")]),

    ("DISCO_FREIO", "Disco de freio", "Freios", 0, 1, 0,
     [("FREIO", "DISCO", "")]),
    ("PASTILHA", "Pastilha de freio", "Freios", 0, 1, 0,
     [("FREIO", "PASTILHA", "")]),
    ("TAMBOR", "Tambor de freio", "Freios", 0, 1, 0,
     [("FREIO", "TAMBOR", "")]),
    ("CILINDRO_FREIO", "Cilindro de freio", "Freios", 0, 1, 0,
     [("FREIO", "CILINDRO", "")]),
    ("LONA", "Lona e sapata", "Freios", 0, 1, 0,
     [("FREIO", "LONA", "")]),

    ("FILTROS", "Filtros", "Motor e ignição", 0, 1, 0,
     [("MOTOR", "FILTRO", "")]),
    ("VELA", "Vela de ignição", "Motor e ignição", 0, 1, 0,
     [("ELETRICA", "VELA", "")]),
    ("CORREIA_TENSOR", "Correia e tensor", "Motor e ignição", 0, 1, 0,
     [("MOTOR EXT.", "CORREIA", ""), ("MOTOR EXT.", "ROLAMENTO", "")]),
    ("KIT_CORREIA", "Kit de correia dentada", "Motor e ignição", 0, 1, 0,
     [("MOTOR EXT.", "KITS CORREIA", "")]),
    ("CABO_VELA", "Cabo de vela", "Motor e ignição", 0, 1, 0,
     [("ELETRICA", "CABO", "")]),
    ("COXIM_MOTOR", "Coxim de motor e câmbio", "Motor e ignição", 0, 1, 0,
     [("MOTOR EXT.", "COXIM", "")]),
    ("BOMBA_AGUA", "Bomba d'água", "Motor e ignição", 0, 1, 0,
     [("", "BOMBA", "BOMBA AGUA")]),

    ("KIT_EMBREAGEM", "Kit de embreagem", "Transmissão", 0, 1, 0,
     [("TRANSMISSAO", "KITS EMBREAGEM", "")]),
    ("HOMOCINETICA", "Junta homocinética", "Transmissão", 0, 1, 0,
     [("TRANSMISSAO", "JUNTA", "")]),
    ("CILINDRO_EMBR", "Cilindro e atuador de embreagem", "Transmissão", 0, 1, 0,
     [("EMBREAGEM", "CILINDRO", ""), ("EMBREAGEM", "ATUADOR", "")]),
    ("COROA_PINHAO", "Coroa e pinhão", "Transmissão", 0, 1, 0,
     [("TRANSMISSAO", "COROA", "")]),
]

# ------------------------------------------------------------ P3, P4, P5, P6 ---
OPCOES_P3 = [
    "Ampliar o estoque local das frotas que mais giram na região",
    "Reduzir ruptura dos itens de maior giro (F1/F2) da unidade",
    "Ampliar o mix de linha pesada",
    "Ampliar o mix de linha leve/média de maior giro",
    "Melhorar prazo e horário de entrega",
    "Criar ou ampliar rota para cidade vizinha",
    "Televendas ativo para clientes que pararam de comprar",
    "Prospectar novos clientes (oficinas, centros automotivos, autopeças)",
    "Promoções semanais próprias da unidade, com itens que giram aqui",
    "Preço mais competitivo nos itens de maior concorrência local",
    "Reforçar a equipe de vendas (externo ou interno)",
    "Melhorar a agilidade e o conhecimento técnico do balcão",
    "Treinamento de produto e aplicação para a equipe",
    "Ampliar limite de crédito e agilizar a liberação",
    "Vender conjunto/kit de reparo em vez de peça avulsa",
    "Divulgação local e presença digital da unidade",
    "Reduzir devolução e troca por peça errada",
]

OPCOES_P4 = [
    "Fazer o TOP 5 do dia, todos os dias, no CRM",
    "Cumprir o mínimo de ligações — 3 por dia e 60 no mês",
    "Responder orçamento em até 10 minutos",
    "Contatar 100% da minha carteira todo mês",
    "Recuperar clientes que pararam de comprar",
    "Prospectar clientes novos todo mês",
    "Oferecer o conjunto completo de reparo, não a peça avulsa",
    "Oferecer linhas que hoje eu não vendo para o meu cliente",
    "Registrar no CRM toda falta e solicitação de compra",
    "Fazer pós-venda: confirmar se a peça serviu e se a entrega foi ok",
    "Defender margem — segurar desconto na negociação",
    "Estudar aplicação e catálogo antes de atender",
    "Planejar o roteiro da semana na sexta anterior",
    "Acompanhar o pedido até a entrega",
]

OPCOES_P5 = [
    "Linha pesada — aplicação e nomenclatura",
    "Catálogo e identificação de aplicação",
    "Conjuntos de reparo — o que acompanha cada serviço",
    "Negociação, desconto e formação de preço",
    "Uso completo do CRM",
    "Produtos de maior valor agregado (direção, injeção, elétrica)",
    "Abordagem por telefone e WhatsApp",
    "Organização do tempo e do roteiro",
    "Nossos fornecedores, marcas e equivalências",
    "Lubrificantes e aditivos — especificação correta",
    "Prospecção e abertura de cliente novo",
    "Perfil do cliente — oficina, autopeça, frota e reparador",
    "Consulta de estoque, preço e disponibilidade",
    "Pós-venda, devolução e garantia",
]

# Etiqueta de um clique da P6. Não substitui o texto: só classifica o que a
# pessoa escreveu, para consolidar 80 respostas sem ler tudo à mão.
ETIQUETAS_P6 = [
    "Oficina e reparador",
    "Autopeça revendedora",
    "Consumidor final (balcão)",
    "Frota e transportadora",
    "Toda a região",
]

# ----------------------------------------------------------------- frotas ---
# A lista de frotas de cada unidade vem do módulo Frotas do Radar, pelo CSV
# exports/frotas_pesquisa_2027.csv (50 por unidade, por receita de 12 meses).
# Aqui ficam só as REGRAS aplicadas sobre esse CSV.

# Mesma máquina escrita de dois jeitos no catálogo da Fraga: apareceria como
# duas opções idênticas na tela. NÃO unificar VOLKSWAGEN 16.210 CO com
# VOLKSWAGEN 16-210 (CO é cabine sobre motor, outra aplicação), nem mexer em
# FORD F-14000, que é um caminhão que existe e não erro de digitação.
GRAFIA_UNIFICADA = {
    "FORD F 1000": "FORD F-1000",
    "FORD F 4000": "FORD F-4000",
    "FORD F 12000": "FORD F-12000",
    "FORD F 14000": "FORD F-14000",
}

# Unidade sem base estatística própria herda a lista de outra. A Zona Norte é
# nova: a frota líder dela vendeu R$ 22 mil contra R$ 531 mil da Zona Sul, 24
# vezes menos. Um ranking sobre 433 peças não sustenta decisão de estoque.
# A consolidação precisa saber que a lista é emprestada — daí origem_lista.
LISTA_HERDADA = {"ZONANORTE": "ZONASUL"}

# Frotas que a unidade herdeira vende e a unidade de origem não tem na lista.
# Entram ao fim da lista herdada.
FROTAS_LOCAIS = {
    "ZONANORTE": [
        "MERCEDES BENZ SPRINTER VAN",
        "MERCEDES BENZ SPRINTER FURGÃO",
        "MERCEDES BENZ SPRINTER CHASSI",
        "FORD CARGO",
        "VOLKSWAGEN WORKER",
        "CHEVROLET BLAZER",
        "FORD RANGER",
        "CHEVROLET SONIC",
        "JEEP RENEGADE",
    ],
}

# Quem não entra na conta da pesquisa, mesmo cadastrado como vendedor ou
# gerente (decisão do Felipe em 04/12/2026). A chave é a person_key, como o
# backend a calcula — o nome em maiúsculas, sem o sufixo entre parênteses.
# Desativar a CONTA DE ACESSO não tira ninguém daqui: a lista de quem deve
# responder sai do cadastro de pessoas, e lá o Matheus continua ativo em DOIS
# registros, um grafado "RODINEI" e outro "RODRINEI" (o mesmo nome escrito de
# dois jeitos vira duas pessoas em tudo que agrupa por nome). Por isso as duas
# chaves ficam aqui até o cadastro de pessoas ser corrigido.
FORA_DA_PESQUISA = {
    "GLADIR ROHR",
    "MATHEUS RODINEI FLORES PEREIRA",
    "MATHEUS RODRINEI FLORES PEREIRA",
}


# Chave de unidade. O CRM e o Radar escrevem o nome da unidade de jeitos
# diferentes: o CRM normaliza Porto Alegre como "ZONA SUL" e "ZONA NORTE", com
# espaço, e guarda prefixo numérico em alguns cadastros ("04 PORTO ALEGRE"); o
# Radar usa "ZONASUL" e "ZONANORTE". Sem reduzir os dois lados à mesma chave, a
# consulta de frotas por unidade devolve zero e a tela aparece vazia, sem erro
# nenhum — foi o que aconteceu na abertura da pesquisa em 01/12/2026.
UNIDADE_CANONICA = {
    "MATRIZ": "MATRIZ",
    "MATRIZSAOLEOPOLDO": "MATRIZ",
    "SAOLEOPOLDO": "MATRIZ",
    "LAJEADO": "LAJEADO",
    "PELOTAS": "PELOTAS",
    "PORTOALEGRE": "ZONASUL",
    "POA": "ZONASUL",
    "ZONASUL": "ZONASUL",
    "POAZONASUL": "ZONASUL",
    "ZONANORTE": "ZONANORTE",
    "POAZONANORTE": "ZONANORTE",
    "XANGRILA": "XANGRILA",
}


def chave_unidade(valor) -> str:
    """Reduz qualquer grafia de unidade à chave usada pela pesquisa."""
    import re
    import unicodedata
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = texto.encode("ascii", "ignore").decode("ascii").upper()
    texto = re.sub(r"[^A-Z0-9 ]", " ", texto)
    texto = re.sub(r"\bPASSINI\b", " ", texto)
    texto = re.sub(r"^\s*\d{1,2}\s+", "", texto.strip())
    compacto = re.sub(r"\s+", "", texto)
    return UNIDADE_CANONICA.get(compacto, compacto)


# Cota por linha. Sem isso a lista é só por receita, e na Matriz os 50 primeiros
# lugares são todos caminhão: o vendedor que atende carro lá busca ONIX e não
# acha, porque o Onix da Matriz fica abaixo do 50º em receita. Leve e pesada
# deixam de disputar a mesma vaga — cada uma tem a sua.
COTA_POR_LINHA = {"L": 45, "MP": 25}


# Classificação de linha. Decide quais tipos de peça aparecem no ajuste da P2:
# frota L esconde os tipos marcados só_pesada; M e P mostram.
# M = VUC, caminhão leve e van de carga. P = médio e pesado de verdade.
FROTAS_PESADAS = {
    "FORD CARGO",
    "VOLKSWAGEN WORKER",
    "VOLKSWAGEN CONSTELLATION",
    "IVECO EUROCARGO",
    "MERCEDES BENZ ATEGO",
}
FROTAS_MEDIAS = {
    "VOLKSWAGEN DELIVERY",
    "MERCEDES BENZ ACCELO",
    "MERCEDES BENZ SPRINTER CHASSI",
    "MERCEDES BENZ SPRINTER VAN",
    "MERCEDES BENZ SPRINTER FURGÃO",
    "FORD F-1000",
    "FORD F-4000",
    "FORD F-12000",
    "FORD F-14000",
}

# Prefixo numérico da VW = tonelada. 8-120 e 15-170 são VUC; 16-xxx para cima
# é pesado. Mercedes: os dois primeiros dígitos do número de quatro também são
# a tonelada — 1313 e 1316 são médios, 1513 para cima é pesado.
VW_PREFIXO_MEDIO = {"8", "9", "10", "11", "13", "15"}
MB_TONELADA_MEDIA = {"10", "11", "12", "13", "14"}


def classificar_linha(frota: str) -> str:
    """Devolve 'L', 'M' ou 'P' para a frota, pelo nome como vem do Radar."""
    import re
    nome = (frota or "").strip().upper()
    if nome in FROTAS_PESADAS:
        return "P"
    if nome in FROTAS_MEDIAS:
        return "M"
    casa = re.match(r"^VOLKSWAGEN (\d{1,2})[-.](\d{3})", nome)
    if casa:
        return "M" if casa.group(1) in VW_PREFIXO_MEDIO else "P"
    casa = re.match(r"^MERCEDES BENZ L?K? ?(\d{2})(\d{2})\b", nome)
    if casa:
        return "M" if casa.group(1) in MB_TONELADA_MEDIA else "P"
    return "L"


def normalizar_frota(frota: str) -> str:
    """Aplica o de-para de grafia. Use antes de gravar ou comparar."""
    nome = " ".join((frota or "").strip().upper().split())
    return GRAFIA_UNIFICADA.get(nome, nome)
