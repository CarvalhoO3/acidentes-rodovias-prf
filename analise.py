"""
Acidentes nas rodovias federais (dados abertos da PRF): onde, quando e por que
os acidentes matam mais, e o que priorizar em São Paulo.

O que faz:
1. Lê os arquivos anuais do Datatran (agrupados por ocorrência) da pasta dados/,
   confere cada um e guarda só as colunas usadas num banco SQLite
   (dados/acidentes.sqlite, recriado a cada execução).
2. Roda as consultas da pasta sql/ e salva cada resultado em resultados/.
3. Gera os gráficos em graficos/.
4. Escreve resultados/numeros.json, resultados/conclusoes.md e painel.html.

Como rodar:  python -I analise.py
"""
import html
import json
import sqlite3
import sys
import textwrap
import zipfile
from pathlib import Path
from string import Template

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

sys.stdout.reconfigure(encoding="utf-8")

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"
SQL = PASTA / "sql"
GRAFICOS = PASTA / "graficos"
RESULTADOS = PASTA / "resultados"
BANCO = DADOS / "acidentes.sqlite"

# 2023 a 2025 são anos completos; 2026 entra só como parcial (até o último mês publicado)
ANOS_COMPLETOS = [2023, 2024, 2025]
ANO_PARCIAL = 2026

# coluna no CSV -> coluna no banco. Latitude, longitude, delegacia e unidade
# operacional ficam de fora: não são usadas na análise.
COLUNAS = {
    "id": "id",
    "data_inversa": "data",
    "dia_semana": "dia_semana_texto",
    "horario": "horario",
    "uf": "uf",
    "br": "br",
    "km": "km",
    "municipio": "municipio",
    "causa_acidente": "causa",
    "tipo_acidente": "tipo",
    "classificacao_acidente": "classificacao",
    "fase_dia": "fase_dia",
    "condicao_metereologica": "condicao_tempo",
    "tipo_pista": "tipo_pista",
    "uso_solo": "uso_solo",
    "pessoas": "pessoas",
    "mortos": "mortos",
    "feridos_leves": "feridos_leves",
    "feridos_graves": "feridos_graves",
    "ilesos": "ilesos",
    "ignorados": "ignorados",
    "feridos": "feridos",
    "veiculos": "veiculos",
}
NUMERICAS = ["pessoas", "mortos", "feridos_leves", "feridos_graves", "ilesos",
             "ignorados", "feridos", "veiculos"]
# nome do dia escrito no arquivo -> número usado no banco (0 = domingo)
DIAS = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
        "sexta-feira", "sábado"]
DIAS_CURTOS = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"]
FAIXAS = ["0h a 3h", "3h a 6h", "6h a 9h", "9h a 12h", "12h a 15h", "15h a 18h",
          "18h a 21h", "21h a 24h"]
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()

# cores próprias deste projeto: asfalto, laranja de sinalização e o verde das placas
TINTA = "#1E2124"
GRAFITE = "#50555C"
LARANJA = "#C2410C"
CINZA = "#A3A7AE"
VERDE = "#0B6B3A"
GRADE = "#E6E2DA"

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#B0B6BE",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 12,
    "text.color": TINTA,
    "axes.labelcolor": GRAFITE,
    "xtick.color": GRAFITE,
    "ytick.color": GRAFITE,
})


# ---------- formatação no padrão brasileiro ----------

def br(valor, casas=1):
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def inteiro(valor):
    return br(int(valor), 0)


def quebrar(texto, largura=34):
    return "\n".join(textwrap.wrap(texto, largura))


def nome_trecho(linha):
    return f"BR-{int(linha['br'])}/{linha['uf']}, km {int(linha['km_inicio'])} a {int(linha['km_inicio']) + 10}"


def cidade(nome):
    """A base grava o município em maiúsculas e sem acento; aqui só ajusta a caixa."""
    pequenas = {"De", "Da", "Do", "Dos", "Das", "E"}
    return " ".join(p.lower() if p in pequenas else p for p in nome.title().split())


def mes_extenso(numero):
    return ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
            "setembro", "outubro", "novembro", "dezembro"][numero - 1]


# ---------- 1. dados ----------

def abrir_csv(ano):
    """Abre o CSV do ano dentro do zip publicado pela PRF (datatranAAAA.zip)."""
    compactado = DADOS / f"datatran{ano}.zip"
    if not compactado.exists():
        raise SystemExit(f"Não achei {compactado.name} em dados/. Veja a parte 'Como rodar' do README.")
    arquivo = zipfile.ZipFile(compactado)
    csvs = [n for n in arquivo.namelist() if n.lower().endswith(".csv")]
    return arquivo.open(csvs[0])


def ler_ano(ano):
    with abrir_csv(ano) as f:
        # os arquivos da PRF vêm em latin-1, separados por ";" e com vírgula decimal
        df = pd.read_csv(f, sep=";", encoding="latin1", dtype=str, keep_default_na=False,
                         usecols=list(COLUNAS))
    df = df.rename(columns=COLUNAS)
    for col in df.columns:
        df[col] = df[col].str.strip()
    return df


def preparar(df, ano):
    """Converte tipos e cria as colunas derivadas. Devolve o df e as contagens da conferência."""
    conf = {"linhas": len(df)}
    conf["id_repetido"] = int(df["id"].duplicated().sum())
    datas = pd.to_datetime(df["data"], format="%Y-%m-%d", errors="coerce")
    conf["data_invalida"] = int(datas.isna().sum())
    conf["fora_do_ano"] = int((datas.dt.year != ano).sum())
    df["ano"] = datas.dt.year
    df["mes"] = datas.dt.month
    # pandas: segunda = 0; aqui domingo = 0, como em DIAS
    df["dia_semana"] = (datas.dt.day_of_week + 1) % 7
    conf["dia_semana_diferente"] = int(
        (df["dia_semana_texto"].str.lower() != df["dia_semana"].map(dict(enumerate(DIAS)))).sum())
    df["hora"] = pd.to_numeric(df["horario"].str[:2], errors="coerce")
    conf["hora_invalida"] = int(df["hora"].isna().sum())
    df["km"] = pd.to_numeric(df["km"].str.replace(",", ".", regex=False), errors="coerce")
    conf["km_vazio"] = int(df["km"].isna().sum())
    df["br"] = pd.to_numeric(df["br"], errors="coerce")
    conf["br_vazia"] = int(df["br"].isna().sum())
    conf["br_zero"] = int((df["br"] == 0).sum())  # sem BR informada: fica fora dos trechos
    for col in NUMERICAS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    conf["numero_invalido"] = int(df[NUMERICAS].isna().any(axis=1).sum())
    conf["negativos"] = int((df[NUMERICAS] < 0).any(axis=1).sum())
    # coerência entre colunas
    conf["feridos_nao_soma"] = int((df["feridos"] != df["feridos_leves"] + df["feridos_graves"]).sum())
    soma_pessoas = df[["mortos", "feridos_leves", "feridos_graves", "ilesos", "ignorados"]].sum(axis=1)
    conf["pessoas_nao_soma"] = int((df["pessoas"] != soma_pessoas).sum())
    fatal = df["classificacao"] == "Com Vítimas Fatais"
    conf["fatal_sem_morto"] = int((fatal & (df["mortos"] == 0)).sum())
    conf["morto_sem_fatal"] = int((~fatal & (df["mortos"] > 0)).sum())
    conf["classificacao_vazia"] = int(df["classificacao"].isin(["", "NA"]).sum())
    df["parcial"] = int(ano == ANO_PARCIAL)
    return df.drop(columns=["dia_semana_texto", "horario"]), conf


