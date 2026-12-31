
jump_giocatri = 7
ultimo_giocatore = 35

n_prove = 4

jump_azione = 2
ultima_azione = 46

righe_bonus_malus = 12
colonne_verifica = 4

import streamlit as st
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
import time
from gspread.utils import rowcol_to_a1

import time
TTL = 120  # 2 minuti
_CACHE = { # per azioni e giocatori
    "timestamp": 0,
    "values": None
}

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

SPREADSHEET_ID = "1wBLC0cbGhEYTvrnwIW529O-ysqDB-svKTYYRftNXi_c"

def client():
    # creds = Credentials.from_service_account_file(
    #     "secrets/google-service-account.json",
    #     scopes=SCOPES
    # )
    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"],
        scopes=SCOPES,
    )
    return gspread.authorize(creds)


def worksheet(name):
    return client().open_by_key(SPREADSHEET_ID).worksheet(name)




def _get_sheet_values():
    global _CACHE

    now = time.time()

    # usa cache se valida
    if _CACHE["values"] is not None and (now - _CACHE["timestamp"] < TTL):
        return _CACHE["values"]

    # una sola richiesta al foglio
    ws = worksheet("SELEZIONE")
    values = ws.get_all_values()

    _CACHE["values"] = values
    _CACHE["timestamp"] = now

    return values


def get_players():
    values = _get_sheet_values()
    header = values[0]  # se serve in futuro

    return values[0][jump_giocatri:ultimo_giocatore]

def get_prove():
    values = _get_sheet_values()
    header = values[0]  # se serve in futuro

    return values[0][jump_giocatri - n_prove:jump_giocatri]


def get_actions(bonus_malus=False):
    values = _get_sheet_values()
    header = values[0]

    # costruzione "tipo get_all_records" ma senza seconda chiamata
    headers = header
    records = [
        dict(zip(headers, row))
        for row in values[1:]
        if len(row) > 0
    ]

    if bonus_malus:
        excluded = ('')
    else:
        excluded = ('', 'B', 'M')

    return [r['AZIONE'] for r in records if r.get('CODICE') not in excluded]
    
def get_actions_no_last5(giocatore):

    azioni = get_actions()

    ws_storico = worksheet("STORICO")
    all_records = ws_storico.get_all_records()

    last_week = max([r['Settimana'] for r in all_records] + [0])
        
    if len(all_records) > 0:
        df = pd.DataFrame(all_records).query(f'Settimana == {last_week}')

        last5 = set(df.query(f'Giocatore == "{giocatore}"')['Azione'])
        
        return set(azioni) - last5
    
    return set(azioni)

def get_azioni_results():

    all_records = _get_sheet_values()

    header = all_records[0]
    all_records = [
        dict(zip(header, row))
        for row in all_records[1:]
        if len(row) > 0
    ]

    return pd.DataFrame([{
            'Azione':r['AZIONE'],
            'Punteggio':r['PNT'],
            'Verificato venerdì':r['SKYLINE'],
            'Verificato lunedì':r['BIG lunedì'],
            'Verificato mercoledì':r['BIG mercoledì'],
            'Verificato bonus/malus':r['SPECIALE CONCERTI']
        } for r in all_records if r['CODICE'] not in ('', 'B', 'M')])



def get_classifica():
    ws = worksheet("CLASSIFICA")
    df = pd.DataFrame(ws.get_all_records())[['PARTECIPANTI', 'CLASSIFICA']].rename(
        columns={
            'PARTECIPANTI': 'Giocatore',
            'CLASSIFICA': 'Punteggio'
        }
    )
    df.index = df.index+1
    df.index.name = 'Posizione'
    return df

def save_prove(prova, azioni):
    ws = worksheet("SELEZIONE")

    prove = get_prove()

    col_map = {g: i + 1 + jump_giocatri - n_prove for i, g in enumerate(prove)}
    c = col_map.get(prova)

    if not c:
        raise ValueError(f"Prova non trovata: {prova}")

    row_values = ws.col_values(2)[jump_azione-1:ultima_azione]
    row_map = {a: i + jump_azione for i, a in enumerate(row_values)}

    updates = []

    # set delle azioni selezionate
    for a in azioni:
        r = row_map.get(a)
        if r:
            updates.append((r, c, "SI"))

    cell_list = ws.range(
        min(row_map.values()),
        c,
        max(row_map.values()),
        c
    )

    # mappa veloce row -> value
    value_map = {r: v for r, v in row_map.items()}
    for a in azioni:
        r = row_map.get(a)
        if r:
            value_map[r] = "SI"

    for cell in cell_list:
        if cell.row in value_map:
            cell.value = value_map[cell.row]

    ws.update_cells(cell_list)

