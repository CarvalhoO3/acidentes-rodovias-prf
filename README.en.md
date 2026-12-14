# Crashes on Brazil's federal highways: where and when they kill the most

[Português](README.md) | English

**Question:** where, when and why do crashes on Brazil's federal highways kill the most, and what should São Paulo state prioritize?

**Result in 30 seconds** (213,497 crashes from 2023 to 2025):

- Head-on collisions are only 6.7% of crashes but account for **31.7% of deaths**.
- Between 6 pm and 6 am happen 41% of crashes and 56% of deaths: 11.5 deaths per 100 crashes at night, versus 6.2 during the day.
- In São Paulo state, just 10 stretches of 10 km concentrate **35.3% of deaths** on federal highways (240 of 680).

**[Open the dashboard](https://carvalhoo3.github.io/acidentes-rodovias-prf/painel.html)** (in Portuguese; filter by state)

![Top of the dashboard: head-on collisions go from 6.7% of crashes to 31.7% of deaths](graficos/painel.png)

## Key findings

- 17,833 people died in 213,497 crashes recorded by the Federal Highway Police (PRF) from 2023 to 2025, about 16.3 per day. That is 8.35 deaths per 100 crashes.
- Head-on collisions kill 39.7 people per 100 crashes, about 9 times rear-end collisions (4.7), the most common type.
- A logistic regression with seven conditions at once gives, holding the others equal, an odds ratio for a fatal crash of 7.1 for head-on collisions and 9.7 for pedestrian run-overs (versus other crash types), 2.1 in rural areas and 1.6 at night. An odds ratio of 7.1 does not mean the probability of a death is 7.1 times higher.
- In São Paulo state, pedestrian run-overs account for 36% of deaths on federal highways, and 64% of deaths happen between 6 pm and 6 am.

## SQL highlight

[`sql/07_trechos.sql`](sql/07_trechos.sql) groups crashes into 10 km stretches with a CTE and ranks them nationally and within each state with `ROW_NUMBER() OVER (PARTITION BY uf ...)`. The README in Portuguese shows the query.

## Data

- Source: [PRF open data](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), "Agrupados por ocorrência" files (Datatran), one per year.
- License: the PRF page describes its open data as published "without license restrictions" and free to use, reuse and redistribute. Federal open data also follows [Decree 8,777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (free reuse, citing the source).
- Period: 2023 to 2025 in full. The 2026 file (up to Oct 31, 2026) is only used to compare with the same months of 2025.

## How to run

Download the four yearly files into `dados/` (PowerShell commands in the Portuguese README), then:

```
python -m pip install pandas numpy matplotlib
python -I analise.py
```

`analise.py` checks the data, builds a SQLite database, runs the queries in `sql/`, fits the logistic regression with numpy and writes the CSVs, `resultados/numeros.json`, the charts and `painel.html`.

Main caveats: PRF counts deaths recorded at the scene, so later deaths in hospital may be missing; the cause is the one recorded by the officer and shows association, not proof. State highways (such as Anhanguera and Bandeirantes, near Campinas) are not in this data. See the Portuguese README for all limitations.