def carregar_banco():
    BANCO.unlink(missing_ok=True)
    con = sqlite3.connect(BANCO)
    print("Conferência dos dados (um arquivo por ano)")
    conferencia = []
    for ano in ANOS_COMPLETOS + [ANO_PARCIAL]:
        df, c = preparar(ler_ano(ano), ano)
        conferencia.append({"ano": ano, **c})
        ultimo = df["data"].max()
        print(f"  {ano}{' (parcial)' if ano == ANO_PARCIAL else ''}: {inteiro(c['linhas'])} acidentes até {ultimo}; "
              f"{c['id_repetido']} ids repetidos, {c['data_invalida']} datas inválidas, "
              f"{c['fora_do_ano']} fora do ano, {c['dia_semana_diferente']} com dia da semana diferente da data, "
              f"{c['hora_invalida']} sem hora, {c['km_vazio']} sem km, {c['br_vazia']} sem BR, {c['br_zero']} com BR 0, "
              f"{c['numero_invalido']} com contagem inválida, {c['negativos']} com contagem negativa")
        print(f"        coerência: {c['feridos_nao_soma']} em que feridos != leves + graves; "
              f"{c['pessoas_nao_soma']} em que pessoas != mortos + feridos + ilesos + ignorados; "
              f"{c['fatal_sem_morto']} 'com vítimas fatais' sem morto; "
              f"{c['morto_sem_fatal']} com morto sem a classificação fatal "
              f"({c['classificacao_vazia']} com classificação vazia)")
        df.to_sql("acidentes", con, index=False, if_exists="append")
    RESULTADOS.mkdir(exist_ok=True)
    pd.DataFrame(conferencia).to_csv(RESULTADOS / "conferencia_dados.csv", index=False, encoding="utf-8-sig")
    con.execute("CREATE INDEX idx_ano ON acidentes (parcial, uf)")
    con.commit()
    return con


def rodar_consultas(con):
    RESULTADOS.mkdir(exist_ok=True)
    resultados = {}
    for arquivo in sorted(SQL.glob("*.sql")):
        df = pd.read_sql_query(arquivo.read_text(encoding="utf-8"), con)
        df.to_csv(RESULTADOS / f"{arquivo.stem}.csv", index=False, encoding="utf-8-sig")
        resultados[arquivo.stem] = df
        amostra = df[df["escopo"].isin(["BR", "SP"])] if "escopo" in df.columns else df.head(10)
        print(f"\n{arquivo.name} ({len(df)} linhas; mostrando Brasil e SP)\n"
              f"{amostra.head(40).to_string(index=False)}")
    return resultados


# ---------- 2. gráficos ----------

def salvar(fig, nome):
    fig.tight_layout()
    fig.savefig(GRAFICOS / nome, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def barras_horizontais(ax, nomes, valores, rotulos, cores, limite_x=None):
    ax.barh(range(len(valores)), valores, color=cores, height=0.66)
    ax.set_yticks(range(len(valores)))
    ax.set_yticklabels(nomes)
    ax.invert_yaxis()
    for y, (valor, rotulo) in enumerate(zip(valores, rotulos)):
        ax.text(valor, y, "  " + rotulo, va="center", fontsize=9.5,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
    ax.set_xlim(0, limite_x or max(valores) * 1.4)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0)


def grafico_tipos(tipos, media):
    """Mortes a cada 100 acidentes, por tipo de acidente (Brasil)."""
    df = tipos[(tipos["escopo"] == "BR") & (tipos["acidentes"] >= 300)]
    df = df.sort_values("mortos_por_100", ascending=False)
    fig, ax = plt.subplots(figsize=(10, 6.6))
    cores = [LARANJA if v >= media else CINZA for v in df["mortos_por_100"]]
    rotulos = [f"{br(t)}   ({inteiro(m)} mortes em {inteiro(a)} acidentes)"
               for t, m, a in zip(df["mortos_por_100"], df["mortos"], df["acidentes"])]
    barras_horizontais(ax, df["tipo"], df["mortos_por_100"], rotulos, cores,
                       limite_x=df["mortos_por_100"].max() * 1.75)
    ax.axvline(media, color=TINTA, linewidth=1, linestyle=(0, (3, 3)), zorder=0)
    ax.text(media, len(df) - 0.4, f" média geral {br(media)}", fontsize=9.5, va="top")
    ax.set_title("Mortes a cada 100 acidentes, por tipo de acidente\n"
                 "Rodovias federais, 2023 a 2025 (tipos com 300 acidentes ou mais)")
    salvar(fig, "tipos_mortos_por_100.png")


def grafico_causas(causas, media):
    """As 12 causas que mais mataram (total de mortes) com a taxa ao lado."""
    df = causas[causas["escopo"] == "BR"].sort_values("mortos", ascending=False).head(12)
    fig, ax = plt.subplots(figsize=(10, 7))
    cores = [LARANJA if v >= media else CINZA for v in df["mortos_por_100"]]
    rotulos = [f"{inteiro(m)} mortes   ({br(t)} a cada 100)"
               for m, t in zip(df["mortos"], df["mortos_por_100"])]
    barras_horizontais(ax, [quebrar(c, 40) for c in df["causa"]], df["mortos"], rotulos, cores,
                       limite_x=df["mortos"].max() * 1.6)
    ax.set_title("As 12 causas com mais mortes, 2023 a 2025\n"
                 "Azul: acima da média de mortes a cada 100 acidentes; cinza: abaixo")
    salvar(fig, "causas_mortes.png")


def grafico_dia_hora(dia_hora, escopo, nome, titulo):
    df = dia_hora[dia_hora["escopo"] == escopo]
    tabela = df.pivot(index="dia_semana", columns="faixa", values="mortos_por_100")
    mapa = LinearSegmentedColormap.from_list("laranja", ["#FDF1E7", "#F4A66A", LARANJA, "#5E1B04"])
    fig, ax = plt.subplots(figsize=(10, 4.4))
    img = ax.imshow(tabela.values, cmap=mapa, aspect="auto", vmin=0)
    limite = tabela.values.max()
    for i in range(tabela.shape[0]):
        for j in range(tabela.shape[1]):
            v = tabela.values[i, j]
            ax.text(j, i, br(v), ha="center", va="center", fontsize=9,
                    color="white" if v > limite * 0.55 else TINTA)
    ax.set_xticks(range(len(FAIXAS)))
    ax.set_xticklabels(FAIXAS, fontsize=9)
    ax.set_yticks(range(7))
    ax.set_yticklabels(DIAS_CURTOS)
    ax.tick_params(length=0)
    for lado in ax.spines.values():
        lado.set_visible(False)
    barra = fig.colorbar(img, ax=ax, fraction=0.025, pad=0.02)
    barra.outline.set_visible(False)
    barra.set_label("mortes a cada 100 acidentes")
    ax.set_title(titulo)
    salvar(fig, nome)


def grafico_trechos_sp(trechos):
    df = trechos[trechos["escopo"] == "SP"].head(12)
    fig, ax = plt.subplots(figsize=(10, 6.2))
    cores = [VERDE if i == 0 else LARANJA for i in range(len(df))]
    nomes = [f"{nome_trecho(l)}\n{cidade(l['municipio'])}" for _, l in df.iterrows()]
    rotulos = [f"{int(m)} mortes, {inteiro(a)} acidentes ({br(t)} a cada 100)"
               for m, a, t in zip(df["mortos"], df["acidentes"], df["mortos_por_100"])]
    barras_horizontais(ax, nomes, df["mortos"], rotulos, cores, limite_x=df["mortos"].max() * 2)
    ax.tick_params(axis="y", labelsize=9)
    ax.set_title("Trechos de 10 km com mais mortes em São Paulo, 2023 a 2025")
    salvar(fig, "trechos_sp.png")


def grafico_uf(uf, media):
    df = uf.sort_values("mortos_por_100", ascending=False)
    fig, ax = plt.subplots(figsize=(10, 4.2))
    cores = [VERDE if u == "SP" else (LARANJA if v >= media else CINZA)
             for u, v in zip(df["uf"], df["mortos_por_100"])]
    ax.bar(range(len(df)), df["mortos_por_100"], color=cores, width=0.7)
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels(df["uf"], fontsize=9)
    ax.axhline(media, color=TINTA, linewidth=1, linestyle=(0, (3, 3)))
    ax.text(len(df) - 0.5, media, f"média {br(media)}", ha="right", va="bottom", fontsize=9)
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.set_ylabel("mortes a cada 100 acidentes")
    ax.set_title("Mortes a cada 100 acidentes por estado, 2023 a 2025 (SP em verde)")
    salvar(fig, "uf_mortos_por_100.png")


def grafico_anual(geral, parcial_ate):
    df = geral[geral["periodo"] != "2023-2025"]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for x, linha in enumerate(df.itertuples()):
        parcial = bool(linha.parcial)
        ax.bar(x, linha.mortos, width=0.6, color="white" if parcial else LARANJA,
               edgecolor=LARANJA, hatch="//" if parcial else None, linewidth=1.2)
        ax.text(x, linha.mortos, f"{inteiro(linha.mortos)}\n{br(linha.mortos_por_100)} a cada 100",
                ha="center", va="bottom", fontsize=9)
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels([p if not pa else f"{p}\n(até {parcial_ate})" for p, pa in
                        zip(df["periodo"], df["parcial"])])
    ax.set_ylim(0, df["mortos"].max() * 1.3)
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.set_title("Mortes registradas pela PRF nas rodovias federais, por ano")
    salvar(fig, "mortes_por_ano.png")


# ---------- 3. números e conclusões ----------

def ic95(mortos, acidentes):
    """Intervalo de 95% aproximado para mortes a cada 100 acidentes (contagem de Poisson)."""
    margem = 1.96 * (mortos ** 0.5) / acidentes * 100
    taxa = 100 * mortos / acidentes
    return taxa - margem, taxa + margem


ROTULOS_MODELO = {
    "noite": "Noite (18h às 6h) x dia",
    "fim_de_semana": "Sábado ou domingo x dia útil",
    "pista_simples": "Pista simples x dupla ou múltipla",
    "rural": "Área rural x urbana",
    "chuva": "Chuva ou garoa x outros tempos",
    "colisao_frontal": "Colisão frontal x outros tipos",
    "atropelamento": "Atropelamento de pedestre x outros tipos",
}


def regressao_logistica(con):
    """Regressão logística (método de Newton, só com numpy) da chance de um acidente ter morte.
    Cada razão de chances diz quantas vezes a chance de morte muda com aquela condição,
    mantendo as outras iguais. Salva resultados/11_regressao_logistica.csv."""
    base = pd.read_sql_query((SQL / "modelo" / "base_regressao.sql").read_text(encoding="utf-8"), con)
    y = base["teve_morte"].to_numpy(dtype=float)
    variaveis = list(ROTULOS_MODELO)
    X = np.column_stack([np.ones(len(base))] + [base[v].to_numpy(dtype=float) for v in variaveis])
    beta = np.zeros(X.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ beta))
        hessiana = X.T @ (X * (p * (1 - p))[:, None])
        passo = np.linalg.solve(hessiana, X.T @ (y - p))
        beta += passo
        if np.abs(passo).max() < 1e-10:
            break
    erro = np.sqrt(np.diag(np.linalg.inv(hessiana)))
    z = beta / erro
    tabela = pd.DataFrame({
        "variavel": variaveis,
        "comparacao": [ROTULOS_MODELO[v] for v in variaveis],
        "acidentes_com_condicao": [int(base[v].sum()) for v in variaveis],
        "razao_de_chances": np.exp(beta[1:]).round(2),
        "ic95_inferior": np.exp(beta[1:] - 1.96 * erro[1:]).round(2),
        "ic95_superior": np.exp(beta[1:] + 1.96 * erro[1:]).round(2),
        "z": z[1:].round(1),
    }).sort_values("razao_de_chances", ascending=False)
    tabela.to_csv(RESULTADOS / "11_regressao_logistica.csv", index=False, encoding="utf-8-sig")
    print(f"\nRegressão logística: chance de o acidente ter morte ({inteiro(len(base))} acidentes, "
          f"{inteiro(y.sum())} com morte)\n{tabela.to_string(index=False)}")
    return tabela


