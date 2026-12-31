import streamlit as st
from sheets import get_classifica_scontri
import plotly.express as px

st.set_page_config(page_title="Classifica Scontri Diretti")

with st.spinner("Caricamento classifica scontri diretti..."):
    df = get_classifica_scontri()

if df.empty:
    st.info("Nessun dato disponibile per la classifica scontri diretti.")
else:
    df = df.sort_values("Punti", ascending=False).reset_index(drop=True)
    df.index = df.index + 1
    df.index.name = "Posizione"

    df["Colore"] = "#4F46E5"
    if len(df) > 0:
        df.loc[1, "Colore"] = "gold"
    if len(df) > 1:
        df.loc[2, "Colore"] = "silver"
    if len(df) > 2:
        df.loc[3, "Colore"] = "#CD7F32"

    fig = px.bar(
        df.sort_values("Punti"),
        x="Punti",
        y="Giocatore",
        orientation="h",
        text="Punti",
        color="Colore",
        color_discrete_map="identity",
    )

    fig.update_layout(
        title="🏆 Classifica Scontri Diretti (FantaSkyline)",
        template="plotly_white",
        showlegend=False,
        height=max(400, len(df) * 40),
        margin=dict(l=20, r=20, t=60, b=20),
        yaxis=dict(automargin=True, tickfont=dict(size=10)),
        xaxis=dict(automargin=True, tickfont=dict(size=10)),
    )

    fig.update_traces(
        textposition="outside",
        textfont=dict(size=10),
        cliponaxis=False,
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "responsive": True,
            "scrollZoom": False,
            "displayModeBar": False,
            "staticPlot": True,
        },
    )

    st.subheader("Tabella Classifica")
    st.dataframe(df[["Giocatore", "Punti"]], use_container_width=True)
