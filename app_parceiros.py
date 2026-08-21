import json
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, firestore
import streamlit as st

# --- CONEXÃO FIREBASE ---
if not firebase_admin._apps:
    if "firebase_json" in st.secrets:
        cred_dict = json.loads(st.secrets["firebase_json"])
        cred = credentials.Certificate(cred_dict)
        firebase_admin.initialize_app(cred)
    else:
        st.error("Chave 'firebase_json' não encontrada nos Secrets!")
        st.stop()

db = firestore.client()

# --- AUTENTICAÇÃO ---
USUARIOS = {"admin": "1234", "marcio": "transapp2026", "parceiro1": "senha123"}

if "logado" not in st.session_state:
    st.session_state.logado = False
if "usuario" not in st.session_state:
    st.session_state.usuario = ""

if not st.session_state.logado:
    st.title("🔒 Login - Portal PARCEIROS APP")
    usr = st.text_input("Usuário")
    pwd = st.text_input("Senha", type="password")
    if st.button("Entrar"):
        if usr.lower() in USUARIOS and USUARIOS[usr.lower()] == pwd:
            st.session_state.logado = True
            st.session_state.usuario = usr.upper()
            st.rerun()
        else:
            st.error("Usuário ou senha incorretos!")
    st.stop()

# --- TELA PRINCIPAL ---
col1, col2 = st.columns([4, 1])
with col1:
    st.title("🔴 Portal de Inadimplentes - PARCEIROS")
    st.caption(f"Usuário Conectado: **{st.session_state.usuario}**")
with col2:
    if st.button("Sair"):
        st.session_state.logado = False
        st.session_state.usuario = ""
        st.rerun()

# --- FORMULÁRIO DE CADASTRO ---
st.subheader("Cadastrar Nova Restrição")
with st.form("form_cadastro", clear_on_submit=True):
    cpf = st.text_input("CPF*")
    nome = st.text_input("Nome Completo*")
    telefone = st.text_input("Telefone")
    valor = st.text_input("Valor R$", value="0.00")
    motivo = st.text_input("Motivo da Restrição / OBS*")

    if st.form_submit_button("Salvar Negativação"):
        cpf_limpo = cpf.replace(".", "").replace("-", "").strip()
        if not cpf_limpo or not nome.strip() or not motivo.strip():
            st.error("Preencha CPF, Nome e Motivo!")
        else:
            doc_ref = db.collection("restricoes").document(cpf_limpo)
            if doc_ref.get().exists:
                st.warning("Este CPF já consta na base de dados!")
            else:
                doc_ref.set({
                    "cpf": cpf.strip(),
                    "nome": nome.strip().upper(),
                    "telefone": telefone.strip(),
                    "valor": valor.strip(),
                    "motivo": motivo.strip(),
                    "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
                    "cadastrado_por": st.session_state.usuario,
                })
                st.success(f"Cliente {nome.upper()} cadastrado com sucesso!")
                st.rerun()

# --- TABELA E BAIXA ---
st.divider()
st.subheader("Base de Clientes Restritos")

docs = db.collection("restricoes").stream()
lista = [d.to_dict() for d in docs]

if lista:
    st.dataframe(lista, use_container_width=True)

    opcoes = {f"{c['nome']} (CPF: {c['cpf']})": c["cpf"] for c in lista}
    sel = st.selectbox("Selecione para dar baixa:", list(opcoes.keys()))

    if st.button("Remover Restrição"):
        doc_id = opcoes[sel].replace(".", "").replace("-", "").strip()
        db.collection("restricoes").document(doc_id).delete()
        st.success("Restrição removida com sucesso!")
        st.rerun()
else:
    st.info("Nenhum cliente negativado na base.")