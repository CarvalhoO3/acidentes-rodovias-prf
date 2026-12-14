-- Tipos de acidente (colisão frontal, atropelamento...): volume e gravidade, 2023 a 2025.
-- Mesmo formato de 03_causas.sql: escopo 'BR' ou UF, mínimo de 30 acidentes.
WITH base AS (
    SELECT 'BR' AS escopo, tipo, mortos FROM acidentes WHERE parcial = 0
    UNION ALL
    SELECT uf, tipo, mortos FROM acidentes WHERE parcial = 0
)
SELECT
    escopo,
    tipo,
    COUNT(*)                                  AS acidentes,
    SUM(mortos > 0)                           AS acidentes_com_morte,
    SUM(mortos)                               AS mortos,
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2)  AS mortos_por_100
FROM base
GROUP BY escopo, tipo
HAVING COUNT(*) >= 30
ORDER BY escopo, mortos DESC;
