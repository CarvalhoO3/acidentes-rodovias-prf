-- Comparação justa com o ano parcial: os mesmos meses de 2025 e de 2026
-- (de janeiro até o último mês publicado de 2026), mês a mês.
WITH ultimo_mes AS (
    SELECT MAX(mes) AS mes FROM acidentes WHERE parcial = 1
)
SELECT
    ano,
    mes,
    COUNT(*)                                  AS acidentes,
    SUM(mortos)                               AS mortos,
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2)  AS mortos_por_100
FROM acidentes
WHERE ano IN (2025, 2026)
  AND mes <= (SELECT mes FROM ultimo_mes)
GROUP BY ano, mes
ORDER BY ano, mes;