def save_picks(giocatore, azioni):
    ws = worksheet("SELEZIONE")

    # =========================
    # 1. LETTURA HEADER (1 chiamata)
    # =========================
    giocatori = get_players()

    col_map = {g: i + 1 + jump_giocatri for i, g in enumerate(giocatori)}
    c = col_map.get(giocatore)

    if not c:
        raise ValueError(f"Giocatore non trovato: {giocatore}")

    # =========================
    # 2. LETTURA AZIONI (1 chiamata)
    # =========================
    row_values = ws.col_values(2)[jump_azione-1:ultima_azione]
    row_map = {a: i + jump_azione for i, a in enumerate(row_values)}

    # =========================
    # 3. PREPARA TUTTI I VALORI IN MEMORIA
    # =========================
    # Evitiamo update_cell (N chiamate)
    updates = []

    # reset tutte le righe
    for azione, r in row_map.items():
        updates.append((r, c, "NO"))

    # set delle azioni selezionate
    for a in azioni:
        r = row_map.get(a)
        if r:
            updates.append((r, c, "SI"))

    # =========================
    # 4. ESEGUI UPDATE IN BATCH
    # =========================
    # gspread non ha batch update_cell diretto → usiamo update con range
    cell_list = ws.range(
        min(row_map.values()),
        c,
        max(row_map.values()),
        c
    )

    # mappa veloce row -> value
    value_map = {r: "NO" for r in row_map.values()}
    for a in azioni:
        r = row_map.get(a)
        if r:
            value_map[r] = "SI"

    for cell in cell_list:
        if cell.row in value_map:
            cell.value = value_map[cell.row]

    ws.update_cells(cell_list)

def salva_pronostici():
    ws_selezione = worksheet("SELEZIONE")
    ws_pronostici = worksheet("PRONOSTICI")
    
    # Prima pulisce il foglio PRONOSTICI
    ws_pronostici.clear()
    
    rng = to_a1_range(jump_azione - 1, ultima_azione, jump_giocatri, ultimo_giocatore)
    data = ws_selezione.get(rng)
    ws_pronostici.update(values=data, range_name=rng, value_input_option='USER_ENTERED')

def get_punteggi_azioni():
    ws_parametri = worksheet("PARAMETRI_PUNTEGGIO")
    ws_selezione = worksheet("SELEZIONE")
    
    # Legge i dati dal foglio PARAMETRI_PUNTEGGIO
    data = ws_parametri.get_all_values()
    if len(data) < 5:
        return pd.DataFrame()
    
    # Salta le prime 4 righe (metadata) e usa la riga 5 come header
    header_row = 4  # riga 5 (0-indexed)
    df_parametri = pd.DataFrame(data[header_row+1:], columns=data[header_row])
    
    # Legge le azioni dal foglio SELEZIONE per il mapping codice -> nome
    values = _get_sheet_values()
    header = values[0]
    records = [
        dict(zip(header, row))
        for row in values[1:]
        if len(row) > 0
    ]
    
    # Crea mapping codice -> nome azione
    codice_to_nome = {r['CODICE']: r['AZIONE'] for r in records if r.get('CODICE')}
    
    # Filtra solo i codici presenti in PARAMETRI_PUNTEGGIO
    df_parametri = df_parametri[df_parametri['Codice azione'].isin(codice_to_nome.keys())]
    
    # Aggiunge il nome dell'azione
    df_parametri['Azione'] = df_parametri['Codice azione'].map(codice_to_nome)
    
    # Rinomina le colonne per il grafico
    df_result = df_parametri.rename(columns={
        'N. selezioni': 'Selezioni',
        'Punteggio': 'Punteggio'
    })
    
    # Seleziona solo le colonne necessarie
    df_result = df_result[['Azione', 'Punteggio', 'Selezioni']]
    
    return df_result

def refresh_cache():
    global _CACHE
    _CACHE["timestamp"] = 0  # Forza il refresh della cache
    _CACHE["values"] = None

def to_a1_range(r1, r2, c1, c2):
    start = rowcol_to_a1(r1 + 1, c1 + 1)
    end = rowcol_to_a1(r2, c2)
    return f"{start}:{end}"