# ---------- pergunta principal: a noite no mesmo trecho ----------

SEMENTE = 2026     # sorteios com semente fixa: rodar de novo dá os mesmos intervalos
SORTEIOS = 10_000


def razao_mh(n0, d0, n1, d1):
    """Razão de Mantel-Haenszel das mortes por acidente, noite x dia, somando os trechos.
    n = acidentes, d = mortes; 0 = dia, 1 = noite. Cada trecho só é comparado com ele mesmo."""
    total = n0 + n1
    return (d1 * n0 / total).sum() / (d0 * n1 / total).sum()


def por_trecho(base):
    """Soma a base (um acidente por linha) em arrays por trecho: n0, d0, n1, d1."""
    grupo = pd.factorize(base["corredor"] + "|" + base["km_inicio"].astype(str))[0]
    noite = base["noite"].to_numpy(dtype=float)
    mortos = base["mortos"].to_numpy(dtype=float)
    n1 = np.bincount(grupo, weights=noite)
    n0 = np.bincount(grupo) - n1
    d1 = np.bincount(grupo, weights=noite * mortos)
    d0 = np.bincount(grupo, weights=mortos) - d1
    return n0, d0, n1, d1


def ic_por_trecho(n0, d0, n1, d1, rng):
    """Intervalo de 95% por bootstrap em blocos: sorteia trechos inteiros com reposição.
    Acidentes do mesmo trecho não são independentes; sortear o trecho respeita isso."""
    idx = rng.integers(0, len(n0), (SORTEIOS, len(n0)))
    total = n0 + n1
    mh = (d1 * n0 / total)[idx].sum(axis=1) / (d0 * n1 / total)[idx].sum(axis=1)
    bruta = (d1[idx].sum(axis=1) / n1[idx].sum(axis=1)) / (d0[idx].sum(axis=1) / n0[idx].sum(axis=1))
    return np.percentile(mh, [2.5, 97.5]), np.percentile(bruta, [2.5, 97.5])


def noite_mesmo_trecho(con, r):
    """Fernão Dias, Dutra e Régis (SP): a noite tem mais mortes por acidente que o dia no mesmo trecho?
    Estimativa de Mantel-Haenszel, intervalo por bootstrap de trechos e teste de permutação
    (sorteia de novo o rótulo noite/dia dentro de cada trecho). Salva resultados/14_*.csv."""
    tab = r["12_noite_mesmo_trecho"]
    base = pd.read_sql_query((SQL / "modelo" / "base_noite_corredores.sql").read_text(encoding="utf-8"), con)
    rng = np.random.default_rng(SEMENTE)

    n0, d0, n1, d1 = por_trecho(base)
    mh = razao_mh(n0, d0, n1, d1)
    # a mesma conta a partir da tabela do SQL tem de dar o mesmo número
    sql_mh = razao_mh(*(tab[c].to_numpy(dtype=float) for c in
                        ["acidentes_dia", "mortos_dia", "acidentes_noite", "mortos_noite"]))
    assert abs(mh - sql_mh) < 1e-9, "a base por acidente e o SQL 12 não batem"
    bruta = (d1.sum() / n1.sum()) / (d0.sum() / n0.sum())
    ic_mh, ic_bruta = ic_por_trecho(n0, d0, n1, d1, rng)

    # sem atropelamentos: o pedestre na pista é muito mais comum à noite
    sem = base[base["atropelamento"] == 0]
    s_n0, s_d0, s_n1, s_d1 = por_trecho(sem)
    mh_sem = razao_mh(s_n0, s_d0, s_n1, s_d1)
    ic_sem, _ = ic_por_trecho(s_n0, s_d0, s_n1, s_d1, rng)

    # teste de permutação: se a hora não importasse dentro do trecho, embaralhar o rótulo
    # noite/dia entre os acidentes do mesmo trecho daria razões tão altas quanto a observada
    grupo = pd.factorize(base["corredor"] + "|" + base["km_inicio"].astype(str))[0]
    ordem = np.argsort(grupo, kind="stable")
    g, noite, mortos = grupo[ordem], base["noite"].to_numpy(dtype=float)[ordem], base["mortos"].to_numpy(dtype=float)[ordem]
    tamanho = np.bincount(g)
    soma_mortos = np.bincount(g, weights=mortos)
    perm = np.empty(SORTEIOS)
    for i in range(SORTEIOS):
        embaralhado = noite[np.argsort(g + rng.random(len(g)))]  # troca só dentro de cada trecho
        p1 = np.bincount(g, weights=embaralhado)
        q1 = np.bincount(g, weights=embaralhado * mortos)
        perm[i] = razao_mh(tamanho - p1, soma_mortos - q1, p1, q1)
    extremos = int((np.abs(np.log(perm)) >= abs(np.log(mh))).sum())
    p_valor = (extremos + 1) / (SORTEIOS + 1)

    # taxa de cada corredor, de dia e de noite, com intervalo por bootstrap de trechos
    linhas = []
    for nome, grupo_c in list(tab.groupby("corredor")) + [("Os três corredores", tab)]:
        a0, m0 = grupo_c["acidentes_dia"].to_numpy(float), grupo_c["mortos_dia"].to_numpy(float)
        a1, m1 = grupo_c["acidentes_noite"].to_numpy(float), grupo_c["mortos_noite"].to_numpy(float)
        idx = rng.integers(0, len(grupo_c), (SORTEIOS, len(grupo_c)))
        for periodo, a, m in [("dia", a0, m0), ("noite", a1, m1)]:
            boot = 100 * m[idx].sum(axis=1) / a[idx].sum(axis=1)
            lo, hi = np.percentile(boot, [2.5, 97.5])
            linhas.append({"medida": f"Mortes a cada 100 acidentes, {periodo}", "recorte": nome,
                           "acidentes": int(a.sum()), "mortos": int(m.sum()),
                           "valor": round(100 * m.sum() / a.sum(), 2),
                           "ic95_inferior": round(lo, 2), "ic95_superior": round(hi, 2)})

    pct_atrop = base.groupby("noite")["atropelamento"].mean() * 100
    estat = pd.DataFrame([
        {"medida": "Razão noite/dia, mesmo trecho (Mantel-Haenszel)", "recorte": "Os três corredores",
         "acidentes": len(base), "mortos": int(base["mortos"].sum()),
         "valor": round(mh, 2), "ic95_inferior": round(ic_mh[0], 2), "ic95_superior": round(ic_mh[1], 2)},
        {"medida": "Razão noite/dia, sem separar por trecho", "recorte": "Os três corredores",
         "acidentes": len(base), "mortos": int(base["mortos"].sum()),
         "valor": round(bruta, 2), "ic95_inferior": round(ic_bruta[0], 2), "ic95_superior": round(ic_bruta[1], 2)},
        {"medida": "Razão noite/dia, mesmo trecho, sem atropelamentos", "recorte": "Os três corredores",
         "acidentes": len(sem), "mortos": int(sem["mortos"].sum()),
         "valor": round(mh_sem, 2), "ic95_inferior": round(ic_sem[0], 2), "ic95_superior": round(ic_sem[1], 2)},
    ] + linhas)
    estat.to_csv(RESULTADOS / "14_noite_mesmo_trecho_estatistica.csv", index=False, encoding="utf-8-sig")
    teste = pd.DataFrame([{
        "teste": "Permutação do rótulo noite/dia dentro de cada trecho (bicaudal, escala log)",
        "razao_observada": round(mh, 2), "sorteios": SORTEIOS, "sorteios_tao_extremos": extremos,
        "maior_razao_sorteada": round(perm.max(), 2), "p_valor": round(p_valor, 5),
        "trechos": len(n0), "semente": SEMENTE,
        "pct_atropelamento_noite": round(pct_atrop.loc[1], 1), "pct_atropelamento_dia": round(pct_atrop.loc[0], 1),
    }])
    teste.to_csv(RESULTADOS / "15_teste_permutacao.csv", index=False, encoding="utf-8-sig")
    print(f"\nNoite x dia no mesmo trecho (Fernão Dias, Dutra, Régis)\n{estat.to_string(index=False)}"
          f"\n{teste.T.to_string(header=False)}")
    return estat, teste


