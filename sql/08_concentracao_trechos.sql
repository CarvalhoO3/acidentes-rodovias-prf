-- Concentração: que parte das mortes acontece nos trechos de 10 km mais letais?
-- Responde "dá para priorizar?": se poucos trechos somam muitas mortes, sim.
-- Calcula para o Brasil e para SP a parte das mortes nos 1%, 5% e 10% de trechos com mais mortes
-- (entre os trechos com pelo menos um acidente; registros com BR 0, sem rodovia informada, ficam de fora).
WITH trecho AS (
    SELECT uf, br, CAST(km / 10 AS INTEGER) * 10 AS km_inicio, SUM(mortos) AS mortos
    FROM acidentes
    WHERE parcial = 0 AND km IS NOT NULL AND br > 0
    GROUP BY uf, br, km_inicio
),
escopos AS (
    SELECT 'BR' AS escopo, mortos FROM trecho
    UNION ALL
    SELECT 'SP', mortos FROM trecho WHERE uf = 'SP'
),
ordenado AS (
    SELECT escopo, mortos,
           ROW_NUMBER() OVER (PARTITION BY escopo ORDER BY mortos DESC) AS posicao,
           COUNT(*)     OVER (PARTITION BY escopo)                      AS trechos,
           SUM(mortos)  OVER (PARTITION BY escopo)                      AS mortos_total
    FROM escopos
)
SELECT
    escopo,
    MAX(trechos)                                                        AS trechos,
    MAX(mortos_total)                                                   AS mortos,
    SUM(mortos > 0)                                                     AS trechos_com_morte,
    ROUND(100.0 * SUM(CASE WHEN posicao <= trechos * 0.01 THEN mortos END) / MAX(mortos_total), 1) AS pct_mortos_top1,
    ROUND(100.0 * SUM(CASE WHEN posicao <= trechos * 0.05 THEN mortos END) / MAX(mortos_total), 1) AS pct_mortos_top5,
    ROUND(100.0 * SUM(CASE WHEN posicao <= trechos * 0.10 THEN mortos END) / MAX(mortos_total), 1) AS pct_mortos_top10
FROM ordenado
GROUP BY escopo
ORDER BY escopo;
