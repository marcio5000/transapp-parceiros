import json
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, firestore
import pandas as pd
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

# --- USUÁRIOS FIXOS ADMIN ---
USUARIOS_FIXOS = {
    "admin": "1234",
    "marcio": "transapp2026",
}


def validar_login_parceiro(usuario_input, senha_input):
    usr_clean = usuario_input.strip().lower()
    pwd_clean = senha_input.strip()

    # 1. Administradores Fixos
    if usr_clean in USUARIOS_FIXOS and USUARIOS_FIXOS[usr_clean] == pwd_clean:
        return True, True  # (valido, eh_admin)

    # 2. Parceiros (Firebase)
    try:
        doc = db.collection("usuarios_parceiros").document(usr_clean).get()
        if doc.exists:
            dados = doc.to_dict()
            if str(dados.get("senha")).strip() == pwd_clean:
                return True, False  # (valido, eh_admin)
    except Exception as e:
        st.error(f"Erro ao validar login no banco: {e}")

    return False, False


if "logado" not in st.session_state:
    st.session_state.logado = False
if "usuario" not in st.session_state:
    st.session_state.usuario = ""
if "eh_admin" not in st.session_state:
    st.session_state.eh_admin = False

# --- TELA DE LOGIN ---
if not st.session_state.logado:
    st.title("🔒 Login - Portal PARCEIROS APP")
    usr = st.text_input("Usuário")
    pwd = st.text_input("Senha", type="password")
    if st.button("Entrar"):
        valido, eh_admin = validar_login_parceiro(usr, pwd)
        if valido:
            st.session_state.logado = True
            st.session_state.usuario = usr.strip().upper()
            st.session_state.eh_admin = eh_admin
            st.rerun()
        else:
            st.error("Usuário ou senha incorretos!")
    st.stop()

# --- TELA PRINCIPAL (PÓS-LOGIN) ---
col1, col2 = st.columns([4, 1])
with col1:
    st.title("🔴 Portal de Inadimplentes - PARCEIROS")
    perfil_txt = (
        "ADMINISTRADOR" if st.session_state.eh_admin else "PARCEIRO COMUM"
    )
    st.caption(
        f"Usuário Conectado: **{st.session_state.usuario}** ({perfil_txt})"
    )
with col2:
    if st.button("Sair"):
        st.session_state.logado = False
        st.session_state.usuario = ""
        st.session_state.eh_admin = False
        st.rerun()

# --- FORMULÁRIO DE CADASTRO ---
st.subheader("Cadastrar Nova Restrição")
with st.form("form_cadastro", clear_on_submit=True):
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        cpf = st.text_input("CPF*")
    with col_f2:
        cnh = st.text_input("CNH")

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
                    "cnh": cnh.strip(),
                    "nome": nome.strip().upper(),
                    "telefone": telefone.strip(),
                    "valor": valor.strip(),
                    "motivo": motivo.strip(),
                    "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
                    "cadastrado_por": st.session_state.usuario,
                })
                st.success(f"Cliente {nome.upper()} cadastrado com sucesso!")
                st.rerun()

# --- TABELA E CONSULTA DE CLIENTES ---
st.divider()
st.subheader("Base de Clientes Restritos")

docs = db.collection("restricoes").stream()
lista = [d.to_dict() for d in docs]

if lista:
    # 🔍 CAMPO DE CONSULTA EM CIMA DA TABELA
    termo_busca = st.text_input(
        "🔍 Consultar por Nome, CPF ou CNH:",
        placeholder="Digite o nome, CPF ou CNH para filtrar...",
    )

    # Converte os dados para DataFrame para controlar a ordem das colunas
    df = pd.DataFrame(lista)

    # Garante a existência dos campos mesmo que algum registro antigo não tenha
    for col in [
        "nome",
        "cpf",
        "cnh",
        "telefone",
        "valor",
        "motivo",
        "data",
        "cadastrado_por",
    ]:
        if col not in df.columns:
            df[col] = ""

    # ORDEM SOLICITADA DAS COLUNAS
    ordem_colunas = [
        "nome",
        "cpf",
        "cnh",
        "telefone",
        "valor",
        "motivo",
        "data",
        "cadastrado_por",
    ]
    df = df[ordem_colunas]

    # Renomeia para exibição bonita na tabela
    df.columns = [
        "NOME",
        "CPF",
        "CNH",
        "TELEFONE",
        "VALOR R$",
        "MOTIVO",
        "DATA CADASTRO",
        "CADASTRADO POR",
    ]

    # Aplicação do Filtro de Busca
    if termo_busca.strip():
        busca = termo_busca.strip().lower()
        df = df[
            df["NOME"].astype(str).str.lower().str.contains(busca)
            | df["CPF"].astype(str).str.lower().str.contains(busca)
            | df["CNH"].astype(str).str.lower().str.contains(busca)
        ]

    # Exibe a tabela organizada
    st.dataframe(df, use_container_width=True, hide_index=True)

    # RESTRICAO DE EXCLUSÃO: Apenas Administrador pode dar baixa
    if st.session_state.eh_admin:
        st.subheader("Dar Baixa em Restrição (Acesso Admin)")
        opcoes = {f"{c['nome']} (CPF: {c['cpf']})": c["cpf"] for c in lista}
        sel = st.selectbox("Selecione para dar baixa:", list(opcoes.keys()))

        if st.button("Remover Restrição"):
            doc_id = opcoes[sel].replace(".", "").replace("-", "").strip()
            db.collection("restricoes").document(doc_id).delete()
            st.success("Restrição removida com sucesso!")
            st.rerun()
    else:
        st.info(
            "🔒 A exclusão/baixa de restrições é restrita ao administrador do"
            " sistema."
        )
else:
    st.info("Nenhum cliente negativado na base.")
