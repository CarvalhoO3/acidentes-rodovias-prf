-- Acidentes e mortes por estado (UF), 2023 a 2025.
-- Volume e gravidade contam histórias diferentes: um estado pode ter poucos
-- acidentes e, mesmo assim, muitas mortes a cada 100.
SELECT
    uf,
    COUNT(*)                                                        AS acidentes,
    SUM(mortos)                                                     AS mortos,
    SUM(feridos_graves)                                             AS feridos_graves,
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2)                        AS mortos_por_100,
    ROUND(100.0 * SUM(mortos) / SUM(SUM(mortos)) OVER (), 2)        AS pct_mortos_brasil
FROM acidentes
WHERE parcial = 0
GROUP BY uf
ORDER BY mortos DESC;
