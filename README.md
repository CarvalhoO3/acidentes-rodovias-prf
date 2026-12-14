# Batida de frente é 6,7% dos acidentes nas rodovias federais e 31,7% das mortes

Português | [English](README.en.md)

De 2023 a 2025 a Polícia Rodoviária Federal registrou 213.497 acidentes nas BRs e 17.833 mortes, cerca de 16,3 por dia. A colisão frontal aparece pouco na lista de ocorrências, mas mata 39,7 pessoas a cada 100 acidentes, umas 9 vezes a colisão traseira (4,7), que é o tipo mais comum. O relógio pesa quase tanto quanto o tipo de batida: entre 18h e 6h acontecem 41% dos acidentes e 56% das mortes. Em São Paulo, 10 trechos de 10 km somam 240 das 680 mortes nas rodovias federais do estado, ou 35,3%.

O [painel](https://carvalhoo3.github.io/acidentes-rodovias-prf/painel.html) abre com o Brasil inteiro e troca tudo para um estado no filtro do alto, inclusive o desenho de cada BR em trechos de 10 km.

![Topo do painel: a colisão frontal passa de 6,7% dos acidentes para 31,7% das mortes](graficos/painel.png)

A régua usada em todo o projeto é "mortes a cada 100 acidentes". Ela separa o acidente que acontece muito do acidente que mata quando acontece.

## Depois das 18h

À noite são 11,5 mortes a cada 100 acidentes. De dia, 6,2. Os intervalos de 95% (aproximação de Poisson) vão de 11,3 a 11,8 e de 6,0 a 6,3. Eles não se encostam, então a diferença de 1,9 vez é maior que a oscilação do acaso.

O pior horário com pelo menos 500 acidentes é sexta-feira, de 3h a 6h, com 16,3 mortes a cada 100. Sábado e domingo juntos ficam com 38% das mortes.

A noite também coincide com outras condições ruins. Pista simples tem 12,0 mortes a cada 100 acidentes, contra 5,1 na dupla; área rural, 10,9, contra 4,8 na urbana. Para separar um efeito do outro, rodei uma regressão logística (mais abaixo).

## Dez pedaços de estrada

Os 6.245 trechos de 10 km com algum acidente não pesam igual. Os 5% com mais mortes respondem por 25,1% das mortes do país; o 1% do topo, por 8,1%. O trecho com mais mortes no Brasil foi a BR-381 em São Paulo, do km 80 ao 90, na saída da capital pela Fernão Dias: 49 mortes em 486 acidentes.

Em São Paulo o recorte aperta mais. Dos 10 trechos com mais mortes, 9 são da BR-116, e os 10 tiveram morte em cada um dos três anos, o que afasta a ideia de um desastre isolado. Atropelamento responde por 36% das mortes no estado, e 64% delas acontecem entre 18h e 6h.

A conta de concentração está em [`sql/08_concentracao_trechos.sql`](sql/08_concentracao_trechos.sql). Uma CTE agrupa os acidentes em trechos, `ROW_NUMBER()` numera os trechos por mortes e `SUM() OVER (PARTITION BY ...)` dá o total de cada recorte, para o Brasil e para SP na mesma consulta:

```sql
WITH trecho AS (
    SELECT uf, br, CAST(km / 10 AS INTEGER) * 10 AS km_inicio, SUM(mortos) AS mortos
    FROM acidentes
    WHERE parcial = 0 AND km IS NOT NULL AND br > 0
    GROUP BY uf, br, km_inicio
),
escopos AS (
    SELECT 'BR' AS escopo, mortos FROM trecho
    UNION ALL
    SELECT 'SP', mortos FROM trecho WHERE uf = 'SP'
),
ordenado AS (
    SELECT escopo, mortos,
           ROW_NUMBER() OVER (PARTITION BY escopo ORDER BY mortos DESC) AS posicao,
           COUNT(*)     OVER (PARTITION BY escopo)                      AS trechos,
           SUM(mortos)  OVER (PARTITION BY escopo)                      AS mortos_total
    FROM escopos
)
SELECT
    escopo,
    MAX(trechos)                                                        AS trechos,
    MAX(mortos_total)                                                   AS mortos,
    SUM(mortos > 0)                                                     AS trechos_com_morte,
    ROUND(100.0 * SUM(CASE WHEN posicao <= trechos * 0.01 THEN mortos END) / MAX(mortos_total), 1) AS pct_mortos_top1,
    ROUND(100.0 * SUM(CASE WHEN posicao <= trechos * 0.05 THEN mortos END) / MAX(mortos_total), 1) AS pct_mortos_top5,
    ROUND(100.0 * SUM(CASE WHEN posicao <= trechos * 0.10 THEN mortos END) / MAX(mortos_total), 1) AS pct_mortos_top10
FROM ordenado
GROUP BY escopo
ORDER BY escopo;
```

As outras consultas estão na pasta [`sql/`](sql/). A [`07_trechos.sql`](sql/07_trechos.sql) faz o ranking dos 30 piores trechos do Brasil e de cada estado, e a [`09_corredores_sp.sql`](sql/09_corredores_sp.sql) separa Fernão Dias, Dutra e Régis por faixa de horário.

## Cada fator com os outros parados

A regressão logística pega cada acidente de 2023 a 2025, pergunta "teve morte ou não?" e olha sete condições ao mesmo tempo. Fiz o ajuste com numpy, pelo método de Newton, com intervalo de 95% para cada fator ([`resultados/11_regressao_logistica.csv`](resultados/11_regressao_logistica.csv)).

Com as outras condições iguais, a razão de chances de morte é 9,7 no atropelamento e 7,1 na colisão frontal (comparados aos outros tipos), 2,1 em área rural, 1,6 à noite e 1,5 em pista simples. A noite continua pesando mesmo descontadas a pista e a área. Chuva ou garoa deu 0,74, com intervalo de 0,70 a 0,78: o acidente na chuva teve chance menor de morte, e os dados não dizem por quê.

Na primeira versão eu escrevi que a chance de morte era "7,1 vezes maior" na colisão frontal. Estava errado: a razão de chances compara a chance de haver morte com a de não haver, e 7,1 nessa escala não equivale a uma probabilidade 7,1 vezes maior. Corrigi o texto no `analise.py` (que escreve as conclusões), no README e no painel. Na mesma revisão troquei "26ª maior taxa entre as UFs" por "2ª menor taxa" para São Paulo (4,8 mortes a cada 100 acidentes): é a mesma posição, dita de um jeito que se entende de primeira.

## O que a base da PRF não mostra

A PRF conta as mortes registradas na ocorrência. Quem morre dias depois, no hospital, pode ficar fora.

A causa principal é a que o policial anotou no local. "Transitar na contramão" foi a que mais matou em número (2.743 mortes), e "pedestre andava na pista" teve a maior taxa entre as causas com 1.000 acidentes ou mais (41,9 a cada 100). Isso descreve o registro; o motivo real de cada acidente pode ser outro.

Um desastre isolado bagunça o ranking. O trecho da BR-116 em Minas, do km 280 ao 290 (Teófilo Otoni), tem 41 mortes em 47 acidentes, 38 delas em 2024; em 2023 e 2025 foram 3. Por isso a tabela do painel mostra as mortes de cada ano.

Taxa com poucas ocorrências oscila muito. Causas, tipos e condições só entram com 30 acidentes ou mais no recorte, e no mapa de calor do painel os quadrados com menos de 30 aparecem listrados.

Cerca de 170 acidentes por ano vêm sem número de rodovia (BR 0): contam nos totais e ficam fora dos trechos. Em cerca de 3.800 acidentes por ano a coluna "pessoas" não bate com a soma de mortos, feridos, ilesos e ignorados, e por isso deixei essa coluna de lado. Os municípios vêm sem acento, como a PRF publica ("Sao Paulo").

Duas ausências mexem com a leitura para Campinas. Anhanguera, Bandeirantes e Dom Pedro I são estaduais e não estão nesta base. E o arquivo por ocorrência não diz se havia caminhão no acidente, então a sugestão para transportadoras vale para quem roda nesses trechos, sem separar por veículo.

## Para quem roda na Fernão Dias e na Dutra

A Fernão Dias (BR-381), a Dutra e a Régis (BR-116) somaram 579 mortes em SP, 85% do estado. Nesses corredores, 69% das mortes foram entre 18h e 6h, com 7,8 mortes a cada 100 acidentes à noite contra 2,6 de dia. A faixa mais letal é de 3h a 6h (10,0).

Para a fiscalização, os dados apontam os 10 trechos do estado, começando pela BR-381 do km 80 ao 90, no horário de 18h a 6h e com atenção ao pedestre.

Para uma transportadora que sai de Campinas, a Fernão Dias leva ao Sul de Minas e a BH, e a Dutra ao Vale do Paraíba e ao Rio. Os números sustentam programar essas viagens para o dia quando der e tratar a madrugada como a janela de maior risco. Os três trechos que mais pesam são a BR-381 do km 80 ao 90, em São Paulo (49 mortes), a Dutra do km 220 ao 230, em Guarulhos (44), e a Régis do km 280 ao 290, em Embu das Artes (21).

As conclusões completas, como o script escreve, ficam em [`resultados/conclusoes.md`](resultados/conclusoes.md). Uma delas: de janeiro a outubro de 2026 houve 2,8% mais acidentes e 3,4% mais mortes que nos mesmos meses de 2025.

## De onde vêm os dados

[Dados abertos da PRF](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), arquivo "Agrupados por ocorrência" (Datatran), um por ano. Cada linha é um acidente, com data, hora, UF, BR, km, município, causa, tipo, condições e contagem de vítimas. Usei 2023, 2024 e 2025 completos; o arquivo de 2026, que vai até 31/10/2026, só entra na comparação com os mesmos meses de 2025.

A página da PRF diz que os dados são publicados "sem restrição de licenças, patentes ou mecanismos de controle" e que qualquer pessoa pode "livremente usá-los, reutilizá-los e redistribuí-los". Como dado aberto do governo federal, seguem o [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (art. 2º, III, e art. 3º, IV): reuso livre, citando a fonte. Fonte citada: Polícia Rodoviária Federal.

Os arquivos vêm em CSV latin1, separado por ponto e vírgula, com vírgula decimal no km. O `analise.py` lê só as colunas usadas e monta um banco SQLite em `dados/`, que fica fora do Git.

## Refazer a conta

Com Python 3.9 ou mais novo, pandas, numpy e matplotlib (`python -m pip install pandas numpy matplotlib`), baixe os 4 arquivos anuais para `dados/` (PowerShell, na pasta do projeto). Os links são os da página da PRF, hospedados no Google Drive:

```powershell
mkdir dados
$anos = @{
  "2023" = "1-WO3SfNrwwZ5_l7fRTiwBKRw7mi1-HUq"; "2024" = "14lB0vqMFkaZj8HZ44b0njYgxs9nAN8KO"
  "2025" = "1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR"; "2026" = "1A3IirNm0AzRaSosA1IS94DOVmvKsn0Ol"
}
foreach ($a in $anos.Keys) {
  curl.exe -L -o "dados\datatran$a.zip" "https://drive.usercontent.google.com/download?id=$($anos[$a])&export=download&confirm=t"
}
python -I analise.py
```

Se a PRF trocar os arquivos, os links novos ficam na mesma página, em "Agrupados por ocorrência". O script leva cerca de 2 minutos, imprime a conferência de cada ano e refaz `resultados/`, `graficos/` e `painel.html` a partir de `painel_modelo.html`. Se o `-I` der "No module named pandas", rode sem ele.

O painel é HTML, CSS e JavaScript sem biblioteca, com os dados agregados embutidos em JSON. As mesmas figuras estão em `graficos/` como PNG.