def grafico_noite_corredores(estat):
    """Mortes a cada 100 acidentes, dia e noite, por corredor, com intervalo de 95%."""
    df = estat[estat["medida"].str.startswith("Mortes a cada 100")]
    nomes = list(dict.fromkeys(df["recorte"]))
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for y, nome in enumerate(nomes):
        dia = df[(df["recorte"] == nome) & df["medida"].str.endswith("dia")].iloc[0]
        noite = df[(df["recorte"] == nome) & df["medida"].str.endswith("noite")].iloc[0]
        ax.plot([dia["valor"], noite["valor"]], [y, y], color=GRADE, linewidth=6, solid_capstyle="round", zorder=1)
        for linha, cor, lado in [(dia, CINZA, "right"), (noite, LARANJA, "left")]:
            ax.plot([linha["ic95_inferior"], linha["ic95_superior"]], [y, y], color=cor, linewidth=2, zorder=2)
            ax.scatter([linha["valor"]], [y], s=90, color=cor, zorder=3, edgecolor="white", linewidth=1.5)
            x = linha["ic95_superior"] if lado == "left" else linha["ic95_inferior"]
            ax.text(x, y + 0.28, f"  {br(linha['valor'])}  " if lado == "left" else f"{br(linha['valor'])}  ",
                    ha=lado, va="center", fontsize=9.5, color=TINTA)
    ax.set_yticks(range(len(nomes)))
    ax.set_yticklabels(nomes, fontweight="normal")
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.invert_yaxis()
    ax.set_ylim(len(nomes) - 0.4, -0.7)
    ax.set_xlim(0, df["ic95_superior"].max() * 1.15)
    ax.grid(axis="x", color=GRADE)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("mortes a cada 100 acidentes (traço: intervalo de 95% por bootstrap de trechos)")
    ax.scatter([], [], color=CINZA, label="dia (6h às 18h)")
    ax.scatter([], [], color=LARANJA, label="noite (18h às 6h)")
    ax.legend(loc="lower right", frameon=False)
    ax.set_title("Fernão Dias, Dutra e Régis em SP: mortes a cada 100 acidentes, de dia e de noite\n2023 a 2025")
    salvar(fig, "noite_dia_corredores.png")