def archivia():
    ws_storico = worksheet("STORICO")
    ws_selezione = worksheet("SELEZIONE")
    ws_totale = worksheet("TOTALE")
    ws_pronostici = worksheet("PRONOSTICI")

    # Leggi i giocatori direttamente dal foglio SELEZIONE per consistenza
    header = ws_selezione.row_values(1)
    giocatori = header[jump_giocatri:ultimo_giocatore]

    # Leggi le azioni direttamente dal foglio SELEZIONE per consistenza
    values = ws_selezione.get_all_values()
    header = values[0]
    records = [
        dict(zip(header, row))
        for row in values[1:]
        if len(row) > 0
    ]
    azioni = [r['AZIONE'] for r in records if r.get('CODICE') != '']
    

    last_week = max([r['Settimana'] for r in ws_storico.get_all_records()] + [0])
    
    ############################# RIPRISTINA PRONOSTICI #############################
    # Copia i pronostici salvati nel foglio SELEZIONE
    rng = to_a1_range(jump_azione - 1, ultima_azione, jump_giocatri, ultimo_giocatore)
    data = ws_pronostici.get(rng)
    
    # Correzione: uso diretto del range invece del mapping complesso che causava shift
    rng_write = to_a1_range(jump_azione - 1, ultima_azione, jump_giocatri, ultimo_giocatore)
    ws_selezione.update(values=data, range_name=rng_write, value_input_option='USER_ENTERED')
    ##########################################################
    


    ############################# STORICO #############################
    rng = to_a1_range(0, ultima_azione + righe_bonus_malus, 0, ultimo_giocatore)
    data = ws_selezione.get(rng)

    df = pd.DataFrame(data[1:], columns=data[0])
    df = df.loc[~df['CODICE'].isin(['', 'B', 'M'])]

    df_long = []

    for idx, row in df.iterrows():
        for g, v in row.items():
            if v == 'SI' and g in giocatori:
                df_long.append({'Giocatore':g, 'Azione': row['AZIONE']}) 

    df_long = pd.DataFrame(df_long)

    df_long['Settimana'] = last_week + 1

    res_azioni = get_azioni_results()

    df_long = df_long.merge(res_azioni, on='Azione')

    ws_storico.append_rows([(r['Giocatore'], r['Azione'], r['Settimana'], r['Punteggio'], r['Verificato venerdì'], r['Verificato lunedì'], r['Verificato mercoledì'], r['Verificato bonus/malus']) for idx, r in df_long.iterrows()],
                           value_input_option='USER_ENTERED')
    ##########################################################
    
    ############################# PUNTEGGI #############################
    rng = to_a1_range(ultima_azione + righe_bonus_malus,ultima_azione + righe_bonus_malus+1, jump_giocatri, ultimo_giocatore)
    punteggi = ws_selezione.get(rng)

    cell_list = ws_totale.range(3, 2 + last_week, 3 + len(giocatori) - 1,  2 + last_week)

    for i, cell in enumerate(cell_list):
        cell.value = punteggi[0][i]

    ws_totale.update_cells(cell_list, value_input_option='USER_ENTERED')
    ##########################################################

    ############################# SCONTRI DIRETTI #############################
    punteggi_dict = {g: punteggi[0][i] for i, g in enumerate(giocatori) if i < len(punteggi[0])}
    aggiorna_scontri_diretti(punteggi_dict)
    ##########################################################################

    ############################# RESET SELEZIONI #############################
    cell_list = ws_selezione.range(jump_azione, jump_giocatri - colonne_verifica + 1, ultima_azione , ultimo_giocatore)

    for cell in cell_list:
        cell.value = 'NO'

    ws_selezione.update_cells(cell_list)

    cell_list = ws_selezione.range(ultima_azione, jump_giocatri - colonne_verifica + 1, ultima_azione + righe_bonus_malus, jump_giocatri)

    for cell in cell_list:
        cell.value = 'NO'

    ws_selezione.update_cells(cell_list)
    ##########################################################
    
    ############################# REFRESH CACHE #############################
    refresh_cache()
    ##########################################################


SCARTO_MINIMO = 9


def _parse_num(val):
    if val is None or val == "":
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    return float(str(val).replace(",", "."))


def get_accoppiamenti():
    ws = worksheet("ACCOPPIAMENTI")
    records = ws.get_all_records()
    return pd.DataFrame(records)


