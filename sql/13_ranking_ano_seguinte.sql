-- O ranking de trechos se repete no ano seguinte, ou é sorte de um ano ruim?
-- Escolho os trechos de 10 km de SP olhando só 2023 e 2024 e meço quanto das mortes de 2025
-- caiu neles. O desempate usa só BR e km, para 2025 não entrar na escolha.
WITH trecho AS (
    SELECT
        br,
        CAST(km / 10 AS INTEGER) * 10                                AS km_inicio,
        SUM(CASE WHEN ano IN (2023, 2024) THEN mortos ELSE 0 END)    AS mortos_2023_2024,
        SUM(CASE WHEN ano = 2025 THEN mortos ELSE 0 END)             AS mortos_2025
    FROM acidentes
    WHERE parcial = 0 AND uf = 'SP' AND km IS NOT NULL AND br > 0
    GROUP BY br, km_inicio
),
ranking AS (
    SELECT
        br, km_inicio, mortos_2023_2024, mortos_2025,
        ROW_NUMBER() OVER (ORDER BY mortos_2023_2024 DESC, br, km_inicio) AS posicao,
        COUNT(*)          OVER ()                                         AS trechos,
        SUM(mortos_2025)  OVER ()                                         AS mortos_2025_sp,
        SUM(mortos_2023_2024) OVER ()                                     AS mortos_2023_2024_sp
    FROM trecho
)
SELECT
    posicao,
    br,
    km_inicio,
    mortos_2023_2024,
    mortos_2025,
    trechos,
    ROUND(100.0 * SUM(mortos_2023_2024) OVER (ORDER BY posicao) / mortos_2023_2024_sp, 1) AS pct_acum_mortes_2023_2024,
    ROUND(100.0 * SUM(mortos_2025)      OVER (ORDER BY posicao) / mortos_2025_sp, 1)      AS pct_acum_mortes_2025
FROM ranking
WHERE posicao <= 10
ORDER BY posicao;
