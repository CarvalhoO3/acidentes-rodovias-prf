# Head-on collisions: 6.7% of crashes on Brazil's federal highways, 31.7% of the deaths

[Português](README.md) | English

From 2023 to 2025 the Federal Highway Police (PRF) recorded 213,497 crashes and 17,833 deaths on Brazil's federal highways, about 16.3 a day. Head-on collisions are rare in the records but kill 39.7 people per 100 crashes, roughly 9 times the rate of rear-end collisions (4.7), the most common type. Time of day matters almost as much: 41% of crashes and 56% of deaths happen between 6 pm and 6 am. In São Paulo state, 10 stretches of 10 km account for 240 of the 680 deaths on federal highways, or 35.3%.

The [dashboard](https://carvalhoo3.github.io/acidentes-rodovias-prf/painel.html) (in Portuguese) starts with the whole country and switches every chart to one state from the filter at the top.

![Top of the dashboard: head-on collisions go from 6.7% of crashes to 31.7% of deaths](graficos/painel.png)

## After dark

At night there are 11.5 deaths per 100 crashes; in daytime, 6.2. The 95% intervals (Poisson approximation) are 11.3 to 11.8 and 6.0 to 6.3, so the 1.9-fold gap is larger than chance. The worst slot with at least 500 crashes is Friday, 3 am to 6 am (16.3 per 100).

## A few stretches of road

The top 5% of the 6,245 stretches with any crash hold 25.1% of the country's deaths. In São Paulo, 9 of the 10 deadliest stretches are on the BR-116, and all 10 had deaths in each of the three years. [`sql/08_concentracao_trechos.sql`](sql/08_concentracao_trechos.sql) does this with a CTE, `ROW_NUMBER()` and `SUM() OVER (PARTITION BY ...)`; the Portuguese README shows the full query.

## One factor at a time

A logistic regression fitted with numpy (Newton's method, 95% intervals) looks at seven conditions at once. Holding the others equal, the odds ratio for a fatal crash is 9.7 for pedestrian run-overs and 7.1 for head-on collisions (versus other crash types), 2.1 in rural areas, 1.6 at night and 1.5 on single-lane roads. Rain gave 0.74 (0.70 to 0.78). My first version described the 7.1 as "7.1 times the chance of death"; I fixed it, because an odds ratio of 7.1 does not mean a probability 7.1 times higher.

## What the data cannot tell

Deaths are those recorded at the scene, so later deaths in hospital may be missing. The cause is the one the officer wrote down. One disaster can distort a ranking: a BR-116 stretch in Minas Gerais has 41 deaths, 38 of them in 2024. State highways near Campinas (Anhanguera, Bandeirantes, Dom Pedro I) are not in this data, and the file does not say whether a truck was involved.

## Data and license

[PRF open data](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), "Agrupados por ocorrência" files (Datatran), 2023 to 2025 in full; the 2026 file (up to Oct 31, 2026) is only compared with the same months of 2025. The PRF page says the data is published "without license restrictions" and free to use, reuse and redistribute; federal open data also follows [Decree 8,777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (free reuse, citing the source).

## Run it again

Download the four yearly files into `dados/` (PowerShell commands in the Portuguese README), then:

```
python -m pip install pandas numpy matplotlib
python -I analise.py
```

The script checks the data, builds a SQLite database, runs the queries in `sql/`, fits the regression and rewrites `resultados/`, the charts and `painel.html`.