def calcular_numeros(r):
    geral = r["00_visao_geral"]
    total = geral[geral["periodo"] == "2023-2025"].iloc[0]
    anos = geral[geral["periodo"].isin([str(a) for a in ANOS_COMPLETOS])]
    parcial = geral[geral["parcial"] == 1].iloc[0]
    mesmo = r["01_mesmo_periodo_2025_2026"]
    soma = mesmo.groupby("ano")[["acidentes", "mortos"]].sum()
    ultimo_mes = int(mesmo["mes"].max())
    uf = r["02_uf"]
    causas = r["03_causas"]
    tipos = r["04_tipos"]
    dh = r["05_dia_hora"]
    cond = r["06_condicoes"]
    trechos = r["07_trechos"]
    conc = r["08_concentracao_trechos"].set_index("escopo")
    media = float(total["mortos_por_100"])

    # tipos: comparação só entre tipos com 300 acidentes ou mais no Brasil
    tbr = tipos[(tipos["escopo"] == "BR") & (tipos["acidentes"] >= 300)]
    tipo_letal = tbr.sort_values("mortos_por_100", ascending=False).iloc[0]
    tipo_mais_mortes = tbr.sort_values("mortos", ascending=False).iloc[0]
    traseira = tbr[tbr["tipo"] == "Colisão traseira"].iloc[0]
    frontal = tbr[tbr["tipo"] == "Colisão frontal"].iloc[0]
    atrop = tbr[tbr["tipo"] == "Atropelamento de Pedestre"].iloc[0]
    pct_frontal_acid = 100 * frontal["acidentes"] / total["acidentes"]
    pct_frontal_mortos = 100 * frontal["mortos"] / total["mortos"]
    ic_frontal = ic95(frontal["mortos"], frontal["acidentes"])
    ic_traseira = ic95(traseira["mortos"], traseira["acidentes"])

    # causas: as que mais mataram e as mais letais (com 1.000 acidentes ou mais)
    cbr = causas[causas["escopo"] == "BR"]
    causa_mais_mortes = cbr.sort_values("mortos", ascending=False).iloc[0]
    causa_letal = cbr[cbr["acidentes"] >= 1000].sort_values("mortos_por_100", ascending=False).iloc[0]
    alcool = cbr[cbr["causa"] == "Ingestão de álcool pelo condutor"].iloc[0]
    velocidade = cbr[cbr["causa"] == "Velocidade Incompatível"].iloc[0]

    # quando: noite (18h às 6h) x dia, e a célula mais letal com volume razoável
    dbr = dh[dh["escopo"] == "BR"].copy()
    noite = dbr["faixa"].isin([0, 1, 6, 7])
    n_ac, n_m = dbr.loc[noite, "acidentes"].sum(), dbr.loc[noite, "mortos"].sum()
    d_ac, d_m = dbr.loc[~noite, "acidentes"].sum(), dbr.loc[~noite, "mortos"].sum()
    taxa_noite, taxa_dia = 100 * n_m / n_ac, 100 * d_m / d_ac
    pct_mortes_noite = 100 * n_m / (n_m + d_m)
    pct_acid_noite = 100 * n_ac / (n_ac + d_ac)
    ic_noite, ic_dia = ic95(n_m, n_ac), ic95(d_m, d_ac)
    celula = dbr[dbr["acidentes"] >= 500].sort_values("mortos_por_100", ascending=False).iloc[0]
    fim_semana = dbr["dia_semana"].isin([0, 6])
    pct_mortes_fds = 100 * dbr.loc[fim_semana, "mortos"].sum() / dbr["mortos"].sum()

    # condições (Brasil)
    def taxa(fator, valor, escopo="BR"):
        linha = cond[(cond["escopo"] == escopo) & (cond["fator"] == fator) & (cond["valor"] == valor)]
        return float(linha["mortos_por_100"].iloc[0])
    pista_simples, pista_dupla = taxa("Tipo de pista", "Simples"), taxa("Tipo de pista", "Dupla")
    rural, urbana = taxa("Área", "Rural"), taxa("Área", "Urbana")
    chuva, ceu_claro = taxa("Tempo", "Chuva"), taxa("Tempo", "Céu Claro")

    # estados
    uf_letal = uf.sort_values("mortos_por_100", ascending=False).iloc[0]
    uf_mais_mortes = uf.iloc[0]
    sp = uf[uf["uf"] == "SP"].iloc[0]
    sp_pos_mortes = int((uf["mortos"] > sp["mortos"]).sum()) + 1
    sp_pos_taxa = int((uf["mortos_por_100"] > sp["mortos_por_100"]).sum()) + 1
    sp_pos_taxa_menor = int((uf["mortos_por_100"] < sp["mortos_por_100"]).sum()) + 1

    # trechos
    tbr_ = trechos[trechos["escopo"] == "BR"]
    t1 = tbr_.iloc[0]
    tsp = trechos[trechos["escopo"] == "SP"]
    sp1 = tsp.iloc[0]
    sp_top10_mortos = int(tsp.head(10)["mortos"].sum())
    sp_top10_pct = 100 * sp_top10_mortos / sp["mortos"]
    sp_todos_anos = int(((tsp.head(10)[["mortos_2023", "mortos_2024", "mortos_2025"]] > 0).all(axis=1)).sum())
    br_sp = tsp.head(10)["br"].value_counts()

    # São Paulo: causa, tipo e horário que mais matam
    csp = causas[causas["escopo"] == "SP"].sort_values("mortos", ascending=False)
    tsp_tipo = tipos[tipos["escopo"] == "SP"].sort_values("mortos", ascending=False)
    dsp = dh[dh["escopo"] == "SP"]
    sp_noite = dsp[dsp["faixa"].isin([0, 1, 6, 7])]
    sp_pct_mortes_noite = 100 * sp_noite["mortos"].sum() / dsp["mortos"].sum()
    sp_taxa_noite = 100 * sp_noite["mortos"].sum() / sp_noite["acidentes"].sum()
    sp_resto = dsp[~dsp["faixa"].isin([0, 1, 6, 7])]
    sp_taxa_dia = 100 * sp_resto["mortos"].sum() / sp_resto["acidentes"].sum()
    atrop_sp = tipos[(tipos["escopo"] == "SP") & (tipos["tipo"] == "Atropelamento de Pedestre")].iloc[0]
    pct_atrop_sp = 100 * atrop_sp["mortos"] / sp["mortos"]

    # corredores federais usados por quem sai da região de Campinas (dentro de SP)
    corr = r["09_corredores_sp"].copy()
    corr["noite"] = corr["faixa"].isin([0, 1, 6, 7])
    resumo_corr = corr.groupby("corredor").agg(acidentes=("acidentes", "sum"), mortos=("mortos", "sum"))
    noite_corr = corr[corr["noite"]].groupby("corredor")[["acidentes", "mortos"]].sum()
    resumo_corr["pct_mortes_noite"] = 100 * noite_corr["mortos"] / resumo_corr["mortos"]
    resumo_corr["taxa_noite"] = 100 * noite_corr["mortos"] / noite_corr["acidentes"]
    dia_corr = resumo_corr[["acidentes", "mortos"]] - noite_corr
    resumo_corr["taxa_dia"] = 100 * dia_corr["mortos"] / dia_corr["acidentes"]
    pior_faixa = corr.loc[corr.groupby("corredor")["mortos_por_100"].idxmax()].set_index("corredor")
    mortos_corr = int(resumo_corr["mortos"].sum())
    noite_corr_total = 100 * noite_corr["mortos"].sum() / mortos_corr
    taxa_noite_corr = 100 * noite_corr["mortos"].sum() / noite_corr["acidentes"].sum()
    taxa_dia_corr = 100 * dia_corr["mortos"].sum() / dia_corr["acidentes"].sum()
    faixa_pior_geral = corr.groupby("faixa")[["acidentes", "mortos"]].sum()
    faixa_pior_geral["taxa"] = 100 * faixa_pior_geral["mortos"] / faixa_pior_geral["acidentes"]
    faixa_pior = int(faixa_pior_geral["taxa"].idxmax())

    def trecho_top(br_, km_min, km_max):
        linhas = tsp[(tsp["br"] == br_) & (tsp["km_inicio"] >= km_min) & (tsp["km_inicio"] < km_max)]
        return linhas.iloc[0]
    top_fernao = trecho_top(381, 0, 1000)
    top_dutra = trecho_top(116, 0, 240)
    top_regis = trecho_top(116, 240, 1000)

    # regressão logística: o que eleva a chance de morte (mantendo as outras condições iguais)
    mod = r["11_regressao_logistica"].set_index("variavel")

    def rc(v):
        return br(mod.loc[v, "razao_de_chances"], 1)

    # pergunta principal: noite x dia no mesmo trecho, e o ranking testado no ano seguinte
    est = r["14_noite_mesmo_trecho_estatistica"].set_index(["medida", "recorte"])
    teste = r["15_teste_permutacao"].iloc[0]
    tres = "Os três corredores"

    def est_linha(medida, recorte=tres):
        return est.loc[(medida, recorte)]
    pp = est_linha("Razão noite/dia, mesmo trecho (Mantel-Haenszel)")
    pp_bruta = est_linha("Razão noite/dia, sem separar por trecho")
    pp_sem = est_linha("Razão noite/dia, mesmo trecho, sem atropelamentos")
    pp_dia = est_linha("Mortes a cada 100 acidentes, dia")
    pp_noite = est_linha("Mortes a cada 100 acidentes, noite")
    p_texto = ("menor que 0,001" if teste["p_valor"] < 0.001 else br(teste["p_valor"], 3))
    seguinte = r["13_ranking_ano_seguinte"]
    top10 = seguinte[seguinte["posicao"] == 10].iloc[0]

    conferencia = pd.read_csv(RESULTADOS / "conferencia_dados.csv")
    pessoas_erro = conferencia[conferencia["ano"].isin(ANOS_COMPLETOS)]["pessoas_nao_soma"]

    var_acid = 100 * (soma.loc[2026, "acidentes"] / soma.loc[2025, "acidentes"] - 1)
    var_mortos = 100 * (soma.loc[2026, "mortos"] / soma.loc[2025, "mortos"] - 1)

    t = {
        "periodo": "2023 a 2025",
        "acidentes": inteiro(total["acidentes"]),
        "mortos": inteiro(total["mortos"]),
        "feridos_graves": inteiro(total["feridos_graves"]),
        "acidentes_com_morte": inteiro(total["acidentes_com_morte"]),
        "pct_acidentes_com_morte": br(total["pct_acidentes_com_morte"]),
        "mortos_por_100": br(media, 2),
        "mortos_por_dia": br(total["mortos"] / (365 * 3 + 1), 1),  # 2024 teve 366 dias
        "mortos_ano_min": inteiro(anos["mortos"].min()),
        "mortos_ano_max": inteiro(anos["mortos"].max()),
        "parcial_ate": f"{mes_extenso(ultimo_mes)} de {ANO_PARCIAL}",
        "parcial_acidentes": inteiro(parcial["acidentes"]),
        "parcial_mortos": inteiro(parcial["mortos"]),
        "parcial_var_acidentes": br(var_acid),
        "parcial_var_mortos": br(var_mortos),
        "parcial_var_mortos_sinal": "mais" if var_mortos > 0 else "menos",
        "parcial_var_mortos_abs": br(abs(var_mortos)),
        "parcial_var_acidentes_sinal": "mais" if var_acid > 0 else "menos",
        "parcial_var_acidentes_abs": br(abs(var_acid)),
        "tipo_letal": tipo_letal["tipo"],
        "tipo_letal_taxa": br(tipo_letal["mortos_por_100"]),
        "tipo_mais_mortes": tipo_mais_mortes["tipo"],
        "tipo_mais_mortes_qtd": inteiro(tipo_mais_mortes["mortos"]),
        "frontal_taxa": br(frontal["mortos_por_100"]),
        "frontal_ic": f"{br(ic_frontal[0])} a {br(ic_frontal[1])}",
        "frontal_pct_acidentes": br(pct_frontal_acid),
        "frontal_pct_mortos": br(pct_frontal_mortos),
        "frontal_mortos": inteiro(frontal["mortos"]),
        "traseira_taxa": br(traseira["mortos_por_100"]),
        "traseira_ic": f"{br(ic_traseira[0])} a {br(ic_traseira[1])}",
        "frontal_vezes_traseira": br(frontal["mortos_por_100"] / traseira["mortos_por_100"], 0),
        "atrop_taxa": br(atrop["mortos_por_100"]),
        "causa_mais_mortes": causa_mais_mortes["causa"],
        "causa_mais_mortes_qtd": inteiro(causa_mais_mortes["mortos"]),
        "causa_mais_mortes_taxa": br(causa_mais_mortes["mortos_por_100"]),
        "causa_letal": causa_letal["causa"],
        "causa_letal_taxa": br(causa_letal["mortos_por_100"]),
        "alcool_taxa": br(alcool["mortos_por_100"]),
        "alcool_mortos": inteiro(alcool["mortos"]),
        "velocidade_taxa": br(velocidade["mortos_por_100"]),
        "velocidade_mortos": inteiro(velocidade["mortos"]),
        "taxa_noite": br(taxa_noite),
        "taxa_dia": br(taxa_dia),
        "ic_noite": f"{br(ic_noite[0])} a {br(ic_noite[1])}",
        "ic_dia": f"{br(ic_dia[0])} a {br(ic_dia[1])}",
        "noite_vezes_dia": br(taxa_noite / taxa_dia, 1),
        "pct_acid_noite": br(pct_acid_noite, 0),
        "pct_mortes_noite": br(pct_mortes_noite, 0),
        "celula_dia": DIAS[int(celula["dia_semana"])],
        "celula_faixa": FAIXAS[int(celula["faixa"])],
        "celula_taxa": br(celula["mortos_por_100"]),
        "pct_mortes_fds": br(pct_mortes_fds, 0),
        "pista_simples": br(pista_simples),
        "pista_dupla": br(pista_dupla),
        "rural": br(rural),
        "urbana": br(urbana),
        "chuva": br(chuva),
        "ceu_claro": br(ceu_claro),
        "uf_letal": uf_letal["uf"],
        "uf_letal_taxa": br(uf_letal["mortos_por_100"]),
        "uf_mais_mortes": uf_mais_mortes["uf"],
        "uf_mais_mortes_qtd": inteiro(uf_mais_mortes["mortos"]),
        "sp_acidentes": inteiro(sp["acidentes"]),
        "sp_mortos": inteiro(sp["mortos"]),
        "sp_taxa": br(sp["mortos_por_100"]),
        "sp_pos_mortes": str(sp_pos_mortes),
        "sp_pos_taxa": str(sp_pos_taxa),
        "sp_pos_taxa_menor": str(sp_pos_taxa_menor),
        "trecho1": nome_trecho(t1),
        "trecho1_municipio": cidade(t1["municipio"]),
        "trecho1_mortos": inteiro(t1["mortos"]),
        "trecho1_acidentes": inteiro(t1["acidentes"]),
        "br_pct_mortos_top1": br(conc.loc["BR", "pct_mortos_top1"]),
        "br_pct_mortos_top5": br(conc.loc["BR", "pct_mortos_top5"]),
        "br_trechos": inteiro(conc.loc["BR", "trechos"]),
        "sp_trechos": inteiro(conc.loc["SP", "trechos"]),
        "sp_pct_mortos_top5": br(conc.loc["SP", "pct_mortos_top5"]),
        "sp_pct_mortos_top10": br(conc.loc["SP", "pct_mortos_top10"]),
        "sp_trecho1": nome_trecho(sp1),
        "sp_trecho1_municipio": cidade(sp1["municipio"]),
        "sp_trecho1_mortos": inteiro(sp1["mortos"]),
        "sp_trecho1_acidentes": inteiro(sp1["acidentes"]),
        "sp_trecho1_noite": br(sp1["pct_acidentes_noite"], 0),
        "sp_top10_mortos": inteiro(sp_top10_mortos),
        "sp_top10_pct": br(sp_top10_pct),
        "sp_top10_todos_anos": str(sp_todos_anos),
        "sp_br_top": f"BR-{int(br_sp.index[0])}",
        "sp_br_top_qtd": str(int(br_sp.iloc[0])),
        "sp_causa": csp.iloc[0]["causa"],
        "sp_causa_mortos": inteiro(csp.iloc[0]["mortos"]),
        "sp_tipo": tsp_tipo.iloc[0]["tipo"],
        "sp_tipo_mortos": inteiro(tsp_tipo.iloc[0]["mortos"]),
        "sp_pct_atrop": br(pct_atrop_sp, 0),
        "sp_pct_mortes_noite": br(sp_pct_mortes_noite, 0),
        "sp_taxa_noite": br(sp_taxa_noite),
        "sp_taxa_dia": br(sp_taxa_dia),
        "corr_mortos": inteiro(mortos_corr),
        "corr_pct_sp": br(100 * mortos_corr / sp["mortos"], 0),
        "corr_pct_noite": br(noite_corr_total, 0),
        "corr_taxa_noite": br(taxa_noite_corr),
        "corr_taxa_dia": br(taxa_dia_corr),
        "corr_faixa_pior": FAIXAS[faixa_pior],
        "corr_faixa_pior_taxa": br(faixa_pior_geral.loc[faixa_pior, "taxa"]),
        "top_fernao": nome_trecho(top_fernao),
        "top_fernao_mortos": inteiro(top_fernao["mortos"]),
        "top_dutra": nome_trecho(top_dutra),
        "top_dutra_mortos": inteiro(top_dutra["mortos"]),
        "top_regis": nome_trecho(top_regis),
        "top_regis_mortos": inteiro(top_regis["mortos"]),
        "rc_frontal": rc("colisao_frontal"),
        "rc_atropelamento": rc("atropelamento"),
        "rc_noite": rc("noite"),
        "rc_pista_simples": rc("pista_simples"),
        "rc_rural": rc("rural"),
        "rc_chuva": br(mod.loc["chuva", "razao_de_chances"], 2),
        "rc_fim_de_semana": rc("fim_de_semana"),
        "chuva_leitura": ("o acidente na chuva teve chance menor de morte, e os dados não dizem o motivo."
                          if mod.loc["chuva", "ic95_superior"] < 1 else
                          "sem diferença clara em relação aos outros tempos."
                          if mod.loc["chuva", "ic95_inferior"] <= 1 else
                          "chance maior de morte na chuva."),
        "rc_chuva_ic": f"{br(mod.loc['chuva', 'ic95_inferior'], 2)} a {br(mod.loc['chuva', 'ic95_superior'], 2)}",
        "pessoas_nao_soma_min": inteiro(pessoas_erro.min()),
        "pessoas_nao_soma_max": inteiro(pessoas_erro.max()),
        "pp_razao": br(pp["valor"], 2),
        "pp_ic": f"{br(pp['ic95_inferior'], 2)} a {br(pp['ic95_superior'], 2)}",
        "pp_bruta": br(pp_bruta["valor"], 2),
        "pp_bruta_ic": f"{br(pp_bruta['ic95_inferior'], 2)} a {br(pp_bruta['ic95_superior'], 2)}",
        "pp_sem_atrop": br(pp_sem["valor"], 2),
        "pp_sem_atrop_ic": f"{br(pp_sem['ic95_inferior'], 2)} a {br(pp_sem['ic95_superior'], 2)}",
        "pp_acidentes": inteiro(pp["acidentes"]),
        "pp_mortos": inteiro(pp["mortos"]),
        "pp_trechos": inteiro(teste["trechos"]),
        "pp_taxa_dia": br(pp_dia["valor"]),
        "pp_taxa_dia_ic": f"{br(pp_dia['ic95_inferior'])} a {br(pp_dia['ic95_superior'])}",
        "pp_taxa_noite": br(pp_noite["valor"]),
        "pp_taxa_noite_ic": f"{br(pp_noite['ic95_inferior'])} a {br(pp_noite['ic95_superior'])}",
        "pp_sorteios": inteiro(teste["sorteios"]),
        "pp_sorteios_extremos": inteiro(teste["sorteios_tao_extremos"]),
        "pp_maior_sorteada": br(teste["maior_razao_sorteada"], 2),
        "pp_p": p_texto,
        "pp_atrop_noite": br(teste["pct_atropelamento_noite"]),
        "pp_atrop_dia": br(teste["pct_atropelamento_dia"]),
        "ho_trechos": inteiro(top10["trechos"]),
        "ho_pct_trechos": br(100 * 10 / top10["trechos"]),
        "ho_pct_2023_2024": br(top10["pct_acum_mortes_2023_2024"]),
        "ho_pct_2025": br(top10["pct_acum_mortes_2025"]),
    }

    conclusoes = [
        f"Pergunta principal: na Fernão Dias, na Dutra e na Régis (parte paulista), no mesmo trecho de 10 km, "
        f"o acidente à noite teve {t['pp_razao']} vezes as mortes por acidente do dia (intervalo de 95% de "
        f"{t['pp_ic']}, bootstrap de trechos; teste de permutação com p {t['pp_p']}). Foram {t['pp_taxa_noite']} "
        f"mortes a cada 100 acidentes à noite e {t['pp_taxa_dia']} de dia, em {t['pp_acidentes']} acidentes e "
        f"{t['pp_mortos']} mortes. Tirando os atropelamentos ({t['pp_atrop_noite']}% dos acidentes da noite e "
        f"{t['pp_atrop_dia']}% dos do dia), a razão cai para {t['pp_sem_atrop']} ({t['pp_sem_atrop_ic']}).",
        f"Ranking testado no ano seguinte: os 10 trechos de SP com mais mortes em 2023 e 2024 "
        f"({t['ho_pct_trechos']}% dos {t['ho_trechos']} trechos) tiveram {t['ho_pct_2023_2024']}% das mortes "
        f"desses dois anos e {t['ho_pct_2025']}% das mortes de 2025.",
        f"Tamanho: de 2023 a 2025 a PRF registrou {t['acidentes']} acidentes nas rodovias federais, "
        f"com {t['mortos']} mortes (cerca de {t['mortos_por_dia']} por dia) e {t['feridos_graves']} feridos graves. "
        f"Foram {t['mortos_por_100']} mortes a cada 100 acidentes, e {t['pct_acidentes_com_morte']}% dos acidentes "
        f"tiveram pelo menos uma morte. De janeiro a {t['parcial_ate']}, houve {t['parcial_var_acidentes_abs']}% "
        f"{t['parcial_var_acidentes_sinal']} acidentes e {t['parcial_var_mortos_abs']}% {t['parcial_var_mortos_sinal']} "
        f"mortes que nos mesmos meses de 2025.",
        f"Tipo de acidente: a colisão frontal é {t['frontal_pct_acidentes']}% dos acidentes, mas responde por "
        f"{t['frontal_pct_mortos']}% das mortes. Ela mata {t['frontal_taxa']} pessoas a cada 100 acidentes, cerca de "
        f"{t['frontal_vezes_traseira']} vezes a colisão traseira ({t['traseira_taxa']}), o tipo mais comum. "
        f"Atropelamento de pedestre vem logo depois, com {t['atrop_taxa']} mortes a cada 100.",
        f"Causa: a que mais matou em número foi \"{t['causa_mais_mortes']}\" ({t['causa_mais_mortes_qtd']} mortes). "
        f"Entre as causas com 1.000 acidentes ou mais, a de maior taxa é \"{t['causa_letal']}\" "
        f"({t['causa_letal_taxa']} mortes a cada 100). Velocidade incompatível teve {t['velocidade_taxa']} e "
        f"álcool, {t['alcool_taxa']}. A causa é a que o policial anotou no local, e o motivo real pode ser outro.",
        f"Quando: entre 18h e 6h acontecem {t['pct_acid_noite']}% dos acidentes e {t['pct_mortes_noite']}% das mortes. "
        f"À noite são {t['taxa_noite']} mortes a cada 100 acidentes, contra {t['taxa_dia']} de dia "
        f"({t['noite_vezes_dia']} vezes; intervalos de 95% de {t['ic_noite']} e {t['ic_dia']}, sem sobreposição). "
        f"O horário mais letal com 500 acidentes ou mais é {t['celula_dia']}, {t['celula_faixa']} "
        f"({t['celula_taxa']} a cada 100). Sábado e domingo concentram {t['pct_mortes_fds']}% das mortes.",
        f"Onde: pista simples tem {t['pista_simples']} mortes a cada 100 acidentes, contra {t['pista_dupla']} na dupla; "
        f"área rural, {t['rural']}, contra {t['urbana']} na urbana. Os {t['br_trechos']} trechos de 10 km com "
        f"acidente mostram concentração: os 5% com mais mortes somam {t['br_pct_mortos_top5']}% das mortes do país. "
        f"O trecho com mais mortes no Brasil foi {t['trecho1']} ({t['trecho1_municipio']}), com {t['trecho1_mortos']} "
        f"mortes em {t['trecho1_acidentes']} acidentes.",
        f"São Paulo: {t['sp_acidentes']} acidentes e {t['sp_mortos']} mortes nas rodovias federais do estado "
        f"({t['sp_taxa']} a cada 100, {t['sp_pos_taxa_menor']}ª menor taxa entre as 27 UFs). Os 10 trechos de 10 km com mais "
        f"mortes somam {t['sp_top10_mortos']} mortes ({t['sp_top10_pct']}% do estado), {t['sp_br_top_qtd']} deles na "
        f"{t['sp_br_top']}, e {t['sp_top10_todos_anos']} dos 10 tiveram morte nos três anos. O primeiro é "
        f"{t['sp_trecho1']} ({t['sp_trecho1_municipio']}): {t['sp_trecho1_mortos']} mortes. Atropelamento de pedestre "
        f"responde por {t['sp_pct_atrop']}% das mortes em SP, e {t['sp_pct_mortes_noite']}% das mortes no estado "
        f"acontecem entre 18h e 6h.",
        f"Modelo: uma regressão logística com todos os acidentes de 2023 a 2025 compara as condições ao mesmo tempo. "
        f"Mantidas as outras iguais, a razão de chances de morte é {t['rc_frontal']} na colisão frontal e "
        f"{t['rc_atropelamento']} no atropelamento (comparados aos outros tipos), {t['rc_noite']} à noite (comparada "
        f"ao dia), {t['rc_pista_simples']} em pista simples e {t['rc_rural']} em área rural. A razão de chances compara "
        f"a chance de haver morte com a de não haver; por isso, {t['rc_frontal']} na colisão frontal não quer dizer "
        f"uma probabilidade de morte {t['rc_frontal']} vezes maior. Chuva ou garoa: "
        f"{t['rc_chuva']} (intervalo de 95% de {t['rc_chuva_ic']}), {t['chuva_leitura']}",
    ]
    recomendacao = [
        f"Fiscalização em SP: concentrar patrulha e sinalização nos 10 trechos com mais mortes (começando por "
        f"{t['sp_trecho1']}, em {t['sp_trecho1_municipio']}), entre 18h e 6h, quando ocorrem "
        f"{t['sp_pct_mortes_noite']}% das mortes do estado, com foco no pedestre: atropelamento responde por "
        f"{t['sp_pct_atrop']}% das mortes em SP.",
        f"Transportadoras da região de Campinas: a Fernão Dias (BR-381), a Dutra e a Régis (BR-116) somaram "
        f"{t['corr_mortos']} mortes em SP ({t['corr_pct_sp']}% do estado). Nesses corredores, {t['corr_pct_noite']}% "
        f"das mortes foram entre 18h e 6h, com {t['corr_taxa_noite']} mortes a cada 100 acidentes contra "
        f"{t['corr_taxa_dia']} de dia, e a faixa mais letal é {t['corr_faixa_pior']} ({t['corr_faixa_pior_taxa']}). "
        f"Na roteirização, vale evitar cruzar à noite os trechos {t['top_fernao']} ({t['top_fernao_mortos']} mortes), "
        f"{t['top_dutra']} ({t['top_dutra_mortos']}) e {t['top_regis']} ({t['top_regis_mortos']}), ou reforçar "
        f"descanso e velocidade do motorista quando a viagem for inevitável.",
    ]
    return t, conclusoes, recomendacao


