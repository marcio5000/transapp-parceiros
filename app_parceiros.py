import json
import os
from datetime import datetime
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import streamlit as st

diretorio_atual = os.path.dirname(os.path.abspath(__file__))

# --- CADASTRO DE USUÁRIOS E SENHAS ---
USUARIOS_AUTORIZADOS = {
    "admin": "1234",
    "marcio": "transapp2026",
    "parceiro1": "senha123",
}


def conectar_google_sheets():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]

    # 1. Prioridade no PC: Tenta usar o arquivo credentials.json local
    caminho_credenciais = os.path.join(diretorio_atual, "credentials.json")
    if os.path.exists(caminho_credenciais):
        creds = ServiceAccountCredentials.from_json_keyfile_name(
            caminho_credenciais, scope
        )
        client = gspread.authorize(creds)
        return client.open("PARCEIROS APP").sheet1

    # 2. Prioridade na Nuvem: Tenta ler dos Secrets do Streamlit Cloud
    try:
        if "gcp_service_account" in st.secrets:
            creds_dict = dict(st.secrets["gcp_service_account"])
            if "private_key" in creds_dict:
                creds_dict["private_key"] = creds_dict["private_key"].replace(
                    "\\n", "\n"
                )
            creds = ServiceAccountCredentials.from_json_keyfile_dict(
                creds_dict, scope
            )
            client = gspread.authorize(creds)
            return client.open("PARCEIROS APP").sheet1
    except Exception:
        pass

    st.error(
        "Arquivo 'credentials.json' não encontrado na pasta do projeto nem nas configurações da nuvem!"
    )
    st.stop()


st.set_page_config(
    page_title="PARCEIROS APP - Acesso Restrito", page_icon="🔒", layout="wide"
)

# --- CONTROLE DE SESSÃO / LOGIN ---
if "logado" not in st.session_state:
    st.session_state.logado = False
if "usuario_atual" not in st.session_state:
    st.session_state.usuario_atual = ""


def realizar_login():
    usuario = st.session_state.txt_usuario.strip().lower()
    senha = st.session_state.txt_senha.strip()

    if usuario in USUARIOS_AUTORIZADOS and USUARIOS_AUTORIZADOS[usuario] == senha:
        st.session_state.logado = True
        st.session_state.usuario_atual = usuario.upper()
    else:
        st.error("Usuário ou senha incorretos!")


# --- TELA DE LOGIN ---
if not st.session_state.logado:
    st.title("🔒 Login de Acesso - PARCEIROS APP")
    st.write("Identifique-se para acessar a base de restrições do Google Drive.")

    with st.form("form_login"):
        st.text_input("Usuário", key="txt_usuario")
        st.text_input("Senha", type="password", key="txt_senha")
        st.form_submit_button("Entrar no Sistema", on_click=realizar_login)
    st.stop()

# --- TELA PRINCIPAL (PÓS-LOGIN) ---
col_head1, col_head2 = st.columns([4, 1])
with col_head1:
    st.title("🔴 Portal de Inadimplentes - PARCEIROS APP")
    st.caption(f"Usuário Conectado: **{st.session_state.usuario_atual}**")

with col_head2:
    if st.button("Sair / Logout"):
        st.session_state.logado = False
        st.session_state.usuario_atual = ""
        st.rerun()

# --- FORMULÁRIO DE CADASTRO ---
st.subheader("Cadastrar Nova Restrição")
with st.form("form_inadimplente", clear_on_submit=True):
    col1, col2, col3 = st.columns([2, 3, 2])

    with col1:
        cpf = st.text_input("CPF (Apenas números ou formatado)*")
    with col2:
        nome = st.text_input("Nome Completo*")
    with col3:
        telefone = st.text_input("Telefone de Contato")

    col4, col5 = st.columns([2, 5])
    with col4:
        valor = st.text_input("Valor do Débito (R$)", value="0.00")
    with col5:
        motivo = st.text_input("Motivo da Restrição / OBS*")

    btn_salvar = st.form_submit_button("Salvar Negativação")

    if btn_salvar:
        cpf_limpo = cpf.strip()
        nome_limpo = nome.strip().upper()
        motivo_limpo = motivo.strip()

        if not cpf_limpo or not nome_limpo or not motivo_limpo:
            st.error("Preencha CPF, Nome e Motivo!")
        else:
            try:
                sheet = conectar_google_sheets()
                todos = sheet.get_all_records()

                for item in todos:
                    if str(item.get("CPF")).strip() == cpf_limpo:
                        st.warning("Este CPF já consta na lista de inadimplentes!")
                        st.stop()

                novo_id = len(todos) + 1
                dt_atual = datetime.now().strftime("%d/%m/%Y %H:%M")
                responsavel = st.session_state.usuario_atual

                sheet.append_row([
                    novo_id,
                    cpf_limpo,
                    nome_limpo,
                    telefone.strip(),
                    valor.strip() or "0.00",
                    motivo_limpo,
                    dt_atual,
                    responsavel,
                ])

                st.success(f"Cliente {nome_limpo} registrado por {responsavel}!")
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao salvar no Google Drive: {e}")

# --- LISTA E EXCLUSÃO ---
st.divider()
st.subheader("Base de Clientes Restritos")

try:
    sheet = conectar_google_sheets()
    dados_brutos = sheet.get_all_values()

    if len(dados_brutos) > 1:
        registros = dados_brutos[1:]
        dados_tabela = [
            {
                "ID": r[0] if len(r) > 0 else "",
                "CPF": r[1] if len(r) > 1 else "",
                "Nome": r[2] if len(r) > 2 else "",
                "Telefone": r[3] if len(r) > 3 else "",
                "Débito R$": r[4] if len(r) > 4 else "",
                "Motivo": r[5] if len(r) > 5 else "",
                "Data Cadastro": r[6] if len(r) > 6 else "",
                "Cadastrado Por": r[7] if len(r) > 7 else "LOCAL",
            }
            for r in registros
        ]
        st.dataframe(dados_tabela, use_container_width=True)

        st.subheader("Dar Baixa em Restrição")
        opcoes_remocao = {
            f"ID: {r[0]} - {r[2]} (CPF: {r[1]})": r[1]
            for r in registros
            if len(r) > 2
        }

        if opcoes_remocao:
            selecionado = st.selectbox(
                "Selecione o cliente para dar baixa:",
                list(opcoes_remocao.keys()),
            )

            if st.button("Remover Restrição"):
                cpf_remover = opcoes_remocao[selecionado]
                celula = sheet.find(cpf_remover)
                if celula:
                    sheet.delete_rows(celula.row)
                    st.success("Removido com sucesso do Google Sheets!")
                    st.rerun()
                else:
                    st.error("CPF não localizado na planilha.")
    else:
        st.info("Nenhum cliente negativado na base.")
except Exception as e:
    st.error(f"Erro ao carregar dados do Google Drive: {e}")
