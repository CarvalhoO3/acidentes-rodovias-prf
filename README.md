# Na Fernão Dias, na Dutra e na Régis, o acidente à noite tem 2,92 vezes as mortes do acidente de dia no mesmo trecho

Português | [English](README.en.md)

Quem programa caminhão saindo da região de Campinas passa pela Fernão Dias (BR-381), pela Dutra ou pela Régis Bittencourt (BR-116). A pergunta deste projeto é se vale a pena tirar viagens da noite nesses corredores. Com os registros da Polícia Rodoviária Federal de 2023 a 2025, comparei cada trecho de 10 km com ele mesmo: no mesmo pedaço de estrada, o acidente entre 18h e 6h teve **2,92 vezes as mortes por acidente** do acidente de dia, com intervalo de 95% de 2,41 a 3,54. Em 10.000 sorteios que embaralham noite e dia dentro de cada trecho, o maior valor foi 1,38 (p menor que 0,001).

Foram 7,8 mortes a cada 100 acidentes à noite e 2,6 de dia, em 12.113 acidentes e 579 mortes nos 65 trechos paulistas dos três corredores.

![Mortes a cada 100 acidentes de dia e de noite em cada corredor, com intervalos de 95%](graficos/noite_dia_corredores.png)

[Abrir o painel](https://carvalhoo3.github.io/acidentes-rodovias-prf/painel.html): começa por essa pergunta e depois abre o Brasil inteiro, com filtro por estado e cada BR desenhada em trechos de 10 km.

## Por que comparar o trecho com ele mesmo

A conta mais simples junta todos os acidentes da noite de um lado e todos os do dia do outro. Ela dá 3,01. O problema é que a noite pode cair mais em trechos já perigosos (serra, travessia de cidade), e aí a hora levaria a culpa do lugar. Por isso separei por trecho e somei com a razão de Mantel-Haenszel, que só compara acidentes do mesmo trecho. O número caiu pouco, de 3,01 para 2,92: o lugar explica pouco da diferença.

O pedestre explica uma parte. Atropelamento é 9,1% dos acidentes da noite nesses corredores e 2,5% dos do dia. Tirando os atropelamentos, a razão fica em 1,95 (intervalo de 1,54 a 2,55). Continua acima de 1, então a noite pesa também nos acidentes entre veículos.

Cada corredor, separado: na Dutra, 1,7 mortes a cada 100 acidentes de dia e 7,2 à noite; na Régis, 3,8 e 8,4; na Fernão Dias, 3,5 e 8,6. A Fernão Dias tem menos acidentes, e o intervalo da noite vai de 4,6 a 12,6 ([`resultados/14_noite_mesmo_trecho_estatistica.csv`](resultados/14_noite_mesmo_trecho_estatistica.csv)).

## A consulta

Esta é a [`sql/12_noite_mesmo_trecho.sql`](sql/12_noite_mesmo_trecho.sql), que o `analise.py` roda no SQLite. A primeira CTE classifica cada acidente em corredor, trecho e período; a segunda soma por trecho; as funções de janela dão a posição do trecho no corredor e quanto das mortes do corredor se acumula até ele.

```sql
WITH base AS (
    SELECT
        CASE
            WHEN br = 381 THEN 'BR-381 Fernão Dias'
            WHEN km < 240 THEN 'BR-116 Dutra'
            ELSE 'BR-116 Régis Bittencourt'
        END                                     AS corredor,
        CAST(km / 10 AS INTEGER) * 10           AS km_inicio,
        (hora >= 18 OR hora < 6)                AS noite,
        mortos
    FROM acidentes
    WHERE parcial = 0 AND uf = 'SP' AND br IN (116, 381) AND km IS NOT NULL
),
trecho AS (
    SELECT
        corredor,
        km_inicio,
        SUM(noite = 0)                                  AS acidentes_dia,
        SUM(CASE WHEN noite = 0 THEN mortos ELSE 0 END) AS mortos_dia,
        SUM(noite = 1)                                  AS acidentes_noite,
        SUM(CASE WHEN noite = 1 THEN mortos ELSE 0 END) AS mortos_noite,
        SUM(mortos)                                     AS mortos
    FROM base
    GROUP BY corredor, km_inicio
)
SELECT
    corredor,
    km_inicio,
    acidentes_dia,
    mortos_dia,
    acidentes_noite,
    mortos_noite,
    ROUND(100.0 * mortos_dia   / NULLIF(acidentes_dia, 0), 2)   AS mortos_por_100_dia,
    ROUND(100.0 * mortos_noite / NULLIF(acidentes_noite, 0), 2) AS mortos_por_100_noite,
    ROW_NUMBER() OVER (PARTITION BY corredor ORDER BY mortos DESC, km_inicio) AS posicao_no_corredor,
    ROUND(100.0 * SUM(mortos) OVER (PARTITION BY corredor ORDER BY mortos DESC, km_inicio
                                    ROWS UNBOUNDED PRECEDING)
                / SUM(mortos) OVER (PARTITION BY corredor), 1)  AS pct_acumulado_mortes_corredor
FROM trecho
ORDER BY corredor, posicao_no_corredor;
```

Com essa tabela, a razão de Mantel-Haenszel é a soma, trecho a trecho, de `mortos_noite × acidentes_dia ÷ acidentes do trecho`, dividida pela mesma soma com dia e noite trocados. O script calcula a razão também a partir da base acidente por acidente e para com erro se os dois números não baterem.

## Quanto confiar no 2,92

O intervalo sai de um bootstrap que sorteia trechos inteiros, em vez de acidentes soltos. Acidentes do mesmo trecho se parecem entre si; sortear o trecho deixa o intervalo mais largo e mais honesto. A semente é fixa, então rodar de novo devolve os mesmos números.

O teste de permutação pergunta o que aconteceria se a hora não fizesse diferença dentro do trecho. Embaralhei o rótulo noite ou dia entre os acidentes de cada trecho 10.000 vezes. Nenhum sorteio chegou a uma razão tão afastada de 1 quanto 2,92 ([`resultados/15_teste_permutacao.csv`](resultados/15_teste_permutacao.csv)).

Também quis saber se a lista de trechos perigosos serve para o ano seguinte. A [`sql/13_ranking_ano_seguinte.sql`](sql/13_ranking_ano_seguinte.sql) escolhe os 10 trechos de SP com mais mortes olhando só 2023 e 2024 (8,8% dos 114 trechos com acidente) e mede 2025: eles ficaram com 32,1% das mortes de 2025, contra 36,2% nos anos usados para escolher. Alguma queda é esperada quando o ranking é feito com os mesmos dados que ele mede, e a concentração continuou.

## O retrato do Brasil

A pergunta principal fica nos três corredores, mas a base cobre todas as rodovias federais: 213.497 acidentes e 17.833 mortes de 2023 a 2025, cerca de 16,3 por dia.

A colisão frontal é 6,7% dos acidentes e 31,7% das mortes, com 39,7 mortes a cada 100 acidentes, umas 9 vezes a colisão traseira (4,7). No país, a noite tem 41% dos acidentes e 56% das mortes; são 11,5 mortes a cada 100 acidentes à noite e 6,2 de dia. Os 5% dos 6.245 trechos de 10 km com mais mortes somam 25,1% das mortes. O trecho com mais mortes no Brasil é o mesmo do topo de SP: BR-381, km 80 a 90, na saída da capital, com 49 mortes em 486 acidentes.

Uma regressão logística com todos os acidentes (ajustada com numpy, pelo método de Newton) olha sete condições juntas. Com as outras iguais, a razão de chances de o acidente ter morte é 9,7 no atropelamento, 7,1 na colisão frontal, 2,1 em área rural, 1,6 à noite e 1,5 em pista simples ([`resultados/11_regressao_logistica.csv`](resultados/11_regressao_logistica.csv)). Chuva ou garoa deu 0,74 (0,70 a 0,78), e os dados não dizem por quê.

As outras consultas ficam em [`sql/`](sql/) e as conclusões, do jeito que o script escreve, em [`resultados/conclusoes.md`](resultados/conclusoes.md).

## O que a base da PRF não deixa dizer

A base registra acidentes. Sem o número de veículos que passa em cada hora, não dá para dizer se dirigir à noite causa mais acidentes. O 2,92 mede outra coisa: dado que o acidente aconteceu, quantas mortes ele trouxe.

As mortes são as anotadas pela PRF na ocorrência. Quem morre dias depois, no hospital, pode ficar fora.

A causa é a que o policial escreveu no local. "Transitar na contramão" foi a que mais matou (2.743 mortes), mas o motivo real de cada acidente pode ser outro.

O arquivo por ocorrência não diz se havia caminhão no acidente, então a conta dos corredores vale para todo o tráfego, sem separar por veículo.

As rodovias que cortam Campinas (Anhanguera, Bandeirantes, Dom Pedro I) são estaduais e não estão aqui. A PRF também não publica o nome do trecho da BR-116; separo Dutra e Régis pelo km 240, abaixo dele Dutra e acima Régis.

Em 3.767 a 3.887 acidentes por ano (2023 a 2025) a coluna "pessoas" não bate com a soma de mortos, feridos, ilesos e ignorados, e por isso não uso essa coluna. Os municípios vêm sem acento ("Sao Paulo").

## Escolhas que fiz, e o que deu errado no caminho

A pergunta nasceu em Campinas, mas as estradas da cidade são estaduais e não estão na base. Troquei pelos três corredores federais que saem da região, e deixei isso escrito em vez de forçar o recorte.

A primeira conta que fiz foi a de noite contra dia juntando tudo (3,01). Desconfiei porque ela misturava lugar e horário, e refiz por trecho. Depois testei sem atropelamentos, e a razão caiu para 1,95. Preferi mostrar as três versões a mostrar só a mais forte.

Nas taxas do Brasil uso intervalos de Poisson, que tratam cada morte como independente. Para a pergunta principal troquei pelo bootstrap de trechos, porque os acidentes de um mesmo trecho não são independentes, e o intervalo ficou mais largo.

Na primeira versão eu escrevi que a chance de morte na colisão frontal era "7,1 vezes maior". Estava errado: razão de chances compara a chance de haver morte com a de não haver, e 7,1 nessa escala não equivale a uma probabilidade 7,1 vezes maior. Corrigi o script, o README e o painel.

Nesta revisão o texto gerado mostrava "1,9" para uma razão que o CSV guardava como 1,95, porque em ponto flutuante o 1,95 fica um pouco abaixo de 1,95 e o arredondamento com uma casa descia. Passei as razões para duas casas, e o texto agora repete o CSV.

## Para onde eu levaria a análise

Cruzar com contagens de tráfego por hora (o DNIT publica contagens de volume em postos das BRs) para transformar mortes por acidente em risco por veículo que passa.

Usar o arquivo da PRF agrupado por pessoa, que traz o tipo de veículo, e refazer a pergunta só com acidentes que envolvem caminhão.

Buscar as mortes registradas depois do acidente (Sistema de Informações sobre Mortalidade, do Ministério da Saúde) para medir quanto a base da PRF deixa de fora.

Repetir a conta com os anos anteriores: a página da PRF tem arquivos desde 2007.

## Fonte e licença

[Dados abertos da PRF](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), arquivos "Agrupados por ocorrência" (Datatran) de 2023, 2024, 2025 e 2026. Os três primeiros entram completos; 2026 vai até 31/10/2026 e só aparece na comparação com os mesmos meses de 2025.

A página descreve os dados como publicados "sem restrição de licenças, patentes ou mecanismos de controle", para qualquer pessoa "livremente usá-los, reutilizá-los e redistribuí-los". O rodapé do site aplica a licença Creative Commons Atribuição-SemDerivações 3.0 ao conteúdo do site, sem dizer se ela vale para os arquivos de dados; sigo o texto da seção de dados e o [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm), que garante o reuso livre de dados abertos federais citando a fonte. Fonte: Polícia Rodoviária Federal. Os arquivos brutos ficam fora do repositório, que guarda só resultados agregados.

O código está sob a licença MIT ([LICENSE](LICENSE)).

## Para rodar

Python 3.9 ou mais novo, com pandas, numpy e matplotlib. Baixe os quatro arquivos anuais para `dados/` (PowerShell, na pasta do projeto; os links são os da página da PRF, no Google Drive):

```powershell
mkdir dados
$anos = @{
  "2023" = "1-WO3SfNrwwZ5_l7fRTiwBKRw7mi1-HUq"; "2024" = "14lB0vqMFkaZj8HZ44b0njYgxs9nAN8KO"
  "2025" = "1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR"; "2026" = "1A3IirNm0AzRaSosA1IS94DOVmvKsn0Ol"
}
foreach ($a in $anos.Keys) {
  curl.exe -L -o "dados\datatran$a.zip" "https://drive.usercontent.google.com/download?id=$($anos[$a])&export=download&confirm=t"
}
python -m pip install pandas numpy matplotlib
python -I analise.py
```

Leva cerca de um minuto. O script confere cada arquivo, monta o SQLite, roda `sql/`, ajusta a regressão, faz o bootstrap e a permutação, e reescreve `resultados/`, `graficos/` e `painel.html` (a partir de `painel_modelo.html`). Se a PRF trocar os links, os novos ficam na mesma página.
