import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import pulp
import itertools
from io import BytesIO

# --- CONFIGURACIÓN ---
st.set_page_config(page_title="Software DMS - Caracterización Profesional", layout="wide")

# 1. BASE DE DATOS MAESTRA (11 Sustratos con T0, T10, T50, T100)
if 'db' not in st.session_state:
    st.session_state.db = pd.DataFrame([
        {"Nombre": "Tezontle", "MO": 0.0, "Precio": 0.82, "T0": 37.32, "T10": 27.64, "T50": 13.18, "T100": 9.04},
        {"Nombre": "Perlita", "MO": 0.0, "Precio": 11.0, "T0": 93.0, "T10": 60.0, "T50": 20.0, "T100": 10.0},
        {"Nombre": "Arena del rio", "MO": 0.0, "Precio": 1.25, "T0": 38.1, "T10": 31.0, "T50": 15.0, "T100": 5.0},
        {"Nombre": "Gravas", "MO": 0.0, "Precio": 0.95, "T0": 41.5, "T10": 11.5, "T50": 5.0, "T100": 2.0},
        {"Nombre": "Lana de roca", "MO": 0.0, "Precio": 19.0, "T0": 95.0, "T10": 70.0, "T50": 30.0, "T100": 15.0},
        {"Nombre": "Vermiculita", "MO": 0.0, "Precio": 8.50, "T0": 92.0, "T10": 55.0, "T50": 25.0, "T100": 12.0},
        {"Nombre": "Fibra de Coco", "MO": 95.6, "Precio": 2.65, "T0": 94.5, "T10": 72.0, "T50": 35.0, "T100": 20.0},
        {"Nombre": "Peat Moss", "MO": 98.0, "Precio": 5.0, "T0": 91.0, "T10": 67.9, "T50": 30.5, "T100": 15.0},
        {"Nombre": "Aserrín de Pino", "MO": 98.2, "Precio": 0.50, "T0": 86.0, "T10": 44.8, "T50": 15.0, "T100": 5.0},
        {"Nombre": "Cascarilla Arroz", "MO": 95.0, "Precio": 0.75, "T0": 79.0, "T10": 36.5, "T50": 10.0, "T100": 2.0},
        {"Nombre": "Composta", "MO": 42.5, "Precio": 1.15, "T0": 53.8, "T10": 35.3, "T50": 15.0, "T100": 8.0}
    ])

menu = st.sidebar.radio("MENÚ DMS", ["Base de Datos y Curva", "Diseño de Mezclas"])

# ==========================================
# MÓDULO 1: CÁLCULOS DE LA CURVA (image_222dbc.jpg)
# ==========================================
if menu == "Base de Datos y Curva":
    st.header("🗃️ Caracterización Física del Sustrato")
    col_a, col_b, col_c = st.columns([1, 1, 1.5])
    
    with col_a:
        st.subheader("Sección A: Datos Laboratorio")
        sel = st.selectbox("Sustrato (11 disponibles):", st.session_state.db["Nombre"].tolist())
        d = st.session_state.db[st.session_state.db["Nombre"] == sel].iloc[0]
        st.write(f"**MO:** {d['MO']}% | **Precio:** ${d['Precio']}/L")
        st.info(f"Humedad a 0cm: {d['T0']}% \nHumedad a 10cm: {d['T10']}% \nHumedad a 50cm: {d['T50']}% \nHumedad a 100cm: {d['T100']}%")

    with col_b:
        st.subheader("Sección B: Características")
        # Fórmulas exactas del software original
        ept = d['T0']
        ms = 100 - ept
        ca = d['T0'] - d['T10']
        afd = d['T10'] - d['T50']
        ar = d['T50'] - d['T100']
        add = d['T100']
        
        res_calc = pd.DataFrame({
            "Variable Técnica": ["ADD (Difícilmente Disp.)", "AR (Retenida)", "AFD (Fácilmente Disp.)", "CA (Capacidad Aire)", "EPT (Porosidad Total)", "MS (Material Sólido)"],
            "Valor (%)": [add, ar, afd, ca, ept, ms]
        })
        st.table(res_calc)

    with col_c:
        st.subheader("Sección C: Curva de Desorción")
        fig = go.Figure()
        # Representación de la Fase Sólida (MS)
        fig.add_trace(go.Scatter(x=[0, 100], y=[ept, ept], fill='tozeroy', name='MS (Fase Sólida)', fillcolor='rgba(80,80,80,0.8)', line_color='black'))
        # Curva de Humedad
        fig.add_trace(go.Scatter(x=[0, 10, 50, 100], y=[d['T0'], d['T10'], d['T50'], d['T100']], mode='lines+markers', name='Humedad Volumétrica', line=dict(color='blue', width=4)))
        
        # Anotaciones de zonas (image_222dbc.jpg)
        fig.add_hline(y=d['T10'], line_dash="dot", annotation_text="CC (10cm)")
        fig.update_layout(xaxis_title="Tensión (cm de agua)", yaxis_title="Humedad (%)", height=450)
        st.plotly_chart(fig, use_container_width=True)

