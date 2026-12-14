-- Trechos mais letais: BR + UF + faixa de 10 km (ex.: BR-116 em SP, km 220 a 229,9).
-- Ordena pelo total de mortes em 2023 a 2025 e guarda as 30 primeiras de cada escopo
-- ('BR' = ranking nacional; sigla = ranking dentro da UF).
-- mortos_2023/2024/2025 e acidentes_com_morte mostram se o trecho mata todo ano ou se foi
-- um caso isolado (um único acidente grave pode pôr um trecho no topo).
-- municipio = cidade com mais acidentes dentro do trecho, só para localizar no mapa.
-- Registros com BR 0 (sem rodovia informada) ficam de fora.
WITH trecho AS (
    SELECT
        uf, br,
        CAST(km / 10 AS INTEGER) * 10                 AS km_inicio,
        COUNT(*)                                      AS acidentes,
        SUM(mortos)                                   AS mortos,
        SUM(feridos_graves)                           AS feridos_graves,
        SUM(mortos > 0)                               AS acidentes_com_morte,
        SUM(CASE WHEN ano = 2023 THEN mortos END)     AS mortos_2023,
        SUM(CASE WHEN ano = 2024 THEN mortos END)     AS mortos_2024,
        SUM(CASE WHEN ano = 2025 THEN mortos END)     AS mortos_2025,
        SUM(hora >= 18 OR hora < 6)                   AS acidentes_noite
    FROM acidentes
    WHERE parcial = 0 AND km IS NOT NULL AND br > 0
    GROUP BY uf, br, km_inicio
),
cidade AS (
    SELECT uf, br, km_inicio, municipio,
           ROW_NUMBER() OVER (PARTITION BY uf, br, km_inicio
                              ORDER BY COUNT(*) DESC, municipio) AS ordem
    FROM (SELECT uf, br, CAST(km / 10 AS INTEGER) * 10 AS km_inicio, municipio
            FROM acidentes WHERE parcial = 0 AND km IS NOT NULL AND br > 0)
    GROUP BY uf, br, km_inicio, municipio
),
ranking AS (
    SELECT 'BR' AS escopo, t.*,
           ROW_NUMBER() OVER (ORDER BY t.mortos DESC, t.acidentes DESC) AS posicao
      FROM trecho t
    UNION ALL
    SELECT t.uf, t.*,
           ROW_NUMBER() OVER (PARTITION BY t.uf ORDER BY t.mortos DESC, t.acidentes DESC)
      FROM trecho t
)
SELECT
    r.escopo, r.posicao, r.uf, r.br, r.km_inicio, c.municipio,
    r.acidentes, r.acidentes_com_morte, r.mortos, r.feridos_graves,
    ROUND(100.0 * r.mortos / r.acidentes, 2)          AS mortos_por_100,
    COALESCE(r.mortos_2023, 0)                        AS mortos_2023,
    COALESCE(r.mortos_2024, 0)                        AS mortos_2024,
    COALESCE(r.mortos_2025, 0)                        AS mortos_2025,
    ROUND(100.0 * r.acidentes_noite / r.acidentes, 1) AS pct_acidentes_noite
FROM ranking r
JOIN cidade c
  ON c.uf = r.uf AND c.br = r.br AND c.km_inicio = r.km_inicio AND c.ordem = 1
WHERE r.posicao <= 30
ORDER BY r.escopo, r.posicao;
