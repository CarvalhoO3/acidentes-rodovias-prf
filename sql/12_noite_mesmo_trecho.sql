-- Pergunta principal do projeto: nos corredores federais que saem da região de Campinas
-- (Fernão Dias, Dutra e Régis Bittencourt, só a parte paulista), um acidente à noite termina
-- com mais mortes que um acidente de dia NO MESMO trecho de 10 km?
-- Comparar dentro do trecho tira da conta a diferença entre lugares (serra, travessia urbana,
-- pista simples): cada trecho é comparado com ele mesmo.
-- Uma linha por corredor e trecho, 2023 a 2025. Noite = 18h às 6h.
-- O analise.py junta as linhas numa razão de Mantel-Haenszel (noite x dia dentro de cada trecho).
-- As colunas de janela mostram a posição do trecho no corredor e a soma acumulada das mortes.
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
