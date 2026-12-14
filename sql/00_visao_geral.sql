-- Visão geral por ano: quantos acidentes, quantos mataram e quantas mortes.
-- "mortos_por_100" = mortes a cada 100 acidentes, o indicador de gravidade usado em todo o projeto.
-- 2026 vai separado e marcado como parcial (só até o último mês publicado).
-- A última linha soma 2023 a 2025, os três anos completos que entram nas outras consultas.
SELECT
    CAST(ano AS TEXT)                                   AS periodo,
    MAX(parcial)                                        AS parcial,
    MIN(data)                                           AS primeira_data,
    MAX(data)                                           AS ultima_data,
    COUNT(*)                                            AS acidentes,
    SUM(mortos > 0)                                     AS acidentes_com_morte,
    SUM(mortos)                                         AS mortos,
    SUM(feridos_graves)                                 AS feridos_graves,
    SUM(feridos_leves)                                  AS feridos_leves,
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2)            AS mortos_por_100,
    ROUND(100.0 * SUM(mortos > 0) / COUNT(*), 2)        AS pct_acidentes_com_morte
FROM acidentes
GROUP BY ano
UNION ALL
SELECT
    '2023-2025', 0, MIN(data), MAX(data),
    COUNT(*), SUM(mortos > 0), SUM(mortos), SUM(feridos_graves), SUM(feridos_leves),
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2),
    ROUND(100.0 * SUM(mortos > 0) / COUNT(*), 2)
FROM acidentes
WHERE parcial = 0;
