-- Causas: quais matam mais a cada 100 acidentes (2023 a 2025).
-- "escopo" = 'BR' para o Brasil inteiro, ou a sigla da UF (para o filtro do painel).
-- Só entram combinações com 30 acidentes ou mais; abaixo disso a taxa oscila demais.
WITH base AS (
    SELECT 'BR' AS escopo, causa, mortos FROM acidentes WHERE parcial = 0
    UNION ALL
    SELECT uf, causa, mortos FROM acidentes WHERE parcial = 0
)
SELECT
    escopo,
    causa,
    COUNT(*)                                  AS acidentes,
    SUM(mortos > 0)                           AS acidentes_com_morte,
    SUM(mortos)                               AS mortos,
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2)  AS mortos_por_100
FROM base
GROUP BY escopo, causa
HAVING COUNT(*) >= 30
ORDER BY escopo, mortos DESC;
