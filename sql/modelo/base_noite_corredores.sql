-- Base do teste de permutação e da conta sem atropelamentos (uma linha por acidente),
-- lida pelo analise.py. Mesmo recorte de sql/12_noite_mesmo_trecho.sql.
SELECT
    CASE
        WHEN br = 381 THEN 'BR-381 Fernão Dias'
        WHEN km < 240 THEN 'BR-116 Dutra'
        ELSE 'BR-116 Régis Bittencourt'
    END                                     AS corredor,
    CAST(km / 10 AS INTEGER) * 10           AS km_inicio,
    (hora >= 18 OR hora < 6)                AS noite,
    mortos,
    (tipo = 'Atropelamento de Pedestre')    AS atropelamento
FROM acidentes
WHERE parcial = 0 AND uf = 'SP' AND br IN (116, 381) AND km IS NOT NULL;
