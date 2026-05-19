import streamlit as st
import pandas as pd
import random
from datetime import datetime, timedelta

# ----------------- CONFIGURAÇÃO DO GOOGLE SHEETS -----------------
# Link oficial e corrigido da sua planilha
URL_PLANILHA = "https://docs.google.com/spreadsheets/d/194FzP1yDHGjYB4Y4CX_p6uwPlGXHTuofpYgmcH4_u9s/edit?usp=sharing"

def obter_url_csv(aba_nome):
    """Extrai o ID da planilha corretamente e gera o link de exportação CSV limpo."""
    try:
        if "/d/" in URL_PLANILHA:
            # Correção cirúrgica na extração do ID da URL
            id_planilha = URL_PLANILHA.split("/d/")[1].split("/")[0]
            return f"https://docs.google.com/spreadsheets/d/{id_planilha}/export?format=csv&sheet={aba_nome}"
    except Exception as e:
        st.error(f"Erro interno ao processar o link: {e}")
    return ""
# -----------------------------------------------------------------

st.set_page_config(page_title="Gerador de Escala", page_icon="🗓️", layout="wide")
st.title("🎵 Gerador de Escala de Músicos Web")

def obter_domingos(mes, ano):
    domingos = []
    try:
        data = datetime(ano, mes, 1)
        while data.month == mes:
            if data.weekday() == 6:  # 6 é Domingo
                domingos.append(data.strftime("%d/%m/%Y"))
            data += timedelta(days=1)
    except Exception:
        pass
    return domingos

def carregar_dados():
    """Lê os dados reais da planilha compartilhada do Google."""
    try:
        url_integrantes = obter_url_csv("Integrantes")
        url_restricoes = obter_url_csv("Restricoes")
        
        if not url_integrantes or not url_restricoes:
            return pd.DataFrame(), pd.DataFrame()
            
        df_int = pd.read_csv(url_integrantes)
        df_rest = pd.read_csv(url_restricoes)
        
        # Remove espaços invisíveis dos títulos das colunas
        df_int.columns = [c.strip() for c in df_int.columns]
        df_rest.columns = [c.strip() for c in df_rest.columns]
        
        return df_int, df_rest
    except Exception as e:
        st.error(f"Não foi possível ler as abas do Google Sheets. Verifique a internet.\nDetalhes: {e}")
        return pd.DataFrame(), pd.DataFrame()

df_musicos, df_restricoes = carregar_dados()

aba_escala, aba_ver_musicos = st.tabs(["🗓️ Gerar Escala", "👥 Ver Equipe"])

