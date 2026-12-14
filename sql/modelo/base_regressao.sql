-- Base da regressão logística (uma linha por acidente, 2023 a 2025), lida pelo analise.py.
-- Não vira CSV: é a tabela de entrada do modelo, com as variáveis já em 0 e 1.
-- Resposta: teve_morte = 1 quando o acidente teve pelo menos uma morte.
-- Cada variável compara com uma referência: noite x dia, fim de semana x dias úteis,
-- pista simples x dupla ou múltipla, rural x urbana, chuva ou garoa x outros tempos,
-- e os tipos de acidente x todos os outros tipos.
SELECT
    (mortos > 0)                                                AS teve_morte,
    (hora >= 18 OR hora < 6)                                    AS noite,
    (dia_semana IN (0, 6))                                      AS fim_de_semana,
    (tipo_pista = 'Simples')                                    AS pista_simples,
    (uso_solo <> 'Sim')                                         AS rural,
    (condicao_tempo IN ('Chuva', 'Garoa/Chuvisco'))             AS chuva,
    (tipo = 'Colisão frontal')                                  AS colisao_frontal,
    (tipo = 'Atropelamento de Pedestre')                        AS atropelamento
FROM acidentes
WHERE parcial = 0;
