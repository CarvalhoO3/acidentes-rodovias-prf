# Acidentes nas rodovias federais: onde e quando matam mais

Português | [English](README.en.md)

**Pergunta:** onde, quando e por que os acidentes nas rodovias federais matam mais, e o que priorizar em São Paulo?

**Resultado em 30 segundos** (213.497 acidentes de 2023 a 2025):

- A colisão frontal é só 6,7% dos acidentes, mas responde por **31,7% das mortes**.
- Entre 18h e 6h acontecem 41% dos acidentes e 56% das mortes: 11,5 mortes a cada 100 acidentes à noite, contra 6,2 de dia.
- Em São Paulo, só 10 trechos de 10 km concentram **35,3% das mortes** nas rodovias federais do estado (240 de 680).

**[Ver o painel](https://carvalhoo3.github.io/acidentes-rodovias-prf/painel.html)**

![Topo do painel: a colisão frontal passa de 6,7% dos acidentes para 31,7% das mortes](graficos/painel.png)

Projeto de portfólio de análise de dados com os dados abertos da Polícia Rodoviária Federal (PRF): 213.497 acidentes de 2023 a 2025, com SQL, Python, uma regressão logística e um painel interativo.

## Pergunta de negócio

Onde, quando e por que os acidentes nas rodovias federais matam mais, e o que priorizar em São Paulo?

1. Que tipo de acidente e que causa matam mais.
2. Em que dia da semana e horário.
3. Em que condições (tipo de pista, área rural ou urbana, fase do dia, tempo).
4. Juntando tudo num modelo, o que mais aumenta a chance de morte.
5. Em que estados e em que trechos de 10 km as mortes se concentram.
6. O que fazer em São Paulo: fiscalização e transportadoras da região de Campinas.

A medida principal é **mortes a cada 100 acidentes**: mostra o quanto cada tipo de acidente mata quando acontece.

## Dados

- **Fonte:** [Dados abertos da PRF](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), arquivo "Agrupados por ocorrência" (Datatran), um por ano. Cada linha é um acidente, com data, hora, UF, BR, km, município, causa, tipo, condições e contagem de vítimas.
- **Licença:** dados abertos. A [página de dados abertos da PRF](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf) diz que eles são publicados "sem restrição de licenças, patentes ou mecanismos de controle" e que qualquer pessoa pode "livremente usá-los, reutilizá-los e redistribuí-los". Como dado aberto do governo federal, seguem o [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (art. 2º, III, e art. 3º, IV): reuso livre, citando a fonte. Fonte citada: Polícia Rodoviária Federal.
- **Período:** 2023, 2024 e 2025 completos. O arquivo de 2026 vai até 31/10/2026 e entra só numa comparação com os mesmos meses de 2025.
- **Formato:** CSV em latin1, separado por ponto e vírgula, com vírgula decimal no km. O `analise.py` lê só as colunas usadas e monta um banco SQLite em `dados/` (fora do Git).

## O que foi feito

O `analise.py` confere os dados, monta o banco, roda as consultas da pasta `sql/` e salva cada resultado em `resultados/`:

- `00_visao_geral.sql`: acidentes, mortes e feridos por ano e no período.
- `01_mesmo_periodo_2025_2026.sql`: 2026 contra os mesmos meses de 2025.
- `02_uf.sql`: totais por estado, com a parte de cada um nas mortes do país (função de janela).
- `03_causas.sql` e `04_tipos.sql`: causas e tipos de acidente, no Brasil e em cada estado.
- `05_dia_hora.sql`: dia da semana × faixa de 3 horas.
- `06_condicoes.sql`: fase do dia, tempo, tipo de pista e área.
- `07_trechos.sql`: os 30 trechos de 10 km com mais mortes, no Brasil e em cada estado.
- `08_concentracao_trechos.sql`: quanto das mortes cabe no 1%, 5% e 10% de trechos mais letais.
- `09_corredores_sp.sql`: Fernão Dias, Dutra e Régis Bittencourt em SP, por faixa de horário.
- `10_trechos_todos.sql`: todos os trechos com acidente, para o desenho "a estrada" do painel.
- `modelo/base_regressao.sql`: uma linha por acidente, base da regressão logística.

## SQL em destaque

Ranking de trechos por estado, com CTE (`WITH`) e função de janela (`ROW_NUMBER() OVER (PARTITION BY ...)`). Arquivo completo em [`sql/07_trechos.sql`](sql/07_trechos.sql), executado pelo `analise.py`.

O `07_trechos.sql` agrupa os acidentes em trechos de 10 km e numera os trechos de cada estado pelo total de mortes. O mesmo trecho entra duas vezes: no ranking do Brasil e no do seu estado.

```sql
WITH trecho AS (
    SELECT uf, br,
           CAST(km / 10 AS INTEGER) * 10 AS km_inicio,
           COUNT(*)                      AS acidentes,
           SUM(mortos)                   AS mortos
    FROM acidentes
    WHERE parcial = 0 AND km IS NOT NULL AND br > 0
    GROUP BY uf, br, km_inicio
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
SELECT * FROM ranking WHERE posicao <= 30;
```

(Versão resumida; a consulta completa também traz mortes por ano, feridos graves, a parte dos acidentes à noite e o município de cada trecho.)

## Estatística em Python

- **Regressão logística** (`resultados/11_regressao_logistica.csv`): para cada acidente, a pergunta é "teve morte ou não?". O modelo olha sete condições ao mesmo tempo (atropelamento, colisão frontal, área rural, noite, pista simples, fim de semana, chuva) e dá, para cada uma, a razão de chances de morte quando as outras ficam iguais. A razão de chances compara a chance de haver morte com a de não haver; um valor de 7,1 não quer dizer uma probabilidade de morte 7,1 vezes maior. Foi feito com numpy (método de Newton), com intervalo de 95% para cada resultado.
- **Intervalos de confiança** para as taxas (aproximação de Poisson), para saber se uma diferença, como noite contra dia, é maior que o acaso.

## Cuidados nas contas

- **Mortes registradas no local.** A PRF conta as mortes que registra na ocorrência; quem morre depois, no hospital, pode não entrar.
- **Causa é a do policial.** A causa principal vem do registro feito no local. Mostra associação, não prova o motivo.
- **Um acidente grave mexe no ranking.** O trecho BR-116/MG, km 280 a 290 (Teófilo Otoni) tem 41 mortes em 47 acidentes, 38 delas em 2024, quase todas de um único desastre; em 2023 e 2025 foram 3. Por isso a tabela do painel traz as mortes de cada ano.
- **Taxas com poucos casos oscilam.** Causas, tipos e condições entram com 30 acidentes ou mais no recorte; no mapa de calor do painel, quadrados com menos de 30 acidentes aparecem listrados.
- **BR 0.** Cerca de 170 acidentes por ano vêm sem número de rodovia (BR 0). Entram nos totais, mas ficam fora dos trechos.
- **Total de pessoas.** Em cerca de 3.800 acidentes por ano, a coluna "pessoas" não bate com a soma de mortos, feridos, ilesos e ignorados. Essa coluna não é usada.
- **Município sem acento**, como vem da PRF (ex.: "Sao Paulo").
- **Rodovias estaduais ficam de fora.** Anhanguera, Bandeirantes e Dom Pedro I, as principais de Campinas, são estaduais e não estão nesta base.
- **Sem tipo de veículo.** O arquivo por ocorrência não diz se havia caminhão no acidente; a recomendação para transportadoras vale para quem roda nesses trechos, sem separar por veículo.

## Conclusões

Números gerados pelo `analise.py` (também em `resultados/conclusoes.md`):

<!-- CONCLUSOES:INICIO -->
1. Tamanho: de 2023 a 2025 a PRF registrou 213.497 acidentes nas rodovias federais, com 17.833 mortes (cerca de 16,3 por dia) e 59.348 feridos graves. Foram 8,35 mortes a cada 100 acidentes, e 7,2% dos acidentes tiveram pelo menos uma morte. De janeiro a outubro de 2026, houve 2,8% mais acidentes e 3,4% mais mortes que nos mesmos meses de 2025.
2. Tipo de acidente: a colisão frontal é 6,7% dos acidentes, mas responde por 31,7% das mortes. Ela mata 39,7 pessoas a cada 100 acidentes, cerca de 9 vezes a colisão traseira (4,7), o tipo mais comum. Atropelamento de pedestre vem logo depois, com 29,4 mortes a cada 100.
3. Causa: a que mais matou em número foi "Transitar na contramão" (2.743 mortes). Entre as causas com 1.000 acidentes ou mais, a de maior taxa é "Pedestre andava na pista" (41,9 mortes a cada 100). Velocidade incompatível teve 10,9 e álcool, 5,3. A causa vem do registro do policial e indica associação, não prova a causa.
4. Quando: entre 18h e 6h acontecem 41% dos acidentes e 56% das mortes. À noite são 11,5 mortes a cada 100 acidentes, contra 6,2 de dia (1,9 vezes; intervalos de 95% de 11,3 a 11,8 e 6,0 a 6,3, sem sobreposição). O horário mais letal com 500 acidentes ou mais é sexta-feira, 3h a 6h (16,3 a cada 100). Sábado e domingo concentram 38% das mortes.
5. Onde: pista simples tem 12,0 mortes a cada 100 acidentes, contra 5,1 na dupla; área rural, 10,9, contra 4,8 na urbana. Os 6.245 trechos de 10 km com acidente mostram concentração: os 5% com mais mortes somam 25,1% das mortes do país. O trecho com mais mortes no Brasil foi BR-381/SP, km 80 a 90 (Sao Paulo), com 49 mortes em 486 acidentes.
6. São Paulo: 14.319 acidentes e 680 mortes nas rodovias federais do estado (4,8 a cada 100, 2ª menor taxa entre as 27 UFs). Os 10 trechos de 10 km com mais mortes somam 240 mortes (35,3% do estado), 9 deles na BR-116, e 10 dos 10 tiveram morte nos três anos. O primeiro é BR-381/SP, km 80 a 90 (Sao Paulo): 49 mortes. Atropelamento de pedestre responde por 36% das mortes em SP, e 64% das mortes no estado acontecem entre 18h e 6h.
7. Modelo: uma regressão logística com todos os acidentes de 2023 a 2025 compara as condições ao mesmo tempo. Mantidas as outras iguais, a razão de chances de morte é 7,1 na colisão frontal e 9,7 no atropelamento (comparados aos outros tipos), 1,6 à noite (comparada ao dia), 1,5 em pista simples e 2,1 em área rural. A razão de chances compara a chance de haver morte com a de não haver; por isso, 7,1 na colisão frontal não quer dizer uma probabilidade de morte 7,1 vezes maior. Chuva ou garoa: 0,74 (intervalo de 95% de 0,70 a 0,78), ou seja, o acidente na chuva teve chance menor de morte; os dados não dizem o motivo (uma hipótese é que se dirige mais devagar).
<!-- CONCLUSOES:FIM -->

## Recomendação

<!-- RECOMENDACAO:INICIO -->
- Fiscalização em SP: concentrar patrulha e sinalização nos 10 trechos com mais mortes (começando por BR-381/SP, km 80 a 90, em Sao Paulo), entre 18h e 6h, quando ocorrem 64% das mortes do estado, com foco no pedestre: atropelamento responde por 36% das mortes em SP.
- Transportadoras da região de Campinas: a Fernão Dias (BR-381), a Dutra e a Régis (BR-116) somaram 579 mortes em SP (85% do estado). Nesses corredores, 69% das mortes foram entre 18h e 6h, com 7,8 mortes a cada 100 acidentes contra 2,6 de dia, e a faixa mais letal é 3h a 6h (10,0). Na roteirização, vale evitar cruzar à noite os trechos BR-381/SP, km 80 a 90 (49 mortes), BR-116/SP, km 220 a 230 (44) e BR-116/SP, km 280 a 290 (21), ou reforçar descanso e velocidade do motorista quando a viagem for inevitável.
<!-- RECOMENDACAO:FIM -->

Para uma operação logística que sai de Campinas, a Fernão Dias é a ligação com o Sul de Minas e BH, e a Dutra, com o Vale do Paraíba e o Rio. O que os dados sustentam: programar as viagens desses corredores para o dia sempre que der, tratar a madrugada (3h a 6h) como a janela de maior risco e dar atenção especial ao trecho da Fernão Dias na saída de São Paulo e ao da Dutra em Guarulhos.

## Como rodar

Precisa de Python 3.9 ou mais novo, com pandas, numpy e matplotlib:

```
python -m pip install pandas numpy matplotlib
```

O `-I` nos comandos abaixo faz o Python ignorar pacotes instalados só para o seu usuário. Se aparecer "No module named pandas", instale num ambiente virtual (`python -m venv .venv`, ative e rode o pip de novo) ou rode sem o `-I`.

Baixe os 4 arquivos anuais para a pasta `dados/` (PowerShell, dentro da pasta do projeto). Os links são os da página de dados abertos da PRF, hospedados no Google Drive:

```powershell
mkdir dados
$anos = @{
  "2023" = "1-WO3SfNrwwZ5_l7fRTiwBKRw7mi1-HUq"; "2024" = "14lB0vqMFkaZj8HZ44b0njYgxs9nAN8KO"
  "2025" = "1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR"; "2026" = "1A3IirNm0AzRaSosA1IS94DOVmvKsn0Ol"
}
foreach ($a in $anos.Keys) {
  curl.exe -L -o "dados\datatran$a.zip" "https://drive.usercontent.google.com/download?id=$($anos[$a])&export=download&confirm=t"
}
```

Se a PRF trocar os arquivos, os links novos ficam na mesma página, em "Agrupados por ocorrência". Depois:

```
python -I analise.py
```

Leva cerca de 2 minutos. Ele imprime a conferência dos dados de cada ano e as conclusões, e atualiza `resultados/` (CSVs, `numeros.json`, `conclusoes.md`), `graficos/` e `painel.html` (a partir de `painel_modelo.html`). O bloco de conclusões deste README é copiado de `resultados/conclusoes.md`.

## Ferramentas

- **SQL (SQLite):** CTEs, funções de janela (`ROW_NUMBER`, `SUM() OVER`), `UNION ALL` para montar o recorte Brasil + estados.
- **Python:** pandas (leitura e conferência), numpy (regressão logística), matplotlib (gráficos estáticos).
- **Painel:** HTML, CSS e JavaScript sem biblioteca, com os dados embutidos em JSON, filtro por estado, tabela ordenável e versão sem JavaScript com as imagens.
