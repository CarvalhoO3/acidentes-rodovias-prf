-- Condições do local e do momento: fase do dia, tempo, tipo de pista e se o trecho
-- é urbano ou rural (coluna uso_solo: "Sim" = área urbana). 2023 a 2025.
-- "Ignorado" no tempo fica de fora: não diz nada sobre a condição.
WITH longa AS (
    SELECT uf, mortos, 'Fase do dia' AS fator, fase_dia AS valor FROM acidentes WHERE parcial = 0
    UNION ALL
    SELECT uf, mortos, 'Tempo', condicao_tempo FROM acidentes
     WHERE parcial = 0 AND condicao_tempo <> 'Ignorado'
    UNION ALL
    SELECT uf, mortos, 'Tipo de pista', tipo_pista FROM acidentes WHERE parcial = 0
    UNION ALL
    SELECT uf, mortos, 'Área', CASE uso_solo WHEN 'Sim' THEN 'Urbana' ELSE 'Rural' END
      FROM acidentes WHERE parcial = 0
),
base AS (
    SELECT 'BR' AS escopo, fator, valor, mortos FROM longa
    UNION ALL
    SELECT uf, fator, valor, mortos FROM longa
)
SELECT
    escopo,
    fator,
    valor,
    COUNT(*)                                  AS acidentes,
    SUM(mortos)                               AS mortos,
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2)  AS mortos_por_100
FROM base
GROUP BY escopo, fator, valor
HAVING COUNT(*) >= 30
ORDER BY escopo, fator, mortos_por_100 DESC;