# ---------- 4. painel ----------

UFS = ("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO").split()
NOMES_UF = dict(zip(UFS, [
    "Acre", "Alagoas", "Amazonas", "Amapá", "Bahia", "Ceará", "Distrito Federal", "Espírito Santo",
    "Goiás", "Maranhão", "Minas Gerais", "Mato Grosso do Sul", "Mato Grosso", "Pará", "Paraíba",
    "Pernambuco", "Piauí", "Paraná", "Rio de Janeiro", "Rio Grande do Norte", "Rondônia", "Roraima",
    "Rio Grande do Sul", "Santa Catarina", "Sergipe", "São Paulo", "Tocantins"]))


def por_escopo(df, colunas):
    """{escopo: [[valores...], ...]} em listas curtas, para o JSON do painel ficar leve."""
    saida = {}
    for escopo, grupo in df.groupby("escopo", sort=False):
        saida[escopo] = grupo[colunas].values.tolist()
    return saida


def corredores_painel(estat):
    """[[corredor, acidentes e mortes de dia, taxa, ic..., o mesmo à noite], ...] para o gráfico do topo."""
    df = estat[estat["medida"].str.startswith("Mortes a cada 100")]
    saida = []
    for nome in dict.fromkeys(df["recorte"]):
        linha = [nome]
        for periodo in ["dia", "noite"]:
            x = df[(df["recorte"] == nome) & df["medida"].str.endswith(periodo)].iloc[0]
            linha += [int(x["acidentes"]), int(x["mortos"]), float(x["valor"]),
                      float(x["ic95_inferior"]), float(x["ic95_superior"])]
        saida.append(linha)
    return saida


