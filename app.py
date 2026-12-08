
import streamlit as st
import pandas as pd
import plotly.express as px

from datetime import date
from model import rank, OFFERS, SCENARIOS, rejection_reasons, scenario_matrix, decision_rules


# ============================================================
# KONFIGURACJA APLIKACJI
# ============================================================

st.set_page_config(
    page_title="Lokum",
    page_icon="🏠",
    layout="wide"
)

st.title("🏠 Lokum — wybór mieszkania na studia")

st.caption(
    "Prototyp systemu wspomagania decyzji wykorzystujący "
    "wielokryterialną analizę ofert mieszkaniowych. "
    "Dane demonstracyjne."
)


# ============================================================
# PREFERENCJE I OGRANICZENIA DECYDENTA
# ============================================================

st.sidebar.header("Parametry decyzji")

st.sidebar.subheader("Ograniczenia twarde")

b = st.sidebar.number_input(
    "Budżet miesięczny [zł]",
    min_value=1,
    value=3000,
    step=100
)

d = st.sidebar.date_input(
    "Najpóźniejszy start najmu",
    date(2027, 2, 1)
)

st.sidebar.subheader("Wagi kryteriów")

st.sidebar.caption(
    "Określ ważność każdego kryterium w skali od 0 do 10."
)

criteria = ["Cena", "Dojazd", "Metraż", "Stan"]

profiles = {"Bazowy": [4,3,2,1], "Oszczędny": [7,1,1,1], "Dojazd": [1,6,2,1]}
def apply_profile():
    for j, value in enumerate(profiles[st.session_state.profile]):
        st.session_state[f"weight_{j}"] = value
for j, value in enumerate(profiles["Bazowy"]):
    st.session_state.setdefault(f"weight_{j}", value)
st.sidebar.selectbox("Profil preferencji", list(profiles), key="profile", on_change=apply_profile)
w = [st.sidebar.slider(n, 0, 10, key=f"weight_{j}") for j,n in enumerate(criteria)]

if sum(w) > 0:
    st.sidebar.subheader("Wagi znormalizowane")

    for name, weight in zip(criteria, w):
        st.sidebar.write(
            f"{name}: {weight / sum(w):.1%}"
        )


# ============================================================
# DOSTĘPNE OFERTY
# ============================================================

column_names = {
    "id": "Oferta",
    "price": "Cena [zł]",
    "time": "Dojazd [min]",
    "area": "Metraż [m²]",
    "condition": "Stan [1–5]",
    "available": "Dostępność",
    "score": "Wynik",
    "pareto": "Pareto"
}

st.subheader("1. Dostępne oferty mieszkaniowe")

st.caption("Edytuj wartości w tabeli, aby przeprowadzić analizę co-jeśli. Identyfikatory są stałe.")
if st.button("Przywróć dane demonstracyjne"):
    st.session_state["editor_version"] = st.session_state.get("editor_version", 0) + 1
source = pd.DataFrame(OFFERS)
source["available"] = pd.to_datetime(source["available"]).dt.date
edited = st.data_editor(source, hide_index=True, use_container_width=True,
    key=f"offers_{st.session_state.get('editor_version', 0)}", disabled=["id"],
    column_config={
        "id": "Oferta", "price": st.column_config.NumberColumn("Cena [zł]", min_value=0, required=True),
        "time": st.column_config.NumberColumn("Dojazd [min]", min_value=0, required=True),
        "area": st.column_config.NumberColumn("Metraż [m²]", min_value=0.01, required=True),
        "condition": st.column_config.NumberColumn("Stan [1–5]", min_value=1, max_value=5, step=1, required=True),
        "available": st.column_config.DateColumn("Dostępność", required=True)})
if edited.isna().any().any():
    st.error("Uzupełnij wszystkie pola ofert.")
    st.stop()
offers = edited.to_dict("records")
for o in offers:
    o["available"] = o["available"].isoformat()
    if not (o["price"] >= 0 and o["time"] >= 0 and o["area"] > 0 and 1 <= o["condition"] <= 5 and o["condition"] % 1 == 0):
        st.error("Niepoprawne parametry oferty.")
        st.stop()
rejected = [{"Oferta": o["id"], "Przyczyna": ", ".join(rejection_reasons(o,b,d))} for o in offers if rejection_reasons(o,b,d)]
if rejected:
    st.write("Przyczyny odrzucenia ofert")
    st.dataframe(pd.DataFrame(rejected), hide_index=True)


# ============================================================
# FILTRACJA I OBLICZENIE RANKINGU
# ============================================================

try:
    rows = rank(offers, b, d, w)

except ValueError as e:
    st.error(str(e))
    st.stop()

if not rows:
    st.warning(
        "Brak ofert spełniających ograniczenia. "
        "Zmień budżet lub termin rozpoczęcia najmu."
    )
    st.stop()

df = pd.DataFrame(rows)

col1, col2, col3 = st.columns(3)

col1.metric("Wszystkie oferty", len(offers))
col2.metric("Oferty dopuszczalne", len(rows))
col3.metric("Oferty odrzucone", len(offers) - len(rows))


# ============================================================
# RANKING OFERT
# ============================================================

st.subheader("2. Ranking ofert dopuszczalnych")

st.write(
    "Oferty spełniające ograniczenia twarde zostały "
    "uporządkowane malejąco według wartości "
    "ważonej funkcji użyteczności."
)

