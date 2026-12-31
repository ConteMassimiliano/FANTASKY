import streamlit as st
from sheets import get_accoppiamenti, get_punteggi_attuali

st.set_page_config(page_title="Accoppiamenti")
st.title("⚔️ Accoppiamenti Scontri Diretti")

with st.spinner("Caricamento accoppiamenti..."):
    df = get_accoppiamenti()
    punteggi_attuali = get_punteggi_attuali()

if df.empty:
    st.info("Nessun accoppiamento trovato nel foglio ACCOPPIAMENTI.")
else:
    df["Risultato"] = df["Risultato"].astype(str).str.strip()

    # Settimana corrente: prima giornata con Risultato vuoto
    pending = df[df["Risultato"] == ""].copy()
    current_round = None
    if not pending.empty:
        current_round = pending["Giornata"].iloc[0]
        st.subheader(f"📅 Settimana Corrente (Giornata {current_round})")
        df_curr = pending[pending["Giornata"] == current_round][
            ["Giocatore 1", "Giocatore 2"]
        ].reset_index(drop=True)
        df_curr["Punti 1"] = df_curr["Giocatore 1"].map(lambda g: punteggi_attuali.get(g, 0))
        df_curr["Punti 2"] = df_curr["Giocatore 2"].map(lambda g: punteggi_attuali.get(g, 0))
        df_curr = df_curr[["Giocatore 1", "Punti 1", "Punti 2", "Giocatore 2"]]
        st.dataframe(df_curr, use_container_width=True, hide_index=True)
    else:
        st.success("Tutte le giornate in calendario sono state completate!")

    # Storico scontri: giornate completate, dalla più recente alla più antica
    completed = df[df["Risultato"] != ""].copy()
    if not completed.empty:
        st.subheader("📜 Storico Scontri")
        completed["Giornata_num"] = completed["Giornata"].astype(int)
        rounds = sorted(completed["Giornata_num"].unique(), reverse=True)
        for r in rounds:
            st.markdown(f"**Giornata {r}**")
            df_r = completed[completed["Giornata_num"] == r][
                [
                    "Giocatore 1",
                    "Punti 1",
                    "Punti 2",
                    "Giocatore 2",
                    "Risultato",
                ]
            ].reset_index(drop=True)
            st.dataframe(df_r, use_container_width=True, hide_index=True)
    else:
        st.info("Nessuno scontro ancora archiviato nello storico.")

    # Scontri futuri: giornate successive a quella corrente
    if not pending.empty and current_round is not None:
        future = pending[pending["Giornata"] != current_round].copy()
        if not future.empty:
            st.subheader("🗓️ Scontri Futuri")
            future["Giornata_num"] = future["Giornata"].astype(int)
            for r in sorted(future["Giornata_num"].unique()):
                st.markdown(f"**Giornata {r}**")
                df_f = future[future["Giornata_num"] == r][
                    ["Giocatore 1", "Giocatore 2"]
                ].reset_index(drop=True)
                st.dataframe(df_f, use_container_width=True, hide_index=True)
