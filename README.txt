LOKUM — uruchomienie
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest -v
python -m streamlit run app.py
