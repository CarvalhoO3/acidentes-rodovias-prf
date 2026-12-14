-- Corredores federais que ligam a região de Campinas ao resto do país, dentro de SP:
-- BR-381 (Fernão Dias, rumo a Belo Horizonte) e BR-116 (Dutra rumo ao Rio e Régis Bittencourt rumo ao Sul).
-- As rodovias que cortam Campinas (Anhanguera, Bandeirantes, Dom Pedro) são estaduais e não estão nesta base.
-- Para cada corredor e faixa de 3 horas: acidentes, mortes e mortes a cada 100 acidentes, 2023 a 2025.
WITH corredor AS (
    SELECT
        CASE
            WHEN br = 381 THEN 'BR-381 Fernão Dias'
            WHEN br = 116 AND km < 240 THEN 'BR-116 Dutra'
            WHEN br = 116 THEN 'BR-116 Régis Bittencourt'
        END                                   AS corredor,
        hora / 3                              AS faixa,
        mortos
    FROM acidentes
    WHERE parcial = 0 AND uf = 'SP' AND br IN (116, 381)
)
SELECT
    corredor,
    faixa,
    COUNT(*)                                  AS acidentes,
    SUM(mortos)                               AS mortos,
    ROUND(100.0 * SUM(mortos) / COUNT(*), 2)  AS mortos_por_100,
    ROUND(100.0 * SUM(mortos) / SUM(SUM(mortos)) OVER (PARTITION BY corredor), 1) AS pct_mortes_corredor
FROM corredor
GROUP BY corredor, faixa
ORDER BY corredor, faixa;
