import streamlit as st
import anthropic
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
import re

# ── CONFIG PAGE ──
st.set_page_config(
    page_title="Pitch Simplifier DISC — IAMPACT",
    page_icon="🚀",
    layout="centered"
)

# ── STYLES ──
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@700;800&family=DM+Mono:wght@300;400&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Mono', monospace;
    background-color: #0d0d0d;
    color: #f0ede6;
}

.stApp { background-color: #0d0d0d; }

h1, h2, h3 {
    font-family: 'Syne', sans-serif !important;
    font-weight: 800 !important;
    color: #f0ede6 !important;
}

.big-title {
    font-family: 'Syne', sans-serif;
    font-size: 2.8rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    line-height: 1.05;
    color: #f0ede6;
    margin-bottom: 4px;
}

.subtitle {
    font-family: 'DM Mono', monospace;
    font-size: 0.85rem;
    color: #6b6b6b;
    margin-bottom: 40px;
}

.label-tag {
    font-size: 0.65rem;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: #6b6b6b;
    margin-bottom: 6px;
}

.result-box {
    background: #161616;
    border: 1px solid #2a2a2a;
    padding: 24px;
    font-size: 0.9rem;
    line-height: 1.9;
    white-space: pre-wrap;
    margin-top: 20px;
    border-radius: 2px;
}

.disc-D { border-left: 3px solid #e85d3a !important; }
.disc-I { border-left: 3px solid #f5c842 !important; }
.disc-S { border-left: 3px solid #5ec97a !important; }
.disc-C { border-left: 3px solid #5b9cf6 !important; }

.stTextInput > div > div > input,
.stTextArea > div > div > textarea {
    background-color: #161616 !important;
    border: 1px solid #2a2a2a !important;
    color: #f0ede6 !important;
    font-family: 'DM Mono', monospace !important;
    border-radius: 2px !important;
}

.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: #555 !important;
    box-shadow: none !important;
}

.stButton > button {
    background-color: #f0ede6 !important;
    color: #0d0d0d !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 700 !important;
    font-size: 0.85rem !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
    border: none !important;
    border-radius: 2px !important;
    padding: 14px 24px !important;
    width: 100% !important;
    transition: all 0.2s !important;
}

.stButton > button:hover {
    background-color: #d4d0c9 !important;
}

.stRadio > div {
    display: flex;
    flex-direction: row;
    gap: 12px;
}

.stRadio label {
    background: #161616;
    border: 1px solid #2a2a2a;
    padding: 12px 20px;
    cursor: pointer;
    font-family: 'Syne', sans-serif;
    font-weight: 700;
    color: #6b6b6b;
    transition: all 0.2s;
}

.stSelectbox > div > div {
    background-color: #161616 !important;
    border: 1px solid #2a2a2a !important;
    color: #f0ede6 !important;
    border-radius: 2px !important;
}

.stAlert {
    background-color: #161616 !important;
    border: 1px solid #2a2a2a !important;
    color: #f0ede6 !important;
}

hr {
    border-color: #2a2a2a !important;
    margin: 32px 0 !important;
}

footer { display: none; }
#MainMenu { display: none; }
</style>
""", unsafe_allow_html=True)

# ── DISC DATA ──
DISC_PROFILES = {
    "D — Dominant": {
        "color": "#e85d3a",
        "desc": "Direct, orienté résultats, pas le temps à perdre. Chiffres et bénéfices concrets uniquement.",
        "persona": "une personne Dominante (profil D DISC) : directe, orientée résultats, qui n'a pas le temps à perdre. Elle veut savoir concrètement ce qu'elle gagne, combien ça coûte, et quand ça commence. Aucune fioriture, aucune émotion inutile. Chiffres et bénéfices concrets uniquement."
    },
    "I — Influent": {
        "color": "#f5c842",
        "desc": "Enthousiaste, sociable, motivé par la reconnaissance et le fun. Vends le rêve et la transformation.",
        "persona": "une personne Influente (profil I DISC) : enthousiaste, sociale, motivée par la reconnaissance et le fun. Elle veut être inspirée, sentir que c'est pour elle, visualiser sa transformation. Langage vivant, émotionnel, exemples de situations concrètes."
    },
    "S — Stable": {
        "color": "#5ec97a",
        "desc": "Cherche la sécurité, la confiance, le pas-à-pas. Rassure, explique le processus, zéro pression.",
        "persona": "une personne Stable (profil S DISC) : calme, soucieuse de sécurité et d'harmonie, qui prend ses décisions lentement. Elle veut être rassurée, comprendre le processus étape par étape, savoir qu'il n'y a aucun risque. Ton doux, bienveillant, jamais de pression."
    },
    "C — Consciencieux": {
        "color": "#5b9cf6",
        "desc": "Analytique, veut des preuves, méfiant par défaut. Donne des détails, de la logique, de la structure.",
        "persona": "une personne Consciencieuse (profil C DISC) : analytique, méthodique, qui a besoin de preuves avant de décider. Elle veut comprendre la méthodologie, voir des données, des témoignages concrets, une structure claire. Pas d'hyperboles, que des faits vérifiables et une logique imparable."
    }
}

# ── GOOGLE SHEETS ──
def save_to_sheets(name, email):
    try:
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds_dict = dict(st.secrets["gcp_service_account"])
        creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
        client = gspread.authorize(creds)
        sheet = client.open_by_key(st.secrets["SHEET_ID"]).sheet1
        sheet.append_row([name, email, datetime.now().strftime("%d/%m/%Y %H:%M")])
        return True
    except Exception as e:
        st.warning(f"Impossible d'enregistrer le contact : {e}")
        return False

# ── ANTHROPIC ──
def generate_pitch(pitch, persona):
    client = anthropic.Anthropic(api_key=st.secrets["ANTHROPIC_API_KEY"])
    system = """Tu es un expert en communication persuasive et en psychologie des profils DISC.
Tu aides des coachs et praticiens du bien-être à adapter leur pitch commercial pour qu'il soit ultra-clair, simple, et parfaitement adapté à leur interlocuteur.

TON STYLE : Tu reformules comme si tu expliquais à un grand-parent. Langage simple, concret, sans jargon. Pas de bullshit marketing générique.

FORMAT DE RÉPONSE :
1. **VERSION SIMPLIFIÉE** (2-3 phrases max, langage de tous les jours, zéro jargon)
2. **VERSION ADAPTÉE DISC** (pitch complet adapté au profil, 5-8 phrases, avec les bons leviers psychologiques du profil)
3. **FORMULE D'ACCROCHE** (une phrase choc pour ouvrir la conversation, max 15 mots)

Sois direct, chirurgical, efficace. Pas de blabla d'introduction."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        system=system,
        messages=[{
            "role": "user",
            "content": f"Voici mon pitch brut :\n---\n{pitch}\n---\n\nReformule-le pour {persona}."
        }]
    )
    return message.content[0].text

# ── SESSION STATE ──
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "user_name" not in st.session_state:
    st.session_state.user_name = ""

# ══════════════════════════════════════
# ÉCRAN 1 — FORMULAIRE D'ACCÈS
# ══════════════════════════════════════
if not st.session_state.authenticated:

    st.markdown('<div class="label-tag">GPT Outil IAMPACT</div>', unsafe_allow_html=True)
    st.markdown('<div class="big-title">Pitch Simplifier DISC</div>', unsafe_allow_html=True)
    st.markdown('<div class="subtitle">→ Adapte ton discours en 30 secondes</div>', unsafe_allow_html=True)

    st.markdown("---")

    name = st.text_input("Ton prénom", placeholder="Marie")
    email = st.text_input("Ton adresse e-mail", placeholder="marie@exemple.fr")

    if st.button("Accéder à l'outil →"):
        if not name.strip():
            st.error("⚠ Ton prénom est requis.")
        elif not re.match(r"[^@]+@[^@]+\.[^@]+", email.strip()):
            st.error("⚠ Adresse e-mail invalide.")
        else:
            save_to_sheets(name.strip(), email.strip())
            st.session_state.authenticated = True
            st.session_state.user_name = name.strip()
            st.rerun()

    st.markdown('<p style="font-size:0.7rem;color:#6b6b6b;margin-top:16px;">Tes infos restent entre nous — pas de spam, pas de revente. 🤝</p>', unsafe_allow_html=True)

# ══════════════════════════════════════
# ÉCRAN 2 — L'OUTIL
# ══════════════════════════════════════
else:
    st.markdown('<div class="label-tag">GPT Outil IAMPACT</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="big-title">Bonjour {st.session_state.user_name} 👋</div>', unsafe_allow_html=True)
    st.markdown('<div class="subtitle">→ Simplifie et adapte ton pitch en 30 secondes</div>', unsafe_allow_html=True)

    st.markdown("---")

    tab1, tab2 = st.tabs(["👵 Traducteur Grand-Parent", "🎯 Pitch DISC"])

    # ── ONGLET 1 — GRAND-PARENT ──
    with tab1:
        st.markdown('<div class="label-tag" style="margin-top:20px;">Ton texte brut</div>', unsafe_allow_html=True)
        texte_gp = st.text_area(
            "",
            placeholder="Colle ici n'importe quel texte : offre, bio, post, jargon incompréhensible... Ta mamie va tout comprendre.",
            height=200,
            label_visibility="collapsed",
            key="gp_input"
        )

        if st.button("Traduire en langage mamie →", key="gp_btn"):
            if not texte_gp.strip():
                st.error("⚠ Colle un texte ci-dessus.")
            else:
                with st.spinner("Traduction en cours..."):
                    client = anthropic.Anthropic(api_key=st.secrets["ANTHROPIC_API_KEY"])
                    message = client.messages.create(
                        model="claude-sonnet-4-20250514",
                        max_tokens=1000,
                        system="""Tu es un traducteur de jargon. Ton job : prendre n'importe quel texte compliqué et le reformuler comme si tu l'expliquais à une grand-mère de 75 ans qui n'a jamais entendu parler de coaching, de marketing ou de développement personnel.

Règles absolues :
- Zéro jargon. Zéro anglicisme. Zéro terme technique.
- Phrases courtes. Maximum 15 mots par phrase.
- Utilise des analogies du quotidien (cuisine, jardinage, famille...).
- Sois chaleureux, simple, concret.

FORMAT :
1. **EN DEUX MOTS** (résume en 1 phrase ce que c'est)
2. **VERSION GRAND-PARENT** (le texte reformulé, simple et clair)
3. **CE QUE ÇA CHANGE CONCRÈTEMENT** (2-3 bénéfices en langage de tous les jours)

Pas d'intro, pas de blabla.""",
                        messages=[{"role": "user", "content": f"Traduis ce texte :\n\n{texte_gp.strip()}"}]
                    )
                    result_gp = message.content[0].text

                st.markdown(f"""
                <div class="result-box" style="border-left: 3px solid #f0ede6;">
{result_gp}
                </div>
                """, unsafe_allow_html=True)

                st.download_button(
                    label="📋 Télécharger",
                    data=result_gp,
                    file_name="version_grand_parent.txt",
                    mime="text/plain",
                    key="gp_download"
                )

    # ── ONGLET 2 — DISC ──
    with tab2:
        st.markdown('<div class="label-tag" style="margin-top:20px;">Profil DISC de ton interlocuteur</div>', unsafe_allow_html=True)
        selected = st.selectbox(
            "",
            list(DISC_PROFILES.keys()),
            label_visibility="collapsed"
        )
        profile = DISC_PROFILES[selected]
        st.markdown(f'<p style="font-size:0.8rem;color:#6b6b6b;margin-bottom:24px;">💡 {profile["desc"]}</p>', unsafe_allow_html=True)

        st.markdown('<div class="label-tag">Ton pitch brut</div>', unsafe_allow_html=True)
        pitch = st.text_area(
            "",
            placeholder="Colle ici ton pitch, ta présentation, ton offre... N'importe quel niveau de polish. L'outil s'occupe du reste.",
            height=200,
            label_visibility="collapsed",
            key="disc_input"
        )

        if st.button("Simplifier & adapter →", key="disc_btn"):
            if not pitch.strip():
                st.error("⚠ Colle ton pitch dans le champ ci-dessus.")
            else:
                with st.spinner("Génération en cours..."):
                    result = generate_pitch(pitch.strip(), profile["persona"])

                disc_letter = selected[0]
                st.markdown(f"""
                <div class="result-box disc-{disc_letter}">
{result}
                </div>
                """, unsafe_allow_html=True)

                st.download_button(
                    label="📋 Télécharger le pitch",
                    data=result,
                    file_name=f"pitch_disc_{disc_letter}.txt",
                    mime="text/plain",
                    key="disc_download"
                )

    st.markdown("---")
    st.markdown('<p style="font-size:0.65rem;color:#6b6b6b;">IAMPACT — Outil interne · Propulsé par Claude</p>', unsafe_allow_html=True)