def get_punteggi_attuali():
    ws_selezione = worksheet("SELEZIONE")
    header = ws_selezione.row_values(1)
    giocatori = header[jump_giocatri:ultimo_giocatore]
    rng = to_a1_range(
        ultima_azione + righe_bonus_malus,
        ultima_azione + righe_bonus_malus + 1,
        jump_giocatri,
        ultimo_giocatore,
    )
    punteggi = ws_selezione.get(rng)
    row = punteggi[0] if punteggi else []
    result = {}
    for i, g in enumerate(giocatori):
        val = _parse_num(row[i]) if i < len(row) else 0.0
        result[g] = int(val) if val.is_integer() else val
    return result


def get_classifica_scontri():
    ws_tot = worksheet("TOTALE_SCONTRI")
    values = ws_tot.get_all_values()
    if len(values) < 3:
        return pd.DataFrame(columns=["Giocatore", "Punti"])

    header = values[1]
    tot_col = header.index("TOTALE") if "TOTALE" in header else len(header) - 1
    rows = []
    for row in values[2:]:
        if not row or not row[0]:
            continue
        punti = _parse_num(row[tot_col]) if tot_col < len(row) else 0.0
        rows.append({"Giocatore": row[0], "Punti": int(punti) if punti.is_integer() else punti})

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("Punti", ascending=False).reset_index(drop=True)
        df.index = df.index + 1
        df.index.name = "Posizione"
    return df


def aggiorna_scontri_diretti(punteggi_dict):
    ws_acc = worksheet("ACCOPPIAMENTI")
    ws_tot = worksheet("TOTALE_SCONTRI")

    all_values = ws_acc.get_all_values()
    if len(all_values) < 2:
        return

    header = all_values[0]
    idx_giornata = header.index("Giornata")
    idx_g1 = header.index("Giocatore 1")
    idx_g2 = header.index("Giocatore 2")
    idx_p1 = header.index("Punti 1")
    idx_p2 = header.index("Punti 2")
    idx_res = header.index("Risultato")
    idx_pc1 = header.index("Punti Classifica 1")
    idx_pc2 = header.index("Punti Classifica 2")

    # Trova la prima giornata con Risultato vuoto
    target_giornata = None
    for row in all_values[1:]:
        if len(row) > idx_giornata and row[idx_giornata]:
            res_val = row[idx_res] if len(row) > idx_res else ""
            if str(res_val).strip() == "":
                target_giornata = str(row[idx_giornata]).strip()
                break

    if target_giornata is None:
        return

    player_week_points = {}
    updates = []

    for r_idx, row in enumerate(all_values[1:], start=2):
        if len(row) <= idx_giornata or str(row[idx_giornata]).strip() != target_giornata:
            continue

        g1 = row[idx_g1].strip()
        g2 = row[idx_g2].strip()

        if g2 == "RIPOSO":
            p1 = _parse_num(punteggi_dict.get(g1, 0))
            p2 = 0
            pc1, pc2 = 3, 0
            res = "Riposo"
        elif g1 == "RIPOSO":
            p1 = 0
            p2 = _parse_num(punteggi_dict.get(g2, 0))
            pc1, pc2 = 0, 3
            res = "Riposo"
        else:
            p1 = _parse_num(punteggi_dict.get(g1, 0))
            p2 = _parse_num(punteggi_dict.get(g2, 0))
            if abs(p1 - p2) < SCARTO_MINIMO:
                pc1, pc2 = 1, 1
                res = "Pareggio"
            elif p1 > p2:
                pc1, pc2 = 3, 0
                res = f"Vittoria {g1}"
            else:
                pc1, pc2 = 0, 3
                res = f"Vittoria {g2}"

        if g1 != "RIPOSO":
            player_week_points[g1] = pc1
        if g2 != "RIPOSO":
            player_week_points[g2] = pc2

        updates.append({
            "range": f"{rowcol_to_a1(r_idx, idx_p1 + 1)}:{rowcol_to_a1(r_idx, idx_pc2 + 1)}",
            "values": [[p1, p2, res, pc1, pc2]],
        })

    if updates:
        ws_acc.batch_update(updates, value_input_option="USER_ENTERED")

    # Aggiorna TOTALE_SCONTRI
    tot_values = ws_tot.get_all_values()
    if len(tot_values) >= 3:
        tot_header = tot_values[1]
        if target_giornata in tot_header:
            col_idx = tot_header.index(target_giornata) + 1
            tot_updates = []
            for r_idx, row in enumerate(tot_values[2:], start=3):
                if row and row[0] in player_week_points:
                    tot_updates.append({
                        "range": rowcol_to_a1(r_idx, col_idx),
                        "values": [[player_week_points[row[0]]]],
                    })
            if tot_updates:
                ws_tot.batch_update(tot_updates, value_input_option="USER_ENTERED")


