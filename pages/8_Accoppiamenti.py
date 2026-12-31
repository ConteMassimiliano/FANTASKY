import streamlit as st
from sheets import get_accoppiamenti

st.set_page_config(page_title="Accoppiamenti")
st.title("⚔️ Accoppiamenti Scontri Diretti")

with st.spinner("Caricamento accoppiamenti..."):
    df = get_accoppiamenti()

if df.empty:
    st.info("Nessun accoppiamento trovato nel foglio ACCOPPIAMENTI.")
else:
    df["Risultato"] = df["Risultato"].astype(str).str.strip()

    # Settimana corrente: prima giornata con Risultato vuoto
    pending = df[df["Risultato"] == ""]
    if not pending.empty:
        current_round = pending["Giornata"].iloc[0]
        st.subheader(f"📅 Settimana Corrente (Giornata {current_round})")
        df_curr = pending[pending["Giornata"] == current_round][
            ["Giocatore 1", "Giocatore 2"]
        ].reset_index(drop=True)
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
