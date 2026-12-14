-- Todos os trechos de 10 km com pelo menos um acidente, 2023 a 2025, para o desenho
-- "a estrada" do painel (cada BR vira uma faixa e cada trecho, uma barra na posição do km).
-- Sem ranking: o 07_trechos.sql é que ordena.
SELECT
    uf,
    br,
    CAST(km / 10 AS INTEGER) * 10   AS km_inicio,
    COUNT(*)                        AS acidentes,
    SUM(mortos)                     AS mortos
FROM acidentes
WHERE parcial = 0 AND km IS NOT NULL AND br > 0
GROUP BY uf, br, km_inicio
ORDER BY uf, br, km_inicio;
