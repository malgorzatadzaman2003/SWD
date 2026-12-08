LOKUM — uruchomienie
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest -v
python -m streamlit run app.py

Zrzuty do screens/ (PNG): formularz, ranking-app, pareto-app, uzasadnienie,
oszczedny, brak-ofert, scenariusze-app, edycja-app.
Bazowe ustawienia: 3000 zł, 2027-02-01, wagi 4/3/2/1, alfa 0.5.
Oszczędny: 7/1/1/1. Brak ofert: budżet 1000.
Edycja: przywróć ustawienia bazowe, zmień cenę C na 3100.
Kompilacja raportu: pdflatex raport.tex (dwukrotnie).
Testy silnika: 12/12 OK. Interfejs wymaga lokalnej weryfikacji.
