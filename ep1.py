import streamlit as st
import pandas as pd
import os
import plotly.express as px

# =====================================================
# 🎯 FORMATAÇÃO
# =====================================================
def formatar_real(valor):
    if pd.isna(valor):
        return "R$ 0,00"
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def formatar_valor(valor):
    if pd.isna(valor) or valor == 0:
        return "R$ 0"

    if valor >= 1_000_000_000:
        return f"R$ {valor/1_000_000_000:,.1f} bi".replace(",", "X").replace(".", ",").replace("X", ".")
    elif valor >= 1_000_000:
        return f"R$ {valor/1_000_000:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")
    elif valor >= 1_000:
        return f"R$ {valor/1_000:,.1f} mil".replace(",", "X").replace(".", ",").replace("X", ".")
    else:
        return formatar_real(valor)

def calcular_execucao(pago, aprovado):
    if isinstance(pago, pd.Series):
        return (pago / aprovado.replace(0, pd.NA) * 100).fillna(0)
    if aprovado == 0 or pd.isna(aprovado):
        return 0
    return (pago / aprovado) * 100


# =====================================================
# 📥 LEITURA COM AUTO-UPDATE
# =====================================================
@st.cache_data
def ler_excel(caminho, mod_time):
    df = pd.read_excel(caminho)
    return df


# =====================================================
# 🚀 APP
# =====================================================
st.set_page_config(layout="wide")
st.title("📊 Dashboard Executivo - Emendas DF")

arquivo = "emendas_v2.xlsx"

if not os.path.exists(arquivo):
    st.error("Arquivo não encontrado")
    st.stop()

ultima_mod = os.path.getmtime(arquivo)
df = ler_excel(arquivo, ultima_mod)

if df.empty:
    st.error("Sem dados")
    st.stop()

# =====================================================
# 🧹 LIMPEZA SEGURA (CORREÇÃO DEFINITIVA)
# =====================================================
df.columns = df.columns.str.strip()

for col in ["Aprovado", "Pago"]:
    if col in df.columns:

        # ✅ Se já for número, não altera
        if pd.api.types.is_numeric_dtype(df[col]):
            continue

        # ✅ Só trata se for texto
        df[col] = (
            df[col]
            .astype(str)
            .str.replace("R$", "", regex=False)
            .str.replace(" ", "", regex=False)
            .str.replace(r"\.", "", regex=True)
            .str.replace(",", ".", regex=False)
        )

        df[col] = pd.to_numeric(df[col], errors="coerce")

# =====================================================
# 🎛️ FILTROS
# =====================================================
st.sidebar.header("Filtros")

df_f = df.copy()

anos = sorted(df["Ano"].dropna().unique())
sel_anos = st.sidebar.multiselect("Ano", anos, default=anos)
df_f = df_f[df_f["Ano"].isin(sel_anos)]

autores = sorted(df["Autor"].dropna().unique())
sel_aut = st.sidebar.multiselect("Parlamentar", autores)
if sel_aut:
    df_f = df_f[df_f["Autor"].isin(sel_aut)]

orgaos = sorted(df["Órgão"].dropna().unique())
sel_org = st.sidebar.multiselect("Órgão", orgaos)
if sel_org:
    df_f = df_f[df_f["Órgão"].isin(sel_org)]

# =====================================================
# 📊 KPI
# =====================================================
total_aprov = df_f["Aprovado"].sum()
total_pago = df_f["Pago"].sum()
exec_total = calcular_execucao(total_pago, total_aprov)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Registros", len(df_f))
col2.metric("Aprovado", formatar_valor(total_aprov))
col3.metric("Pago", formatar_valor(total_pago))
col4.metric("Execução", f"{exec_total:.1f}%")

# ✅ DEBUG (pode apagar depois)
st.write("Total Aprovado (numérico):", total_aprov)
st.write("Total Pago (numérico):", total_pago)

# =====================================================
# 🧠 NARRATIVA
# =====================================================
st.subheader("🧠 Insights Automáticos")

resumo = (
    df_f.groupby("Autor")[["Aprovado", "Pago"]]
    .sum()
    .reset_index()
)

resumo["Execucao"] = calcular_execucao(resumo["Pago"], resumo["Aprovado"])

