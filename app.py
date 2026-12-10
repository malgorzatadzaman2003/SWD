
import streamlit as st
import pandas as pd
import plotly.express as px

from datetime import date
from model import (rank, topsis, ranker, OFFERS, SCENARIOS, CRITERION_NAMES, AHP_PAIRS,
                   ahp_matrix, ahp_weights, weight_sensitivity, stable_interval,
                   rejection_reasons, scenario_matrix, decision_rules)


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

st.sidebar.subheader("Metoda rankingu")

method = st.sidebar.radio(
    "Metoda",
    ["TOPSIS", "SAW"],
    horizontal=True,
    label_visibility="collapsed",
    help="TOPSIS: bliskość do oferty idealnej. SAW: suma ważonych użyteczności."
)

st.sidebar.subheader("Wagi kryteriów")

criteria = CRITERION_NAMES

weight_mode = st.sidebar.radio(
    "Sposób ustalania wag",
    ["AHP", "Suwaki"],
    horizontal=True
)

ahp = None
if weight_mode == "Suwaki":
    st.sidebar.caption(
        "Określ ważność każdego kryterium w skali od 0 do 10."
    )

    profiles = {"Bazowy": [4,3,2,1], "Oszczędny": [7,1,1,1], "Dojazd": [1,6,2,1]}
    def apply_profile():
        for j, value in enumerate(profiles[st.session_state.profile]):
            st.session_state[f"weight_{j}"] = value
    for j, value in enumerate(profiles["Bazowy"]):
        st.session_state.setdefault(f"weight_{j}", value)
    st.sidebar.selectbox("Profil preferencji", list(profiles), key="profile", on_change=apply_profile)
    w = [st.sidebar.slider(n, 0, 10, key=f"weight_{j}") for j,n in enumerate(criteria)]
else:
    st.sidebar.caption(
        "Porównaj kryteria parami w skali Saaty'ego: 1 — równie ważne, "
        "3 — umiarkowanie, 5 — wyraźnie, 7 — zdecydowanie, 9 — skrajnie ważniejsze."
    )
    scale = list(range(-9, -1)) + [1] + list(range(2, 10))
    defaults = [3, 5, 7, 2, 3, 2]
    judgements = []
    for (i, j), default in zip(AHP_PAIRS, defaults):
        left, right = criteria[i], criteria[j]
        k = st.sidebar.select_slider(
            f"{left} vs {right}",
            options=scale,
            value=default,
            format_func=lambda k, l=left, r=right: (
                "równie ważne" if k == 1 else f"{l} ×{k}" if k > 1 else f"{r} ×{-k}"
            ),
            key=f"ahp_{i}{j}"
        )
        judgements.append(k if k > 0 else 1 / -k)
    ahp = ahp_weights(ahp_matrix(judgements))
    w = ahp["weights"]
    if ahp["cr"] < 0.1:
        st.sidebar.success(f"Porównania spójne: CR = {ahp['cr']:.3f} < 0.1")
    else:
        st.sidebar.warning(
            f"Porównania niespójne: CR = {ahp['cr']:.3f} ≥ 0.1. "
            "Sprawdź, czy oceny nie przeczą sobie (np. A > B, B > C, ale C > A)."
        )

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
    rows = ranker(method)(offers, b, d, w)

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

if method == "TOPSIS":
    st.write(
        "Oferty spełniające ograniczenia twarde zostały "
        "uporządkowane malejąco według bliskości do oferty idealnej "
        "(TOPSIS): 1 oznacza ofertę najlepszą we wszystkich kryteriach, "
        "0 najgorszą."
    )