# --- ABA 1: GERAR ESCALA ---
with aba_escala:
    st.subheader("Configurar Nova Agenda")
    col1, col2, col3 = st.columns(3)
    with col1:
        mes = st.number_input("Mês (MM)", min_value=1, max_value=12, value=datetime.now().month)
    with col2:
        ano = st.number_input("Ano (AAAA)", min_value=2024, max_value=2100, value=datetime.now().year)
    with col3:
        st.write("")
        st.write("")
        btn_gerar = st.button("🚀 Gerar Agenda Dinâmica", use_container_width=True)

    if btn_gerar:
        if df_musicos.empty or "Nome" not in df_musicos.columns:
            st.warning("Preencha ou revise os dados da sua planilha do Google antes de gerar!")
        else:
            # Remove linhas vazias ou exemplos da planilha
            df_limpo = df_musicos[df_musicos["Nome"].dropna().astype(str).str.strip() != ""].copy()
            df_limpo["Nome"] = df_limpo["Nome"].astype(str).str.strip()
            df_limpo["Instrumento"] = df_limpo["Instrumento"].astype(str).str.strip()
            df_limpo["Folga_Domingo"] = pd.to_numeric(df_limpo["Folga_Domingo"]).fillna(0).astype(int)
            df_limpo["Contador_Participacoes"] = pd.to_numeric(df_limpo["Contador_Participacoes"]).fillna(0).astype(int)

            if df_limpo.empty:
                st.info("Sua planilha online foi detectada, mas está sem músicos cadastrados.")
            else:
                domingos = obter_domingos(mes, ano)
                
                # Coleta todos os instrumentos da planilha
                instrumentos = df_limpo["Instrumento"].unique().tolist()
                colunas_dinamicas = ["Data"] + sorted(instrumentos)
                
                # Define vagas automaticamente (2 para vocal, 1 para o resto)
                vagas_por_dia = {col: (2 if col.lower() == "vocal" else 1) for col in colunas_dinamicas if col != "Data"}
                historico_trabalho = dict(zip(df_limpo["Nome"], df_limpo["Contador_Participacoes"]))
                
                escala_final = []
                
                for idx, data_domingo in enumerate(domingos):
                    num_domingo = idx + 1
                    
                    bloqueados = []
                    if not df_restricoes.empty and "Data" in df_restricoes.columns and "Nome" in df_restricoes.columns:
                        bloqueados = df_restricoes[df_restricoes["Data"].astype(str).str.strip() == data_domingo]["Nome"].dropna().astype(str).str.strip().tolist()
                    
                    folguistas = df_limpo[df_limpo["Folga_Domingo"] == num_domingo]["Nome"].tolist()
                    indisponiveis = set(bloqueados + folguistas)
                    
                    candidatos_dia = df_limpo[~df_limpo["Nome"].isin(indisponiveis)].copy()
                    escala_do_dia = {"Data": data_domingo}
                    
                    for instrumento, qtd in vagas_por_dia.items():
                        candidatos_inst = candidatos_dia[candidatos_dia["Instrumento"] == instrumento].copy()
                        
                        if len(candidatos_inst) >= qtd:
                            candidatos_inst["Peso"] = candidatos_inst["Nome"].map(historico_trabalho)
                            candidatos_inst = candidatos_inst.sample(frac=1).reset_index(drop=True)
                            candidatos_inst = candidatos_inst.sort_values(by="Peso", ascending=True)
                            
                            sorteados = candidatos_inst["Nome"].head(qtd).tolist()
                            escala_do_dia[instrumento] = ", ".join(sorteados)
                            
                            for s in sorteados:
                                historico_trabalho[s] += 1
                            candidatos_dia = candidatos_dia[~candidatos_dia["Nome"].isin(sorteados)]
                        else:
                            escala_do_dia[instrumento] = "⚠️ -  "
                    
                    escala_final.append(escala_do_dia)
                
                df_resultado = pd.DataFrame(escala_final)
                st.session_state["ultima_escala"] = df_resultado
                st.session_state["mes_ano"] = f"{mes:02d}/{ano}"

    if "ultima_escala" in st.session_state:
        df_res = st.session_state["ultima_escala"]
        st.success(f"🎯 Escala de {st.session_state['mes_ano']} gerada!")
        st.dataframe(df_res, use_container_width=True, hide_index=True)
        
        st.markdown("### 📢 Publicar e Compartilhar")
        c1, c2 = st.columns(2)
        
        with c1:
            excel_data = df_res.to_csv(index=False).encode('utf-8')
            st.download_button(
                "📥 Salvar Arquivo da Escala (Excel/CSV)", 
                data=excel_data, 
                file_name=f"escala_{st.session_state['mes_ano'].replace('/', '_')}.csv", 
                mime="text/csv",
                use_container_width=True
            )
            
        with c2:
            texto_whats = f" Bars *ESCALA DE MÚSICOS - {st.session_state['mes_ano']}*\n\n"
            for _, linha in df_res.iterrows():
                texto_whats += f"📅 *Domingo: {linha['Data']}*\n"
                for col in df_res.columns:
                    if col != "Data":
                        emoji = "🎤" if col.lower() == "vocal" else "🎸" if col.lower() in ["violão", "guitarra"] else "🥁" if col.lower() == "bateria" else "🎹" if col.lower() == "teclado" else "🎻" if col.lower() == "baixo" else "🎵"
                        texto_whats += f"{emoji} {col}: {linha[col]}\n"
                texto_whats += "──────────────────\n"
            
            link_whatsapp = f"https://whatsapp.com{__import__('urllib').parse.quote(texto_whats)}"
            st.link_button("🟢 Enviar Direto para o WhatsApp", link_whatsapp, use_container_width=True)
            
        with st.expander("📋 Ver texto formatado para copiar manualmente"):
            st.text_area("Texto para copiar:", value=texto_whats, height=250)

# --- ABA 2: VER INTEGRANTES ATUAIS ---
with aba_ver_musicos:
    st.subheader("Músicos Sincronizados com o Google Sheets")
    st.markdown(f"[🔗 Clique aqui para abrir e editar a sua Planilha do Google]({URL_PLANILHA})")
    if not df_musicos.empty:
        st.dataframe(df_musicos.dropna(how='all'), use_container_width=True, hide_index=True)
