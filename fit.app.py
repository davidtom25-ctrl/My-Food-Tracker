import streamlit as st
import sqlite3
import requests
from datetime import date

# --- KONFIGURATION & STYLING (Mobile Optimierung) ---
st.set_page_config(page_title="Performance Tracker", page_icon="💪", layout="centered")

# Custom CSS für einen "App-Look" auf dem Handy
st.markdown("""
    <style>
        .stButton>button { width: 100%; border-radius: 12px; height: 3em; background-color: #2E7D32; color: white; border: none; }
        .stMetric { background-color: #1E1E1E; padding: 15px; border-radius: 15px; box-shadow: 2px 2px 10px rgba(0,0,0,0.5); }
        [data-testid="stSidebar"] { background-color: #121212; }
        .stProgress > div > div > div > div { background-color: #4CAF50; }
        h1, h2, h3 { text-align: center; color: #4CAF50; }
        /* Optimierung für kleine Bildschirme */
        @media (max_value: 600px) {
            .stMetric { margin-bottom: 10px; }
        }
    </style>
""", unsafe_allow_html=True)

# --- DATENBANK LOGIK ---
def init_db():
    conn = sqlite3.connect('fitness_pro.db')
    c = conn.cursor()
    c.execute('CREATE TABLE IF NOT EXISTS profile (id int PRIMARY KEY, weight real, height real, age int, gender text, activity real, protein_goal real)')
    c.execute('CREATE TABLE IF NOT EXISTS logs (date text PRIMARY KEY, cal int, prot int, fiber int, crea int, mag int, om3 int)')
    conn.commit()
    conn.close()

def db_query(query, params=(), fetch=False):
    conn = sqlite3.connect('fitness_pro.db')
    c = conn.cursor()
    c.execute(query, params)
    res = c.fetchone() if fetch else conn.commit()
    conn.close()
    return res

init_db()
today = str(date.today())

# --- API FUNKTION (Open Food Facts) ---
def search_food(query):
    url = f"https://world.openfoodfacts.org/cgi/search.pl?search_terms={query}&search_simple=1&action=process&json=1&page_size=5"
    try:
        response = requests.get(url, timeout=5).json()
        products = []
        for p in response.get('products', []):
            nutrients = p.get('nutriments', {})
            products.append({
                "name": p.get('product_name', 'Unbekannt'),
                "brand": p.get('brands', ''),
                "cal": int(nutrients.get('energy-kcal_100g', 0)),
                "prot": float(nutrients.get('proteins_100g', 0)),
                "fiber": float(nutrients.get('fiber_100g', 0))
            })
        return products
    except:
        return []

# --- PROFIL & ZIELE ---
prof = db_query("SELECT * FROM profile WHERE id=1", fetch=True)
if not prof:
    with st.expander("👋 Setup: Dein Profil einstellen", expanded=True):
        w = st.number_input("Gewicht (kg)", 80.0)
        h = st.number_input("Größe (cm)", 180.0)
        a = st.number_input("Alter", 25)
        g = st.selectbox("Geschlecht", ["Männlich", "Weiblich"])
        act = st.select_slider("Aktivität", options=[1.2, 1.375, 1.55, 1.725], format_func=lambda x: "Büro" if x==1.2 else "Sportler")
        p_goal = st.number_input("Protein Ziel (g/kg)", 2.0)
        if st.button("Speichern"):
            db_query("INSERT OR REPLACE INTO profile VALUES (1,?,?,?,?,?,?)", (w,h,a,g,act,p_goal))
            st.rerun()
    st.stop()

# Zielberechnung
bmr = (10*prof[1] + 6.25*prof[2] - 5*prof[3] + (5 if prof[4]=='Männlich' else -161))
t_cal = int(bmr * prof[5])
t_prot = int(prof[1] * prof[6])
t_fib, t_crea, t_mag, t_om3 = 30, 5, 400, 1500

# Lade heutige Werte
log = db_query("SELECT * FROM logs WHERE date=?", (today,), fetch=True)
if not log:
    db_query("INSERT INTO logs VALUES (?,0,0,0,0,0,0)", (today,))
    log = (today, 0, 0, 0, 0, 0, 0)

cur = {"cal": log[1], "prot": log[2], "fiber": log[3], "crea": log[4], "mag": log[5], "om3": log[6]}

# --- UI DASHBOARD ---
st.title("🔋 Performance Hub")

# Fortschrittsbalken
st.write(f"**Kalorien:** {cur['cal']} / {t_cal} kcal")
st.progress(min(cur['cal']/t_cal, 1.0))

col1, col2 = st.columns(2)
with col1:
    st.metric("Protein", f"{int(cur['prot'])}g / {t_prot}g")
with col2:
    st.metric("Ballaststoffe", f"{int(cur['fiber'])}g / {t_fib}g")

st.divider()

# --- FOOD SUCHE ---
st.subheader("🔍 Lebensmittel suchen")
search_query = st.text_input("z.B. Haferflocken, Magerquark...", placeholder="Tippen zum Suchen")

if search_query:
    results = search_food(search_query)
    if results:
        for r in results:
            with st.container():
                c_a, c_b = st.columns([3, 1])
                c_a.write(f"**{r['name']}** ({r['brand']})\n{r['cal']}kcal | P: {r['prot']}g | B: {r['fiber']}g")
                amount = c_b.number_input("Gramm", 100, key=f"amt_{r['name']}")
                if c_b.button("Add", key=f"btn_{r['name']}"):
                    factor = amount / 100
                    cur['cal'] += int(r['cal'] * factor)
                    cur['prot'] += r['prot'] * factor
                    cur['fiber'] += r['fiber'] * factor
                    db_query("UPDATE logs SET cal=?, prot=?, fiber=? WHERE date=?", (cur['cal'], cur['prot'], cur['fiber'], today))
                    st.success(f"{r['name']} hinzugefügt!")
                    st.rerun()
    else:
        st.warning("Nichts gefunden.")

st.divider()

# --- SUPPLEMENT STACK ---
st.subheader("💊 Daily Supplement Stack")
sc1, sc2, sc3 = st.columns(3)

def log_supp(key, val):
    cur[key] = val
    db_query(f"UPDATE logs SET {key}=? WHERE date=?", (val, today))
    st.rerun()

if sc1.button(f"Kreatin ({t_crea}g)"): log_supp('crea', t_crea)
if sc2.button(f"Magnes. ({t_mag}mg)"): log_supp('mag', t_mag)
if sc3.button(f"Omega3 ({t_om3}mg)"): log_supp('om3', t_om3)

# Status Anzeige für Supps
supp_status = f"{'✅' if cur['crea']>=t_crea else '❌'} Kreatin | {'✅' if cur['mag']>=t_mag else '❌'} Magnes. | {'✅' if cur['om3']>=t_om3 else '❌'} Omega3"
st.info(supp_status)

if st.button("Reset Tag"):
    db_query("UPDATE logs SET cal=0, prot=0, fiber=0, crea=0, mag=0, om3=0 WHERE date=?", (today,))
    st.rerun()