else:
    st.write(
        "Oferty spełniające ograniczenia twarde zostały "
        "uporządkowane malejąco według wartości "
        "ważonej funkcji użyteczności (SAW)."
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

if method == "SAW":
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
else:
    c1, c2, c3 = st.columns(3)
    c1.metric("Odległość od ideału d⁺", f"{best['d_plus']:.4f}")
    c2.metric("Odległość od antyideału d⁻", f"{best['d_minus']:.4f}")
    c3.metric("Bliskość C", f"{best['score']:.4f}")

    explanation = pd.DataFrame({
        "Kryterium": criteria,
        "Waga": [x / sum(w) for x in w],
        "Wartość ważona v": best["v"],
        "Ideał": best["ideal"],
        "Antyideał": best["anti"],
        "Strata względem ideału": best["parts"]
    })

    st.dataframe(
        explanation.round(4),
        hide_index=True,
        use_container_width=True
    )

    fig_parts = px.bar(
        explanation,
        x="Kryterium",
        y="Strata względem ideału",
        color="Kryterium",
        text_auto=".4f"
    )

    fig_parts.update_layout(showlegend=False)

    st.plotly_chart(
        fig_parts,
        use_container_width=True
    )

    st.latex(
        r"C(a_i)=\frac{d^-_i}{d^+_i+d^-_i},\qquad "
        r"d^{\pm}_i=\sqrt{\sum_{j=1}^{4}\left(v_{ij}-v^{\pm}_j\right)^2},\qquad "
        r"v_{ij}=w_j\frac{x_{ij}}{\sqrt{\sum_k x_{kj}^2}}"
    )

    weakest = criteria[max(range(4), key=lambda j: best["parts"][j])]
    st.write(
        "Wartości są znormalizowane wektorowo i przemnożone przez wagi. "
        "Ideał to najlepsza wartość każdego kryterium wśród ofert dopuszczalnych, "
        f"antyideał to najgorsza. Najwięcej do ideału oferta {best['id']} traci "
        f"na kryterium: {weakest}."
    )

st.info(
    "System pełni funkcję doradczą. Student może zmieniać "
    "preferencje, analizować alternatywne scenariusze "
    "i samodzielnie podjąć ostateczną decyzję."
)


# ============================================================
# PORÓWNANIE METOD
# ============================================================

st.subheader("6. Porównanie metod TOPSIS i SAW")

saw_rows = rank(offers, b, d, w)
topsis_rows = topsis(offers, b, d, w)
pos_saw = {r["id"]: (i + 1, r["score"]) for i, r in enumerate(saw_rows)}
pos_topsis = {r["id"]: (i + 1, r["score"]) for i, r in enumerate(topsis_rows)}
comparison = pd.DataFrame([
    {"Oferta": i,
     "Pozycja TOPSIS": pos_topsis[i][0], "Wynik TOPSIS": round(pos_topsis[i][1], 4),
     "Pozycja SAW": pos_saw[i][0], "Wynik SAW": round(pos_saw[i][1], 4)}
    for i in pos_topsis
])
st.dataframe(comparison, hide_index=True, use_container_width=True)
same_order = [r["id"] for r in saw_rows] == [r["id"] for r in topsis_rows]
if same_order:
    st.write("Obie metody dają tę samą kolejność ofert.")
elif saw_rows[0]["id"] == topsis_rows[0]["id"]:
    st.write(
        f"Obie metody wskazują ofertę {topsis_rows[0]['id']}, "
        "różnią się kolejnością dalszych pozycji."
    )
else:
    st.warning(
        f"Metody wskazują różne oferty: TOPSIS {topsis_rows[0]['id']}, "
        f"SAW {saw_rows[0]['id']}. Wybór jest bliski remisu, warto porównać te oferty bezpośrednio."
    )


# ============================================================
# ANALIZA WRAŻLIWOŚCI WAG
# ============================================================

st.subheader("7. Analiza wrażliwości wag")

st.caption(
    "Zmieniamy wagę jednego kryterium od 0 do 100%, a pozostałe wagi "
    "skalujemy proporcjonalnie tak, aby suma wynosiła 100%."
)
crit = st.selectbox("Kryterium", criteria)
j = criteria.index(crit)
sens = weight_sensitivity(offers, b, d, w, j, method, steps=201)
sens_df = pd.DataFrame(
    [{"Waga": t, "Oferta": i, "Wynik": s}
     for i, scores in sens["scores"].items() for t, s in zip(sens["grid"], scores)]
)
fig_sens = px.line(
    sens_df, x="Waga", y="Wynik", color="Oferta",
    labels={"Waga": f"Waga kryterium {crit}", "Wynik": f"Wynik {method}"}
)
fig_sens.add_vline(x=sens["current"], line_dash="dash", line_color="grey",
                   annotation_text="obecna waga")
fig_sens.update_xaxes(tickformat=".0%")
st.plotly_chart(fig_sens, use_container_width=True)

interval = stable_interval(sens, best["id"])
if interval:
    st.write(
        f"Rekomendacja ({best['id']}) utrzymuje się, "
        f"dopóki waga kryterium {crit} mieści się w przedziale "
        f"{interval[0]:.1%}–{interval[1]:.1%} (obecnie {sens['current']:.1%})."
    )
if sens["switches"]:
    st.write("Zmiany zwycięzcy: " + "; ".join(
        f"przy {t:.0%} z {a} na {c}" for t, a, c in sens["switches"]))
else:
    st.write("Zwycięzca nie zmienia się w całym zakresie wagi.")


st.subheader("8. Analiza decyzji w warunkach niepewności")
st.caption("Hipotetyczne zmiany wspólne dla ofert; bez przypisywania prawdopodobieństw. Koszt i czas nie spadają poniżej zera.")
st.caption("Wartości w tabeli można edytować, a scenariusze dodawać i usuwać.")
sc = pd.DataFrame([{"Scenariusz": k, "Zmiana kosztu [zł]": v[0], "Zmiana dojazdu [min]": v[1]} for k,v in SCENARIOS.items()])
sc = st.data_editor(sc, hide_index=True, num_rows="dynamic", key="scenarios",
    column_config={
        "Scenariusz": st.column_config.TextColumn("Scenariusz", required=True),
        "Zmiana kosztu [zł]": st.column_config.NumberColumn("Zmiana kosztu [zł]", step=10, required=True),
        "Zmiana dojazdu [min]": st.column_config.NumberColumn("Zmiana dojazdu [min]", step=1, required=True)})
sc = sc.dropna()
if sc.empty or sc["Scenariusz"].duplicated().any():
    st.error("Podaj co najmniej jeden scenariusz o unikalnej nazwie.")
    st.stop()
scenarios = {r["Scenariusz"]: (r["Zmiana kosztu [zł]"], r["Zmiana dojazdu [min]"]) for _, r in sc.iterrows()}
alpha = st.slider("Współczynnik optymizmu α (Hurwicz)", 0.0, 1.0, 0.5, 0.05)
matrix = scenario_matrix(offers, b, d, w, scenarios, method=method)
st.write("Do analizy dopuszczamy wyłącznie oferty spełniające ograniczenia we wszystkich stanach.")
excluded = [o['id'] for o in offers if o['id'] not in matrix]
st.write("Poza rankingiem odpornym: " + (", ".join(excluded) or "brak"))
if not matrix:
    st.warning("Brak ofert dopuszczalnych we wszystkich scenariuszach.")
else:
    st.write(f"Macierz wypłat (wynik {method})")
    st.dataframe(pd.DataFrame.from_dict(matrix, orient="index").round(4))
    rules = decision_rules(matrix, alpha)
    st.write("Wyniki klasycznych reguł wyboru")
    st.dataframe(pd.DataFrame(rules).round(4), hide_index=True)
    method = st.radio("Reguła rekomendacji", ["Wald", "Hurwicz", "Savage"], horizontal=True)
    target = (min if method == "Savage" else max)(r[method] for r in rules)
    winners = [r['id'] for r in rules if abs(r[method]-target) <= 1e-12]
    st.success(f"Rekomendacja ({method}): {', '.join(winners)}; wynik {target:.4f}")
    st.caption("Wald maksymalizuje najgorszą wypłatę; Hurwicz łączy skrajne wypłaty; Savage minimalizuje maksymalny żal. Remisy są pokazywane jawnie.")