ranking = df[
    [
        "id",
        "price",
        "time",
        "area",
        "condition",
        "score",
        "pareto"
    ]
].copy()

ranking["score"] = ranking["score"].round(4)

ranking["pareto"] = ranking["pareto"].map({
    True: "Tak",
    False: "Nie"
})

ranking = ranking.rename(columns=column_names)

ranking.insert(
    0,
    "Pozycja",
    range(1, len(ranking) + 1)
)

st.dataframe(
    ranking,
    hide_index=True,
    use_container_width=True
)


# ============================================================
# ANALIZA PARETO
# ============================================================

st.subheader("3. Analiza Pareto")

st.write(
    "Oferta niezdominowana to taka, dla której nie istnieje "
    "inna oferta dopuszczalna co najmniej równie dobra "
    "we wszystkich kryteriach użyteczności i lepsza "
    "w przynajmniej jednym z nich."
)

plot_df = df.copy()

plot_df["pareto"] = plot_df["pareto"].map({
    True: "Niezdominowana",
    False: "Zdominowana"
})

fig = px.scatter(
    plot_df,
    x="price",
    y="time",
    color="pareto",
    text="id",
    hover_data=["area", "condition", "score"],
    labels={
        "price": "Cena miesięczna [zł]",
        "time": "Czas dojazdu [min]",
        "area": "Metraż [m²]",
        "condition": "Stan mieszkania",
        "score": "Wynik",
        "pareto": "Status oferty"
    },
    color_discrete_map={
        "Niezdominowana": "#2E8B57",
        "Zdominowana": "#D9534F"
    }
)

fig.update_traces(
    marker=dict(size=14),
    textposition="top center"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.caption(
    "Wykres przedstawia dwa spośród czterech kryteriów. "
    "Status Pareto jest wyznaczany na podstawie "
    "wszystkich czterech kryteriów użyteczności."
)


# ============================================================
# REKOMENDACJA SYSTEMU
# ============================================================

st.subheader("4. Rekomendacja systemu")

best = rows[0]

st.success(
    f"Rekomendowana oferta: {best['id']} "
    f"(wynik: {best['score']:.4f})"
)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Cena", f"{best['price']} zł")
col2.metric("Dojazd", f"{best['time']} min")
col3.metric("Metraż", f"{best['area']} m²")
col4.metric("Stan", f"{best['condition']}/5")


# ============================================================
# WYJAŚNIENIE REKOMENDACJI
# ============================================================

st.subheader("5. Uzasadnienie rekomendacji")

explanation = pd.DataFrame({
    "Kryterium": criteria,
    "Waga": [x / sum(w) for x in w],
    "Użyteczność": best["u"],
    "Wkład do wyniku": best["parts"]
})

st.dataframe(
    explanation.round(4),
    hide_index=True,
    use_container_width=True
)

fig_parts = px.bar(
    explanation,
    x="Kryterium",
    y="Wkład do wyniku",
    color="Kryterium",
    text_auto=".4f"
)

fig_parts.update_layout(showlegend=False)

st.plotly_chart(
    fig_parts,
    use_container_width=True
)

st.latex(
    r"U(a_i)=\sum_{j=1}^{4}w_j u_j(a_i)"
)

st.write(
    "Wynik końcowy jest sumą ważonych użyteczności "
    "poszczególnych kryteriów."
)

st.info(
    "System pełni funkcję doradczą. Student może zmieniać "
    "preferencje, analizować alternatywne scenariusze "
    "i samodzielnie podjąć ostateczną decyzję."
)


st.subheader("6. Analiza decyzji w warunkach niepewności")
st.caption("Hipotetyczne zmiany wspólne dla ofert; bez przypisywania prawdopodobieństw. Koszt i czas nie spadają poniżej zera.")
sc = pd.DataFrame([{"Scenariusz": k, "Zmiana kosztu [zł]": v[0], "Zmiana dojazdu [min]": v[1]} for k,v in SCENARIOS.items()])
st.dataframe(sc, hide_index=True)
alpha = st.slider("Współczynnik optymizmu α (Hurwicz)", 0.0, 1.0, 0.5, 0.05)
matrix = scenario_matrix(offers, b, d, w)
st.write("Do analizy dopuszczamy wyłącznie oferty spełniające ograniczenia we wszystkich stanach.")
excluded = [o['id'] for o in offers if o['id'] not in matrix]
st.write("Poza rankingiem odpornym: " + (", ".join(excluded) or "brak"))
if not matrix:
    st.warning("Brak ofert dopuszczalnych we wszystkich scenariuszach.")
else:
    st.write("Macierz wypłat (użyteczność SAW)")
    st.dataframe(pd.DataFrame.from_dict(matrix, orient="index").round(4))
    rules = decision_rules(matrix, alpha)
    st.write("Wyniki klasycznych reguł wyboru")
    st.dataframe(pd.DataFrame(rules).round(4), hide_index=True)
    method = st.radio("Reguła rekomendacji", ["Wald", "Hurwicz", "Savage"], horizontal=True)
    target = (min if method == "Savage" else max)(r[method] for r in rules)
    winners = [r['id'] for r in rules if abs(r[method]-target) <= 1e-12]
    st.success(f"Rekomendacja ({method}): {', '.join(winners)}; wynik {target:.4f}")
    st.caption("Wald maksymalizuje najgorszą wypłatę; Hurwicz łączy skrajne wypłaty; Savage minimalizuje maksymalny żal. Remisy są pokazywane jawnie.")
