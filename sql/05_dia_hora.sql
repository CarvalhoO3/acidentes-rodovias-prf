-- Quando: dia da semana x faixa de 3 horas, 2023 a 2025.
-- dia_semana sai da data (0 = domingo ... 6 = sábado); faixa = hora inteira dividida por 3
-- (0 = 0h a 2h59, 1 = 3h a 5h59, ..., 7 = 21h a 23h59).
WITH base AS (
    SELECT 'BR' AS escopo, dia_semana, hora / 3 AS faixa, mortos FROM acidentes WHERE parcial = 0
    UNION ALL
    SELECT uf, dia_semana, hora / 3, mortos FROM acidentes WHERE parcial = 0
)
SELECT
    escopo,
    dia_semana,
    faixa,
    COUNT(*)                                  AS acidentes,
    SUM(mortos)                               AS mortos,
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2)  AS mortos_por_100
FROM base
GROUP BY escopo, dia_semana, faixa
ORDER BY escopo, dia_semana, faixa;
