# On three federal highways out of Campinas, a night crash brings 2.92 times the deaths of a daytime crash on the same stretch

[Português](README.md) | English

Trucks leaving the Campinas region (São Paulo state, Brazil) use the Fernão Dias (BR-381), the Dutra or the Régis Bittencourt (BR-116). The question here is whether moving trips out of the night is worth it on these corridors. Using Federal Highway Police (PRF) records from 2023 to 2025, I compared each 10 km stretch with itself: on the same piece of road, a crash between 6 pm and 6 am brought **2.92 times the deaths per crash** of a daytime crash, with a 95% interval of 2.41 to 3.54. In 10,000 shuffles of the night/day label within each stretch, the largest value was 1.38 (p below 0.001).

That is 7.8 deaths per 100 crashes at night and 2.6 by day, across 12,113 crashes and 579 deaths on the 65 São Paulo stretches of the three corridors.

![Deaths per 100 crashes by day and by night on each corridor, with 95% intervals](graficos/noite_dia_corredores.png)

[Open the dashboard](https://carvalhoo3.github.io/acidentes-rodovias-prf/painel.html) (in Portuguese). It opens with this question, then covers the whole country with a state filter.

## Why each stretch is compared with itself

Pooling all night crashes against all day crashes gives 3.01. Night crashes could simply fall on worse stretches, so I stratified by stretch with a Mantel-Haenszel ratio. The figure only moved from 3.01 to 2.92, so location explains little of the gap.

Pedestrians explain part of it: they are 9.1% of night crashes on these corridors and 2.5% of day crashes. Without pedestrian crashes the ratio is 1.95 (1.54 to 2.55), still above 1.

By corridor, deaths per 100 crashes by day and by night: Dutra 1.7 and 7.2, Régis 3.8 and 8.4, Fernão Dias 3.5 and 8.6 (night interval 4.6 to 12.6, fewer crashes).

## The query

[`sql/12_noite_mesmo_trecho.sql`](sql/12_noite_mesmo_trecho.sql) runs inside the pipeline on SQLite. One CTE labels each crash by corridor, stretch and period, a second sums by stretch, and window functions (`ROW_NUMBER() OVER (PARTITION BY corredor ...)` and a running `SUM() OVER`) rank each stretch and accumulate its share of the corridor's deaths. The Python script also computes the ratio from crash-level rows and stops if the two disagree.

## How much to trust 2.92

The interval comes from a bootstrap that resamples whole stretches, since crashes on the same stretch are not independent; the seed is fixed. The permutation test shuffles night and day within each stretch 10,000 times, and no shuffle got as far from 1 as 2.92.

I also checked whether a list of dangerous stretches holds up a year later. [`sql/13_ranking_ano_seguinte.sql`](sql/13_ranking_ano_seguinte.sql) picks the 10 deadliest São Paulo stretches using only 2023 and 2024 (8.8% of 114 stretches). They held 32.1% of 2025 deaths, against 36.2% in the years used to pick them.

## The national picture

All federal highways, 2023 to 2025: 213,497 crashes and 17,833 deaths, about 16.3 a day. Head-on collisions are 6.7% of crashes and 31.7% of deaths. A logistic regression (numpy, Newton's method) over seven conditions gives odds ratios of 9.7 for pedestrian crashes, 7.1 for head-on collisions, 2.1 for rural areas, 1.6 for night and 1.5 for single-lane roads.

## What this data cannot say

There is no hourly traffic volume, so this cannot say whether driving at night causes more crashes; 2.92 measures how deadly a crash is once it happens. Deaths are those recorded at the scene, so later hospital deaths may be missing. The cause field is the officer's note. The file does not say whether a truck was involved. The highways that cross Campinas are state roads and are not in this data. Dutra and Régis are split at km 240 of the BR-116.

## Decisions and mistakes

The question started in Campinas, but the city's roads are state highways, so I moved to the three federal corridors and said so. My first comparison pooled everything (3.01); I redid it by stretch, then without pedestrians, and kept all three versions. National rates use Poisson intervals; the main question uses a stretch bootstrap because crashes on a stretch are correlated. An earlier version called the odds ratio of 7.1 "7.1 times the chance of death", which was wrong, and I fixed it. In this revision, a ratio stored as 1.95 was printed as "1.9" because of floating point rounding, so ratios now use two decimals.

## Where I would take it next

Hourly traffic counts from DNIT stations, to turn deaths per crash into risk per vehicle. The PRF per-person file, which has vehicle type, to redo the question for crashes involving trucks. Ministry of Health mortality records, to measure deaths the PRF file misses. Earlier years: the PRF page has files back to 2007.

## Source and license

[PRF open data](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), "Agrupados por ocorrência" (Datatran) files, 2023 to 2025 in full; 2026 (up to Oct 31, 2026) only in a same-months comparison. The page says the data is published "without license restrictions" and free to use, reuse and redistribute. The site footer applies Creative Commons Attribution-NoDerivs 3.0 to the site's content without saying whether it covers the data files; I follow the data section and [Decree 8,777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (free reuse of federal open data, citing the source). Source: Polícia Rodoviária Federal. Raw files are not in the repository.

Code: MIT ([LICENSE](LICENSE)).

## Run it

Download the four yearly files into `dados/` (PowerShell commands in the Portuguese README), then:

```
python -m pip install pandas numpy matplotlib
python -I analise.py
```

About one minute. It rebuilds `resultados/`, `graficos/` and `painel.html`.