def gerar_painel(t, conclusoes, recomendacao, r):
    geral = r["00_visao_geral"]
    total = geral[geral["periodo"] == "2023-2025"].iloc[0]
    dh = r["05_dia_hora"]
    grade = {}
    for escopo, grupo in dh.groupby("escopo", sort=False):
        celulas = [[0, 0] for _ in range(56)]
        for linha in grupo.itertuples():
            celulas[int(linha.dia_semana) * 8 + int(linha.faixa)] = [int(linha.acidentes), int(linha.mortos)]
        grade[escopo] = celulas
    estradas = {}
    for linha in r["10_trechos_todos"].itertuples():
        estradas.setdefault(linha.uf, {}).setdefault(str(int(linha.br)), []).append(
            [int(linha.km_inicio), int(linha.acidentes), int(linha.mortos)])
    trechos = r["07_trechos"].copy()
    trechos["municipio"] = trechos["municipio"].map(cidade)
    uf = r["02_uf"]
    tipos = r["04_tipos"]
    frontal = tipos[(tipos["escopo"] == "BR") & (tipos["tipo"] == "Colisão frontal")].iloc[0]
    atrop = tipos[(tipos["escopo"] == "BR") & (tipos["tipo"] == "Atropelamento de Pedestre")].iloc[0]
    dados = {
        "geral": {"acidentes": int(total["acidentes"]), "mortos": int(total["mortos"]),
                  "taxa": float(total["mortos_por_100"])},
        "nomes": NOMES_UF,
        "ufs": {u.uf: [int(u.acidentes), int(u.mortos), int(u.feridos_graves)] for u in uf.itertuples()},
        "tipos": por_escopo(tipos, ["tipo", "acidentes", "mortos"]),
        "causas": por_escopo(r["03_causas"], ["causa", "acidentes", "mortos"]),
        "condicoes": por_escopo(r["06_condicoes"], ["fator", "valor", "acidentes", "mortos"]),
        "grade": grade,
        "trechos": por_escopo(trechos, ["uf", "br", "km_inicio", "municipio", "acidentes",
                                        "acidentes_com_morte", "mortos", "feridos_graves",
                                        "mortos_2023", "mortos_2024", "mortos_2025", "pct_acidentes_noite"]),
        "estradas": estradas,
        "modelo": r["11_regressao_logistica"][["comparacao", "razao_de_chances", "ic95_inferior",
                                               "ic95_superior"]].values.tolist(),
        "corredores": corredores_painel(r["14_noite_mesmo_trecho_estatistica"]),
    }
    valores = {chave: html.escape(str(valor)) for chave, valor in t.items()}
    # faixa "peso nas mortes" (larguras em CSS pedem ponto decimal)
    p_ac_f = 100 * frontal["acidentes"] / total["acidentes"]
    p_ac_a = 100 * atrop["acidentes"] / total["acidentes"]
    p_m_f = 100 * frontal["mortos"] / total["mortos"]
    p_m_a = 100 * atrop["mortos"] / total["mortos"]
    valores.update({
        "ac_frontal_css": f"{p_ac_f:.2f}", "ac_atrop_css": f"{p_ac_a:.2f}",
        "ac_resto_css": f"{100 - p_ac_f - p_ac_a:.2f}",
        "m_frontal_css": f"{p_m_f:.2f}", "m_atrop_css": f"{p_m_a:.2f}",
        "m_resto_css": f"{100 - p_m_f - p_m_a:.2f}",
        "atrop_pct_acidentes": br(p_ac_a), "atrop_pct_mortos": br(p_m_a),
        "resto_pct_acidentes": br(100 - p_ac_f - p_ac_a), "resto_pct_mortos": br(100 - p_m_f - p_m_a),
    })
    for n, c in enumerate(conclusoes, start=1):
        valores[f"achado{n}"] = html.escape(c)
    for n, c in enumerate(recomendacao, start=1):
        valores[f"recomendacao{n}"] = html.escape(c)
    # "</" escapado para o JSON não fechar a tag <script> por engano
    valores["dados_json"] = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    modelo = Template((PASTA / "painel_modelo.html").read_text(encoding="utf-8"))
    (PASTA / "painel.html").write_text(modelo.substitute(valores), encoding="utf-8")