if not resumo.empty:
    top = resumo.loc[resumo["Aprovado"].idxmax()]
    best = resumo.loc[resumo["Execucao"].idxmax()]
    worst = resumo.loc[resumo["Execucao"].idxmin()]

    st.markdown(f"""
- **Maior volume aprovado:** {top['Autor']} ({formatar_valor(top['Aprovado'])})
- **Melhor execução:** {best['Autor']} ({best['Execucao']:.1f}%)
- **Menor execução:** {worst['Autor']} ({worst['Execucao']:.1f}%)

💰 Total aprovado: {formatar_valor(total_aprov)}  
💵 Total pago: {formatar_valor(total_pago)}  
📊 Execução geral: **{exec_total:.1f}%**
""")

# =====================================================
# 🚨 ALERTA
# =====================================================
st.subheader("🚨 Alertas")

risco = resumo[resumo["Execucao"] < 40]

if not risco.empty:
    st.warning("Parlamentares com baixa execução (<40%)")
    st.dataframe(
        risco.style.format({
            "Aprovado": formatar_real,
            "Pago": formatar_real,
            "Execucao": "{:.1f}%"
        })
    )

# =====================================================
# 🏆 RANKING
# =====================================================
ranking = resumo.sort_values("Aprovado", ascending=False)

st.subheader("🏆 Ranking Parlamentares")

fig = px.bar(
    ranking.head(10),
    x="Aprovado",
    y="Autor",
    orientation="h",
    text=ranking.head(10)["Aprovado"].apply(formatar_valor)
)

fig.update_traces(textposition="outside")
st.plotly_chart(fig, use_container_width=True)


# =====================================================
# 🏥 BENEFICIÁRIOS (VALORES PAGOS POR ÓRGÃO)
# =====================================================
benef = (
    df_f.groupby("Órgão")[["Aprovado", "Pago"]]
    .sum()
    .reset_index()
)

benef = benef.sort_values("Pago", ascending=False)

st.subheader("🏥 Valores pagos por órgão")

fig_benef = px.bar(
    benef.head(20),
    x="Pago",
    y="Órgão",
    orientation="h",
    text=benef.head(20)["Pago"].apply(formatar_valor),
    title="Top 20 Órgãos por Valor Pago"
)

fig_benef.update_traces(textposition="outside")

st.plotly_chart(fig_benef, use_container_width=True)

# =====================================================
# ⚖️ APROVAÇÃO VS EXECUÇÃO
# =====================================================
st.subheader("⚖️ Aprovação vs Execução")

fig2 = px.scatter(
    ranking,
    x="Aprovado",
    y="Execucao",
    size="Pago",
    color="Autor",
    hover_data={
        "Aprovado": ":,.2f",
        "Pago": ":,.2f",
        "Execucao": True
    }
)

st.plotly_chart(fig2, use_container_width=True)

# ✅ EXPLICAÇÃO RESTAURADA (IMPORTANTE)
st.info("""
📊 **Como interpretar o gráfico:**

- ➡️ Eixo horizontal (direita): parlamentares com maior volume de recursos aprovados  
- 🔼 Eixo vertical (acima): maior eficiência na execução (% pago sobre aprovado)  
- 🔵 Tamanho da bolha: volume total pago  

🎯 **Leitura estratégica:**

- 🔝 Parte superior direita → parlamentares mais eficientes e com maior impacto financeiro  
- ⚠️ Parte inferior direita → grande volume aprovado, mas baixa execução (possível gargalo)  
- ✅ Parte superior esquerda → menor volume, mas alta eficiência  

👉 Ideal: estar no quadrante **superior direito** (alto volume + alta execução)
""")

# =====================================================
# 🔥 HEATMAP
# =====================================================
st.subheader("🔥 Heatmap Ano x Parlamentar")

heat = (
    df_f.groupby(["Ano", "Autor"])["Pago"]
    .sum()
    .reset_index()
)

pivot = heat.pivot(index="Autor", columns="Ano", values="Pago").fillna(0)

fig3 = px.imshow(pivot, aspect="auto")
st.plotly_chart(fig3, use_container_width=True)

# =====================================================
# 📋 BASE FORMATADA
# =====================================================
st.subheader("📋 Base de Dados")

st.dataframe(
    df_f.style.format({
        "Aprovado": formatar_real,
        "Pago": formatar_real
    }),
    use_container_width=True
)
