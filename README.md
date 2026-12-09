# Lokum

System wspomagania decyzji przy wyborze mieszkania na wynajem dla studenta PW.
Wagi kryteriów ustala się suwakami albo metodą AHP, ranking liczy TOPSIS (SAW dla porównania).
Prototyp ma też analizę Pareto, analizę wrażliwości wag i scenariusze niepewności (Wald, Hurwicz, Savage).

## Uruchomienie

Wymagany [uv](https://docs.astral.sh/uv/).

```bash
uv sync                          # środowisko + zależności z uv.lock
uv run python -m unittest -v     # testy modelu
uv run streamlit run app.py      # aplikacja
```

## Struktura

| Plik | Zawartość |
|---|---|
| `model.py` | model decyzyjny: filtr ograniczeń, SAW, TOPSIS, AHP, Pareto, scenariusze, wrażliwość |
| `app.py` | interfejs Streamlit |
| `data/oferty.csv` | oferty demonstracyjne |
| `test_model.py` | testy jednostkowe |
| `docs/` | karta problemu (Z1), raport (Z2), prezentacja (Z3) |

Dokumenty LaTeX kompiluje się przez `tectonic plik.tex` w katalogu dokumentu.