# ==========================================
# MÓDULO 2: DISEÑO DE MEZCLAS (image_223199.jpg)
# ==========================================
else:
    st.header("🧪 Diseño y Optimización por PL")
    c1, c2 = st.columns([1, 2])
    
    with c1:
        st.subheader("F. Restricciones")
        r_mo = st.number_input("MO >= %", value=30.0)
        r_ept = st.number_input("EPT >= %", value=80.0)
        r_ca = st.number_input("CA >= %", value=20.0)
        materiales = st.multiselect("Sustratos Seleccionados:", st.session_state.db["Nombre"].tolist(), default=["Tezontle", "Peat Moss", "Fibra de Coco"])

    with c2:
        if materiales:
            df_opt = st.session_state.db[st.session_state.db["Nombre"].isin(materiales)].copy()
            df_opt['CA_calc'] = df_opt['T0'] - df_opt['T10'] # Cálculo dinámico de CA para la mezcla
            
            if st.button("🚀 Calcular Mezclas Viables"):
                final_results = []
                for r in range(1, len(materiales) + 1):
                    for combo in itertools.combinations(materiales, r):
                        sub = df_opt[df_opt['Nombre'].isin(combo)]
                        prob = pulp.LpProblem("DMS_Mix", pulp.LpMinimize)
                        v = {n: pulp.LpVariable(n, 0, 1) for n in combo}
                        prob += pulp.lpSum([v[n] * sub.loc[sub['Nombre']==n, 'Precio'].values[0] for n in combo])
                        prob += pulp.lpSum([v[n] for n in combo]) == 1
                        # Restricciones
                        prob += pulp.lpSum([v[n] * sub.loc[sub['Nombre']==n, 'MO'].values[0] for n in combo]) >= r_mo
                        prob += pulp.lpSum([v[n] * sub.loc[sub['Nombre']==n, 'T0'].values[0] for n in combo]) >= r_ept
                        prob += pulp.lpSum([v[n] * sub.loc[sub['Nombre']==n, 'CA_calc'].values[0] for n in combo]) >= r_ca
                        
                        prob.solve(pulp.PULP_CBC_CMD(msg=0))
                        
                        status = "Viable" if pulp.LpStatus[prob.status] == 'Optimal' else "No Viable"
                        receta = ", ".join([f"{n}: {v[n].varValue*100:.1f}%" for n in combo if v[n].varValue > 0]) if status == "Viable" else "N/A"
                        final_results.append({"Mezcla": " + ".join(combo), "Estatus": status, "Receta": receta, "Costo": pulp.value(prob.objective) if status == "Viable" else 0})
                
                res_df = pd.DataFrame(final_results).sort_values(by=["Estatus", "Costo"], ascending=[False, True])
                st.session_state.excel_data = res_df
                st.dataframe(res_df, use_container_width=True)

    # Exportación (image_83eb41.png - Corregido sin errores de módulo)
    if 'excel_data' in st.session_state:
        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            st.session_state.excel_data.to_excel(writer, index=False)
        st.download_button("📥 Descargar Reporte Excel", data=buffer.getvalue(), file_name="mezclas_sustratos.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")