"""
Tablero de Seguimiento - Consultoría Worms Group 2026
Streamlit app with full CRUD, monthly tracking, and analytics.
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import io
from database import (
    init_db, seed_data,
    get_resumen_mensual, update_seguimiento, update_seguimiento_hs_plan,
    bulk_update_seguimiento, get_resumen_anual,
    get_horas_por_empresa, get_horas_por_seccion,
    get_all_empresas, get_all_objetivos, get_tareas_by_objetivo,
    add_tarea, update_tarea, delete_tarea,
    get_config, update_config,
    rename_empresa, add_empresa, delete_empresa,
    get_all_secciones, rename_seccion, update_seccion_orden, add_seccion, delete_seccion,
    update_objetivo, add_objetivo, delete_objetivo,
    get_seguimiento_by_tarea, get_tareas_resumen, get_responsables,
    export_seguimiento_mensual
)
from auth import check_auth, get_current_user, logout

# ---- Page Config ----
st.set_page_config(
    page_title="Seguimiento Consultoría 2026",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---- Auth ----
if not check_auth():
    st.stop()

# ---- Init DB ----
init_db()
seed_data()

# ---- Custom CSS ----
st.markdown("""
<style>
    .block-container { padding-top: 1rem; }
    .stMetric { background: #f0f7fc; border-radius: 8px; padding: 12px; }
    div[data-testid="stMetricValue"] { font-size: 1.8rem; }
    .status-pendiente { color: #888; }
    .status-en_progreso { color: #f39c12; font-weight: 600; }
    .status-completado { color: #27ae60; font-weight: 600; }
    .status-bloqueado { color: #e74c3c; font-weight: 600; }
    .section-header { background: #1a5276; color: white; padding: 8px 16px; border-radius: 6px; margin: 8px 0; }
    .mini-header { background: #2c3e50; color: white; padding: 4px 12px; border-radius: 4px; margin: 4px 0; font-size: 0.85rem; }
</style>
""", unsafe_allow_html=True)

# ---- Sidebar ----
MESES = ['Enero','Febrero','Marzo','Abril','Mayo','Junio',
         'Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']

st.sidebar.title("📊 Consultoría 2026")
user = get_current_user()
user_name = user.get("name") or user.get("login", "Usuario")
avatar = user.get("avatar_url", "")
if avatar:
    st.sidebar.image(avatar, width=48)
st.sidebar.markdown(f"**{user_name}** — Encargado de Reporting")
if st.sidebar.button("🚪 Cerrar sesión", use_container_width=True):
    logout()
st.sidebar.divider()

page = st.sidebar.radio("Navegación", [
    "🏠 Dashboard",
    "📅 Seguimiento Mensual",
    "📋 Gestión de Tareas",
    "🔍 Detalle por Tarea",
    "📈 Análisis Anual",
    "⚙️ Configuración"
])

config = get_config()
fee = float(config.get('fee_mensual', 2500))
capacidad = float(config.get('capacidad_hs', 35))

st.sidebar.divider()
st.sidebar.metric("Fee mensual", f"USD {fee:,.0f}")
st.sidebar.metric("Capacidad", f"{capacidad:.0f} hs/mes")

# ============================================================
# DASHBOARD
# ============================================================
if page == "🏠 Dashboard":
    st.title("Dashboard — Seguimiento Consultoría 2026")

    # Month selector
    mes_actual = st.selectbox("Mes", range(1, 13), index=3, format_func=lambda x: MESES[x-1])

    data = get_resumen_mensual(2026, mes_actual)
    if not data:
        st.warning("No hay datos para este mes.")
        st.stop()

    df = pd.DataFrame(data)

    # KPI Cards
    total_plan = df['hs_plan'].sum()
    total_real = df['hs_real'].sum()
    desvio = total_real - total_plan
    avg_avance = df['avance'].mean()
    tareas_bloqueadas = len(df[df['estado'] == 'bloqueado'])
    tareas_completadas = len(df[df['estado'] == 'completado'])

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Hs Planificadas", f"{total_plan:.1f}")
    c2.metric("Hs Reales", f"{total_real:.1f}", delta=f"{desvio:+.1f}", delta_color="inverse")
    c3.metric("Avance Promedio", f"{avg_avance:.0f}%")
    c4.metric("Capacidad", f"{capacidad:.0f} hs")
    c5.metric("Completadas", f"{tareas_completadas}/{len(df)}")
    c6.metric("Bloqueadas", f"{tareas_bloqueadas}", delta=f"{tareas_bloqueadas}" if tareas_bloqueadas > 0 else None, delta_color="inverse")

    st.divider()

    # Charts
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Horas por Empresa")
        emp_data = get_horas_por_empresa(2026, mes_actual)
        if emp_data:
            df_emp = pd.DataFrame(emp_data)
            fig = go.Figure()
            fig.add_trace(go.Bar(name='Planificado', x=df_emp['empresa'], y=df_emp['plan'], marker_color='#1a5276'))
            fig.add_trace(go.Bar(name='Real', x=df_emp['empresa'], y=df_emp['real'], marker_color='#2ecc71'))
            fig.add_hline(y=capacidad, line_dash="dash", line_color="#e74c3c",
                         annotation_text=f"Capacidad: {capacidad}h")
            fig.update_layout(barmode='group', height=350, margin=dict(t=30, b=30))
            st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("Horas por Sección")
        sec_data = get_horas_por_seccion(2026, mes_actual)
        if sec_data:
            df_sec = pd.DataFrame(sec_data)
            fig2 = px.pie(df_sec, values='plan', names='seccion',
                         color_discrete_sequence=['#1a5276', '#2ecc71', '#f39c12', '#e74c3c'])
            fig2.update_layout(height=350, margin=dict(t=30, b=30))
            st.plotly_chart(fig2, use_container_width=True)

    # Status overview table
    st.subheader("Estado por Objetivo")
    status_df = df.groupby(['seccion', 'obj_num', 'objetivo']).agg(
        hs_plan=('hs_plan', 'sum'),
        hs_real=('hs_real', 'sum'),
        avance=('avance', 'mean'),
    ).reset_index()
    status_df['avance'] = status_df['avance'].round(0).astype(int)
    status_df.columns = ['Sección', '#', 'Objetivo', 'Hs Plan', 'Hs Real', 'Avance %']

    st.dataframe(status_df, use_container_width=True, hide_index=True,
                 column_config={
                     "Avance %": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d%%"),
                 })

    # Blocked tasks alert
    blocked = df[df['estado'] == 'bloqueado']
    if not blocked.empty:
        st.subheader("⚠️ Tareas Bloqueadas")
        for _, b in blocked.iterrows():
            st.error(f"**{b['empresa']}** — Obj {b['obj_num']}: {b['actividad'][:80]} | Dep: {b['dependencias']}")

    # Export
    st.divider()
    export_data = export_seguimiento_mensual(2026, mes_actual)
    if export_data:
        df_export = pd.DataFrame(export_data)
        csv = df_export.to_csv(index=False).encode('utf-8')
        st.download_button("📥 Exportar mes a CSV", data=csv,
                          file_name=f"seguimiento_{MESES[mes_actual-1]}_2026.csv",
                          mime="text/csv")


# ============================================================
# SEGUIMIENTO MENSUAL
# ============================================================
elif page == "📅 Seguimiento Mensual":
    st.title("Seguimiento Mensual")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        mes = st.selectbox("Mes", range(1, 13), index=3, format_func=lambda x: MESES[x-1], key="seg_mes")
    with col2:
        filtro_empresa = st.multiselect("Filtrar por empresa",
            [e['nombre'] for e in get_all_empresas()],
            default=[e['nombre'] for e in get_all_empresas()])
    with col3:
        responsables = get_responsables()
        filtro_resp = st.multiselect("Filtrar por responsable", responsables, default=responsables)

    data = get_resumen_mensual(2026, mes)
    if not data:
        st.info("No hay datos.")
        st.stop()

    df = pd.DataFrame(data)
    if filtro_empresa:
        df = df[df['empresa'].isin(filtro_empresa)]
    if filtro_resp:
        df = df[df['responsable'].isin(filtro_resp)]

    # Quick stats for filtered view
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tareas visibles", len(df))
    c2.metric("Hs Plan", f"{df['hs_plan'].sum():.1f}")
    c3.metric("Hs Real", f"{df['hs_real'].sum():.1f}")
    c4.metric("Avance prom.", f"{df['avance'].mean():.0f}%")

    st.divider()

    # Collect changes for bulk save
    if 'pending_changes' not in st.session_state:
        st.session_state.pending_changes = {}

    # Group by section
    current_section = None
    for _, row in df.iterrows():
        if row['seccion'] != current_section:
            current_section = row['seccion']
            st.markdown(f'<div class="section-header">{current_section}</div>', unsafe_allow_html=True)

        estado_icon = {"pendiente": "⬜", "en_progreso": "🟡", "completado": "✅", "bloqueado": "🔴"}.get(row['estado'], "⬜")
        with st.expander(f"{estado_icon} **Obj {row['obj_num']}** — {row['empresa']}: {row['actividad'][:60]}...", expanded=False):
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                hs_plan_edit = st.number_input("Hs Plan (este mes)", value=float(row['hs_plan']),
                    min_value=0.0, step=0.5, key=f"hp_{row['seg_id']}")
                hs_real = st.number_input("Hs Reales", value=float(row['hs_real']),
                    min_value=0.0, step=0.5, key=f"hr_{row['seg_id']}")
            with c2:
                avance = st.slider("% Avance", 0, 100, int(row['avance']), key=f"av_{row['seg_id']}")
            with c3:
                estado = st.selectbox("Estado",
                    ['pendiente', 'en_progreso', 'completado', 'bloqueado'],
                    index=['pendiente', 'en_progreso', 'completado', 'bloqueado'].index(row['estado']),
                    key=f"st_{row['seg_id']}")
            with c4:
                notas = st.text_area("Notas", value=row['seg_notas'] or '', key=f"nt_{row['seg_id']}", height=100)

            col_info, col_plan, col_save = st.columns([2, 1, 1])
            with col_info:
                st.caption(f"📌 Resp: {row['responsable']} | Dep: {row['dependencias']} | Base: {row['estado_base']}")
                if row['tarea_notas']:
                    st.caption(f"📝 {row['tarea_notas']}")
            with col_plan:
                if hs_plan_edit != float(row['hs_plan']):
                    if st.button("📐 Guardar Hs Plan", key=f"savehp_{row['seg_id']}"):
                        update_seguimiento_hs_plan(row['seg_id'], hs_plan_edit)
                        st.success("Hs plan actualizadas para este mes")
                        st.rerun()
            with col_save:
                if st.button("💾 Guardar", key=f"save_{row['seg_id']}", use_container_width=True):
                    update_seguimiento(row['seg_id'], hs_real, avance, estado, notas)
                    st.success("Guardado")
                    st.rerun()

    # Export
    st.divider()
    export_data = export_seguimiento_mensual(2026, mes)
    if export_data:
        df_export = pd.DataFrame(export_data)
        csv = df_export.to_csv(index=False).encode('utf-8')
        st.download_button("📥 Exportar a CSV", data=csv,
                          file_name=f"seguimiento_{MESES[mes-1]}_2026.csv",
                          mime="text/csv")


# ============================================================
# GESTIÓN DE TAREAS
# ============================================================
elif page == "📋 Gestión de Tareas":
    st.title("Gestión de Tareas")

    tab_ver, tab_nueva, tab_editar = st.tabs(["📋 Ver Tareas", "➕ Nueva Tarea", "✏️ Editar/Eliminar"])

    with tab_ver:
        # Resumen con progreso
        tareas_resumen = get_tareas_resumen()
        if tareas_resumen:
            df_resumen = pd.DataFrame(tareas_resumen)

            # Filter controls
            c1, c2 = st.columns(2)
            with c1:
                ver_empresa = st.multiselect("Empresa", df_resumen['empresa'].unique().tolist(),
                    default=df_resumen['empresa'].unique().tolist(), key="ver_emp")
            with c2:
                ver_seccion = st.multiselect("Sección", df_resumen['seccion'].unique().tolist(),
                    default=df_resumen['seccion'].unique().tolist(), key="ver_sec")

            df_filtered = df_resumen[
                (df_resumen['empresa'].isin(ver_empresa)) &
                (df_resumen['seccion'].isin(ver_seccion))
            ]

            for seccion in df_filtered['seccion'].unique():
                st.markdown(f'<div class="section-header">{seccion}</div>', unsafe_allow_html=True)
                sec_df = df_filtered[df_filtered['seccion'] == seccion]

                for obj_num in sec_df['obj_num'].unique():
                    obj_df = sec_df[sec_df['obj_num'] == obj_num]
                    obj_name = obj_df.iloc[0]['objetivo']

                    with st.expander(f"**Obj {obj_num}: {obj_name}**"):
                        display_df = obj_df[['empresa', 'actividad', 'responsable', 'hs_plan_mes',
                                           'total_hs_real', 'avg_avance', 'meses_completados', 'meses_bloqueados']].copy()
                        display_df.columns = ['Empresa', 'Actividad', 'Responsable', 'Hs/Mes',
                                            'Hs Real (año)', 'Avance %', 'Meses OK', 'Meses Bloq.']
                        display_df['Avance %'] = display_df['Avance %'].fillna(0).astype(int)

                        st.dataframe(display_df, use_container_width=True, hide_index=True,
                                   column_config={
                                       "Avance %": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d%%"),
                                       "Hs/Mes": st.column_config.NumberColumn(format="%.1f"),
                                       "Hs Real (año)": st.column_config.NumberColumn(format="%.1f"),
                                   })

    with tab_nueva:
        st.subheader("Agregar nueva tarea")
        empresas = get_all_empresas()
        objetivos = get_all_objetivos()

        with st.form("nueva_tarea"):
            obj_sel = st.selectbox("Objetivo",
                options=[o['id'] for o in objetivos],
                format_func=lambda x: next(f"Obj {o['numero']}: {o['nombre']}" for o in objetivos if o['id'] == x))
            emp_sel = st.selectbox("Empresa",
                options=[e['id'] for e in empresas],
                format_func=lambda x: next(e['nombre'] for e in empresas if e['id'] == x))
            actividad = st.text_area("Actividad / Descripción")
            c1, c2 = st.columns(2)
            with c1:
                estado_base = st.selectbox("Estado Base", ['new', 'partial', 'exists'])
                hs_plan = st.number_input("Hs/Mes planificadas", min_value=0.0, step=0.5, value=2.0)
            with c2:
                dependencias = st.text_input("Dependencias")
                responsable = st.text_input("Responsable", value="Felipe Posse")
            notas = st.text_input("Notas")

            if st.form_submit_button("Crear Tarea"):
                if actividad:
                    add_tarea(obj_sel, emp_sel, actividad, estado_base, hs_plan, dependencias, notas, responsable)
                    st.success("Tarea creada exitosamente")
                    st.rerun()
                else:
                    st.error("La actividad es requerida")

    with tab_editar:
        st.subheader("Editar o eliminar tarea existente")
        objetivos = get_all_objetivos()
        obj_edit = st.selectbox("Seleccionar objetivo",
            options=[o['id'] for o in objetivos],
            format_func=lambda x: next(f"Obj {o['numero']}: {o['nombre']}" for o in objetivos if o['id'] == x),
            key="edit_obj")

        tareas = get_tareas_by_objetivo(obj_edit)
        if tareas:
            tarea_sel = st.selectbox("Seleccionar tarea",
                options=[t['id'] for t in tareas],
                format_func=lambda x: next(f"{t['empresa']} — {t['actividad'][:50]}" for t in tareas if t['id'] == x),
                key="edit_tarea")

            tarea = next(t for t in tareas if t['id'] == tarea_sel)

            with st.form("editar_tarea"):
                act_edit = st.text_area("Actividad", value=tarea['actividad'])
                c1, c2 = st.columns(2)
                with c1:
                    est_edit = st.selectbox("Estado Base", ['new', 'partial', 'exists'],
                        index=['new', 'partial', 'exists'].index(tarea['estado_base']))
                    hs_edit = st.number_input("Hs/Mes (aplica a todos los meses)", value=float(tarea['hs_plan_mes']), step=0.5)
                with c2:
                    dep_edit = st.text_input("Dependencias", value=tarea['dependencias'])
                    resp_edit = st.text_input("Responsable", value=tarea['responsable'])
                notas_edit = st.text_input("Notas", value=tarea['notas'])

                c_save, c_del = st.columns(2)
                with c_save:
                    if st.form_submit_button("💾 Guardar Cambios"):
                        update_tarea(tarea_sel, act_edit, est_edit, hs_edit, dep_edit, notas_edit, resp_edit)
                        st.success("Tarea actualizada (hs plan propagadas a todos los meses)")
                        st.rerun()
                with c_del:
                    if st.form_submit_button("🗑️ Eliminar Tarea", type="secondary"):
                        delete_tarea(tarea_sel)
                        st.warning("Tarea eliminada")
                        st.rerun()
        else:
            st.info("No hay tareas para este objetivo.")


# ============================================================
# DETALLE POR TAREA (12 meses)
# ============================================================
elif page == "🔍 Detalle por Tarea":
    st.title("Detalle por Tarea — Vista 12 Meses")

    objetivos = get_all_objetivos()
    empresas = get_all_empresas()

    c1, c2 = st.columns(2)
    with c1:
        obj_sel = st.selectbox("Objetivo",
            options=[o['id'] for o in objetivos],
            format_func=lambda x: next(f"Obj {o['numero']}: {o['nombre']}" for o in objetivos if o['id'] == x),
            key="det_obj")
    with c2:
        tareas = get_tareas_by_objetivo(obj_sel)
        if tareas:
            tarea_sel = st.selectbox("Tarea",
                options=[t['id'] for t in tareas],
                format_func=lambda x: next(f"{t['empresa']} — {t['actividad'][:50]}" for t in tareas if t['id'] == x),
                key="det_tarea")
        else:
            st.info("No hay tareas para este objetivo.")
            st.stop()

    seg_data = get_seguimiento_by_tarea(tarea_sel)
    if not seg_data:
        st.info("No hay datos de seguimiento.")
        st.stop()

    tarea_info = next(t for t in tareas if t['id'] == tarea_sel)
    st.caption(f"📌 Responsable: {tarea_info['responsable']} | Dependencias: {tarea_info['dependencias']} | Estado base: {tarea_info['estado_base']}")
    if tarea_info['notas']:
        st.caption(f"📝 {tarea_info['notas']}")

    # Summary chart
    df_seg = pd.DataFrame(seg_data)
    fig = go.Figure()
    fig.add_trace(go.Bar(name='Hs Plan', x=[MESES[m-1] for m in df_seg['mes']], y=df_seg['hs_plan'], marker_color='#1a5276'))
    fig.add_trace(go.Bar(name='Hs Real', x=[MESES[m-1] for m in df_seg['mes']], y=df_seg['hs_real'], marker_color='#2ecc71'))
    fig.add_trace(go.Scatter(name='Avance %', x=[MESES[m-1] for m in df_seg['mes']], y=df_seg['avance'],
                            yaxis='y2', line=dict(color='#e74c3c', width=2, dash='dot')))
    fig.update_layout(
        barmode='group', height=300, margin=dict(t=30, b=30),
        yaxis=dict(title='Horas'),
        yaxis2=dict(title='Avance %', overlaying='y', side='right', range=[0, 100])
    )
    st.plotly_chart(fig, use_container_width=True)

    # Editable table for all 12 months
    st.subheader("Edición mensual")
    for row in seg_data:
        mes_name = MESES[row['mes'] - 1]
        estado_icon = {"pendiente": "⬜", "en_progreso": "🟡", "completado": "✅", "bloqueado": "🔴"}.get(row['estado'], "⬜")

        with st.expander(f"{estado_icon} {mes_name} — Plan: {row['hs_plan']}h | Real: {row['hs_real']}h | Avance: {row['avance']}%"):
            with st.form(f"det_form_{row['id']}"):
                c1, c2, c3, c4, c5 = st.columns(5)
                with c1:
                    hp = st.number_input("Hs Plan", value=float(row['hs_plan']), step=0.5, key=f"dhp_{row['id']}")
                with c2:
                    hr = st.number_input("Hs Real", value=float(row['hs_real']), step=0.5, key=f"dhr_{row['id']}")
                with c3:
                    av = st.slider("Avance %", 0, 100, int(row['avance']), key=f"dav_{row['id']}")
                with c4:
                    est = st.selectbox("Estado", ['pendiente', 'en_progreso', 'completado', 'bloqueado'],
                        index=['pendiente', 'en_progreso', 'completado', 'bloqueado'].index(row['estado']),
                        key=f"dst_{row['id']}")
                with c5:
                    nt = st.text_input("Notas", value=row['notas'] or '', key=f"dnt_{row['id']}")

                if st.form_submit_button("💾 Guardar", use_container_width=True):
                    if hp != float(row['hs_plan']):
                        update_seguimiento_hs_plan(row['id'], hp)
                    update_seguimiento(row['id'], hr, av, est, nt)
                    st.success(f"{mes_name} actualizado")
                    st.rerun()


# ============================================================
# ANÁLISIS ANUAL
# ============================================================
elif page == "📈 Análisis Anual":
    st.title("Análisis Anual 2026")

    data = get_resumen_anual(2026)
    if not data:
        st.info("No hay datos.")
        st.stop()

    df = pd.DataFrame(data)

    # Annual KPIs
    total_plan_anual = df['total_plan'].sum()
    total_real_anual = df['total_real'].sum()
    costo_hora_plan = (fee * 12) / total_plan_anual if total_plan_anual > 0 else 0
    costo_hora_real = (fee * 12) / total_real_anual if total_real_anual > 0 else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Hs Planificadas (año)", f"{total_plan_anual:,.0f}")
    c2.metric("Total Hs Reales (año)", f"{total_real_anual:,.0f}")
    c3.metric("Costo/hora planificado", f"USD {costo_hora_plan:.0f}")
    c4.metric("Costo/hora real", f"USD {costo_hora_real:.0f}" if total_real_anual > 0 else "N/A")

    st.divider()

    # Monthly evolution
    st.subheader("Evolución Mensual de Horas")
    monthly_data = []
    for mes in range(1, 13):
        emp_data = get_horas_por_empresa(2026, mes)
        for ed in emp_data:
            monthly_data.append({'Mes': MESES[mes-1], 'Empresa': ed['empresa'],
                                'Planificado': ed['plan'], 'Real': ed['real']})

    if monthly_data:
        df_monthly = pd.DataFrame(monthly_data)
        df_agg = df_monthly.groupby('Mes').agg({'Planificado': 'sum', 'Real': 'sum'}).reset_index()
        df_agg['Mes'] = pd.Categorical(df_agg['Mes'], categories=MESES, ordered=True)
        df_agg = df_agg.sort_values('Mes')

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df_agg['Mes'], y=df_agg['Planificado'], name='Planificado',
                                line=dict(color='#1a5276', width=3)))
        fig.add_trace(go.Scatter(x=df_agg['Mes'], y=df_agg['Real'], name='Real',
                                line=dict(color='#2ecc71', width=3)))
        fig.add_hline(y=capacidad, line_dash="dash", line_color="#e74c3c",
                     annotation_text=f"Capacidad contratada: {capacidad}h")
        fig.update_layout(height=400, margin=dict(t=30))
        st.plotly_chart(fig, use_container_width=True)

        # Stacked by empresa
        st.subheader("Evolución por Empresa")
        df_monthly['Mes'] = pd.Categorical(df_monthly['Mes'], categories=MESES, ordered=True)
        fig3 = px.bar(df_monthly.sort_values('Mes'), x='Mes', y='Planificado', color='Empresa',
                     color_discrete_sequence=['#1a5276', '#2ecc71', '#f39c12', '#e74c3c', '#9b59b6'])
        fig3.update_layout(height=350, margin=dict(t=30))
        st.plotly_chart(fig3, use_container_width=True)

    # By empresa annual
    st.subheader("Acumulado por Empresa")
    df_emp_anual = df.groupby('empresa').agg(
        plan=('total_plan', 'sum'), real=('total_real', 'sum'), avance=('avg_avance', 'mean')
    ).reset_index()
    df_emp_anual['avance'] = df_emp_anual['avance'].round(0).astype(int)
    df_emp_anual.columns = ['Empresa', 'Hs Plan (año)', 'Hs Real (año)', 'Avance Prom %']
    st.dataframe(df_emp_anual, use_container_width=True, hide_index=True,
                 column_config={
                     "Avance Prom %": st.column_config.ProgressColumn(min_value=0, max_value=100),
                 })

    # Deficit analysis
    st.subheader("Análisis de Déficit de Horas")
    total_mensual_plan = df['total_plan'].sum() / 12
    deficit = total_mensual_plan - capacidad
    fee_sugerido = total_mensual_plan * (fee / capacidad) if capacidad > 0 else 0

    c1, c2, c3 = st.columns(3)
    c1.metric("Hs/mes estimadas reales", f"{total_mensual_plan:.1f}")
    c2.metric("Déficit mensual", f"{deficit:+.1f} hs", delta_color="inverse")
    c3.metric("Fee sugerido (misma tarifa)", f"USD {fee_sugerido:,.0f}")

    # Full year export
    st.divider()
    all_export = []
    for m in range(1, 13):
        month_data = export_seguimiento_mensual(2026, m)
        for row in month_data:
            row['Mes'] = MESES[m-1]
            all_export.append(row)
    if all_export:
        df_full = pd.DataFrame(all_export)
        cols = ['Mes'] + [c for c in df_full.columns if c != 'Mes']
        csv = df_full[cols].to_csv(index=False).encode('utf-8')
        st.download_button("📥 Exportar año completo a CSV", data=csv,
                          file_name="seguimiento_anual_2026.csv", mime="text/csv")


# ============================================================
# CONFIGURACIÓN
# ============================================================
elif page == "⚙️ Configuración":
    st.title("Configuración")

    tab_general, tab_empresas, tab_secciones, tab_objetivos = st.tabs([
        "💰 General", "🏢 Empresas", "📂 Secciones", "🎯 Objetivos"
    ])

    # ---- General ----
    with tab_general:
        with st.form("config_form"):
            new_fee = st.number_input("Fee mensual (USD)", value=fee, step=100.0)
            new_cap = st.number_input("Capacidad contratada (hs/mes)", value=capacidad, step=1.0)
            if st.form_submit_button("💾 Guardar configuración"):
                update_config('fee_mensual', new_fee)
                update_config('capacidad_hs', new_cap)
                st.success("Configuración guardada")
                st.rerun()

    # ---- Empresas ----
    with tab_empresas:
        st.subheader("Empresas")
        empresas = get_all_empresas()

        for e in empresas:
            col_name, col_save, col_del = st.columns([4, 1, 1])
            with col_name:
                nuevo_nombre = st.text_input(
                    "Nombre", value=e['nombre'],
                    key=f"emp_name_{e['id']}", label_visibility="collapsed"
                )
            with col_save:
                if st.button("💾", key=f"emp_save_{e['id']}", help="Guardar nombre"):
                    if nuevo_nombre and nuevo_nombre != e['nombre']:
                        rename_empresa(e['id'], nuevo_nombre)
                        st.success(f"Renombrado a '{nuevo_nombre}'")
                        st.rerun()
            with col_del:
                if st.button("🗑️", key=f"emp_del_{e['id']}", help="Eliminar empresa"):
                    st.session_state[f"confirm_del_emp_{e['id']}"] = True

            if st.session_state.get(f"confirm_del_emp_{e['id']}", False):
                st.warning(f"⚠️ Esto eliminará '{e['nombre']}' y TODAS sus tareas y seguimiento.")
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("✅ Sí, eliminar", key=f"emp_confirm_{e['id']}"):
                        delete_empresa(e['id'])
                        del st.session_state[f"confirm_del_emp_{e['id']}"]
                        st.rerun()
                with c2:
                    if st.button("❌ Cancelar", key=f"emp_cancel_{e['id']}"):
                        del st.session_state[f"confirm_del_emp_{e['id']}"]
                        st.rerun()

        st.divider()
        with st.form("add_empresa"):
            new_emp = st.text_input("Nueva empresa")
            if st.form_submit_button("➕ Agregar empresa"):
                if new_emp:
                    try:
                        add_empresa(new_emp)
                        st.success(f"Empresa '{new_emp}' agregada")
                        st.rerun()
                    except Exception as ex:
                        st.error(f"Error: {ex}")

    # ---- Secciones ----
    with tab_secciones:
        st.subheader("Secciones")
        secciones = get_all_secciones()

        for s in secciones:
            col_name, col_ord, col_save, col_del = st.columns([3, 1, 1, 1])
            with col_name:
                nuevo_sec = st.text_input(
                    "Nombre", value=s['nombre'],
                    key=f"sec_name_{s['id']}", label_visibility="collapsed"
                )
            with col_ord:
                nuevo_ord = st.number_input(
                    "Orden", value=int(s['orden']),
                    key=f"sec_ord_{s['id']}", label_visibility="collapsed", step=1
                )
            with col_save:
                if st.button("💾", key=f"sec_save_{s['id']}", help="Guardar"):
                    changed = False
                    if nuevo_sec != s['nombre']:
                        rename_seccion(s['id'], nuevo_sec)
                        changed = True
                    if nuevo_ord != s['orden']:
                        update_seccion_orden(s['id'], nuevo_ord)
                        changed = True
                    if changed:
                        st.success("Sección actualizada")
                        st.rerun()
            with col_del:
                if st.button("🗑️", key=f"sec_del_{s['id']}", help="Eliminar"):
                    try:
                        delete_seccion(s['id'])
                        st.rerun()
                    except ValueError as ex:
                        st.error(str(ex))

        st.divider()
        with st.form("add_seccion"):
            c1, c2 = st.columns([3, 1])
            with c1:
                new_sec_name = st.text_input("Nueva sección")
            with c2:
                new_sec_ord = st.number_input("Orden", value=0, step=1)
            if st.form_submit_button("➕ Agregar sección"):
                if new_sec_name:
                    try:
                        add_seccion(new_sec_name, new_sec_ord)
                        st.success(f"Sección '{new_sec_name}' agregada")
                        st.rerun()
                    except Exception as ex:
                        st.error(f"Error: {ex}")

    # ---- Objetivos ----
    with tab_objetivos:
        st.subheader("Objetivos")
        objetivos = get_all_objetivos()
        secciones = get_all_secciones()
        sec_names = [s['nombre'] for s in secciones]
        sec_ids = [s['id'] for s in secciones]

        for o in objetivos:
            with st.expander(f"Obj {o['numero']}: {o['nombre']} ({o['seccion']})"):
                with st.form(f"edit_obj_{o['id']}"):
                    obj_nombre = st.text_input("Nombre", value=o['nombre'])
                    obj_desc = st.text_area("Descripción", value=o.get('descripcion', '') or '')
                    current_sec_idx = sec_ids.index(o['seccion_id']) if o['seccion_id'] in sec_ids else 0
                    obj_seccion = st.selectbox(
                        "Sección", options=sec_ids,
                        format_func=lambda x: next(s['nombre'] for s in secciones if s['id'] == x),
                        index=current_sec_idx
                    )

                    c_save, c_del = st.columns(2)
                    with c_save:
                        if st.form_submit_button("💾 Guardar"):
                            update_objetivo(o['id'], obj_nombre, obj_desc, obj_seccion)
                            st.success("Objetivo actualizado")
                            st.rerun()
                    with c_del:
                        if st.form_submit_button("🗑️ Eliminar objetivo", type="secondary"):
                            delete_objetivo(o['id'])
                            st.warning("Objetivo eliminado")
                            st.rerun()

        st.divider()
        st.subheader("Nuevo Objetivo")
        with st.form("add_objetivo"):
            max_num = max([o['numero'] for o in objetivos]) if objetivos else 0
            new_obj_num = st.number_input("Número", value=max_num + 1, step=1)
            new_obj_name = st.text_input("Nombre del objetivo")
            new_obj_desc = st.text_area("Descripción")
            new_obj_sec = st.selectbox(
                "Sección", options=sec_ids,
                format_func=lambda x: next(s['nombre'] for s in secciones if s['id'] == x)
            )
            if st.form_submit_button("➕ Agregar objetivo"):
                if new_obj_name:
                    try:
                        add_objetivo(new_obj_num, new_obj_name, new_obj_desc, new_obj_sec)
                        st.success(f"Objetivo '{new_obj_name}' agregado")
                        st.rerun()
                    except Exception as ex:
                        st.error(f"Error: {ex}")