def main():
    GRAFICOS.mkdir(exist_ok=True)
    con = carregar_banco()
    r = rodar_consultas(con)
    r["11_regressao_logistica"] = regressao_logistica(con)
    r["14_noite_mesmo_trecho_estatistica"], r["15_teste_permutacao"] = noite_mesmo_trecho(con, r)
    con.close()

    t, conclusoes, recomendacao = calcular_numeros(r)
    media = float(r["00_visao_geral"].query("periodo == '2023-2025'")["mortos_por_100"].iloc[0])
    grafico_tipos(r["04_tipos"], media)
    grafico_causas(r["03_causas"], media)
    grafico_dia_hora(r["05_dia_hora"], "BR", "dia_hora_brasil.png",
                     "Mortes a cada 100 acidentes, por dia e horário (Brasil, 2023 a 2025)")
    grafico_dia_hora(r["05_dia_hora"], "SP", "dia_hora_sp.png",
                     "Mortes a cada 100 acidentes, por dia e horário (SP, 2023 a 2025)")
    grafico_trechos_sp(r["07_trechos"])
    grafico_uf(r["02_uf"], media)
    grafico_anual(r["00_visao_geral"], t["parcial_ate"])
    grafico_noite_corredores(r["14_noite_mesmo_trecho_estatistica"])

    # os 3 números principais, já formatados, para README, painel e portfólio
    destaques = [
        {"numero": f"{t['pp_razao']}x",
         "texto": f"as mortes por acidente à noite, contra o dia, no mesmo trecho da Fernão Dias, Dutra ou Régis "
                  f"(intervalo de 95% de {t['pp_ic']})"},
        {"numero": f"{t['frontal_pct_mortos']}%",
         "texto": f"das mortes vêm da colisão frontal, só {t['frontal_pct_acidentes']}% dos acidentes"},
        {"numero": f"{t['pct_mortes_noite']}%",
         "texto": "das mortes nas rodovias federais acontecem entre 18h e 6h"},
        {"numero": f"{t['sp_top10_pct']}%",
         "texto": "das mortes nas rodovias federais de SP ficam em só 10 trechos de 10 km"},
    ]
    (RESULTADOS / "numeros.json").write_text(
        json.dumps({"destaques": destaques, "texto": t, "conclusoes": conclusoes, "recomendacao": recomendacao},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    (RESULTADOS / "conclusoes.md").write_text(
        "\n".join(f"{i}. {c}" for i, c in enumerate(conclusoes, start=1))
        + "\n\nRecomendações\n\n" + "\n".join(f"- {x}" for x in recomendacao) + "\n",
        encoding="utf-8")
    if (PASTA / "painel_modelo.html").exists():
        gerar_painel(t, conclusoes, recomendacao, r)

    print("\nConclusões")
    for i, c in enumerate(conclusoes, start=1):
        print(f"  {i}. {c}")
    for x in recomendacao:
        print(f"  Recomendação: {x}")
    print("\nPronto: graficos/, resultados/ e painel.html atualizados.")


if __name__ == "__main__":
    main()
