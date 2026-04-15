"""
Database module - PostgreSQL (Cloud SQL) + SQLite fallback for local dev.
"""
import os
import contextlib
from datetime import datetime

# If DATABASE_URL is set, use PostgreSQL. Otherwise fall back to SQLite.
DATABASE_URL = os.environ.get("DATABASE_URL", "")
USE_PG = DATABASE_URL.startswith("postgres")

if USE_PG:
    import psycopg2
    import psycopg2.extras
else:
    import sqlite3

# ---- Connection Management ----

@contextlib.contextmanager
def get_conn():
    if USE_PG:
        conn = psycopg2.connect(DATABASE_URL)
        conn.autocommit = False
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        db_path = os.environ.get("DB_PATH", "data/seguimiento.db")
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def _execute(conn, sql, params=None):
    """Execute with parameter style adaptation."""
    if USE_PG:
        # PostgreSQL uses %s placeholders
        sql = sql.replace("?", "%s")
    cur = conn.cursor()
    if params:
        cur.execute(sql, params)
    else:
        cur.execute(sql)
    return cur


def _fetchall(conn, sql, params=None):
    """Fetch all rows as list of dicts."""
    if USE_PG:
        sql = sql.replace("?", "%s")
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    else:
        cur = conn.cursor()
    if params:
        cur.execute(sql, params)
    else:
        cur.execute(sql)
    rows = cur.fetchall()
    if USE_PG:
        return [dict(r) for r in rows]
    else:
        return [dict(r) for r in rows]


def _fetchone(conn, sql, params=None):
    if USE_PG:
        sql = sql.replace("?", "%s")
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    else:
        cur = conn.cursor()
    if params:
        cur.execute(sql, params)
    else:
        cur.execute(sql)
    row = cur.fetchone()
    return dict(row) if row else None


# ---- Schema ----

def init_db():
    with get_conn() as conn:
        if USE_PG:
            _execute(conn, """
            CREATE TABLE IF NOT EXISTS empresas (
                id SERIAL PRIMARY KEY,
                nombre TEXT UNIQUE NOT NULL
            );
            CREATE TABLE IF NOT EXISTS secciones (
                id SERIAL PRIMARY KEY,
                nombre TEXT UNIQUE NOT NULL,
                orden INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS objetivos (
                id SERIAL PRIMARY KEY,
                numero INTEGER UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                descripcion TEXT,
                seccion_id INTEGER REFERENCES secciones(id)
            );
            CREATE TABLE IF NOT EXISTS tareas (
                id SERIAL PRIMARY KEY,
                objetivo_id INTEGER REFERENCES objetivos(id) ON DELETE CASCADE,
                empresa_id INTEGER REFERENCES empresas(id),
                actividad TEXT NOT NULL,
                estado_base TEXT DEFAULT 'new',
                hs_plan_mes REAL DEFAULT 0,
                dependencias TEXT DEFAULT '',
                notas TEXT DEFAULT '',
                responsable TEXT DEFAULT 'Felipe Posse'
            );
            CREATE TABLE IF NOT EXISTS seguimiento (
                id SERIAL PRIMARY KEY,
                tarea_id INTEGER REFERENCES tareas(id) ON DELETE CASCADE,
                anio INTEGER NOT NULL,
                mes INTEGER NOT NULL,
                hs_plan REAL DEFAULT 0,
                hs_real REAL DEFAULT 0,
                avance INTEGER DEFAULT 0,
                estado TEXT DEFAULT 'pendiente',
                notas TEXT DEFAULT '',
                fecha_actualizacion TEXT,
                UNIQUE(tarea_id, anio, mes)
            );
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            """)
        else:
            _execute(conn, """
            CREATE TABLE IF NOT EXISTS empresas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT UNIQUE NOT NULL
            );
            """)
            _execute(conn, """
            CREATE TABLE IF NOT EXISTS secciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT UNIQUE NOT NULL,
                orden INTEGER DEFAULT 0
            );
            """)
            _execute(conn, """
            CREATE TABLE IF NOT EXISTS objetivos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                numero INTEGER UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                descripcion TEXT,
                seccion_id INTEGER REFERENCES secciones(id)
            );
            """)
            _execute(conn, """
            CREATE TABLE IF NOT EXISTS tareas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                objetivo_id INTEGER REFERENCES objetivos(id) ON DELETE CASCADE,
                empresa_id INTEGER REFERENCES empresas(id),
                actividad TEXT NOT NULL,
                estado_base TEXT DEFAULT 'new',
                hs_plan_mes REAL DEFAULT 0,
                dependencias TEXT DEFAULT '',
                notas TEXT DEFAULT '',
                responsable TEXT DEFAULT 'Felipe Posse'
            );
            """)
            _execute(conn, """
            CREATE TABLE IF NOT EXISTS seguimiento (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tarea_id INTEGER REFERENCES tareas(id) ON DELETE CASCADE,
                anio INTEGER NOT NULL,
                mes INTEGER NOT NULL,
                hs_plan REAL DEFAULT 0,
                hs_real REAL DEFAULT 0,
                avance INTEGER DEFAULT 0,
                estado TEXT DEFAULT 'pendiente',
                notas TEXT DEFAULT '',
                fecha_actualizacion TEXT,
                UNIQUE(tarea_id, anio, mes)
            );
            """)
            _execute(conn, """
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            """)


def seed_data():
    """Seed initial data from the consulting proposal."""
    with get_conn() as conn:
        row = _fetchone(conn, "SELECT COUNT(*) as cnt FROM empresas")
        if row and row['cnt'] > 0:
            return

        # Empresas
        empresas = ['Worms', 'Calizm', 'Frigorífico Max Paz', 'Gapre']
        for e in empresas:
            _execute(conn, "INSERT INTO empresas (nombre) VALUES (?)", (e,))

        # Secciones
        secciones = [
            ('Cash Flow', 1),
            ('Cierres Contables', 2),
            ('Tablero de Control de Producción', 3),
            ('Soporte Operativo', 4),
        ]
        for nombre, orden in secciones:
            _execute(conn, "INSERT INTO secciones (nombre, orden) VALUES (?, ?)", (nombre, orden))

        # Objetivos
        objetivos_data = [
            (1, 'Desarrollar modelo de cash flow', 'Diseñar la estructura del flujo de caja para las 4 empresas con lógica unificada y adaptada a cada negocio.', 1),
            (2, 'Seguimiento y mantenimiento mensual cash flow', 'Mantener actualizado el flujo de caja real vs. proyectado, identificando desvíos y alertando a dirección.', 1),
            (3, 'Cierres mensuales (antes del día 10)', 'Consolidar y presentar el cierre mensual de cada empresa incluyendo estado de resultados, variaciones y KPIs.', 2),
            (4, 'Cierres trimestrales con análisis comparativo', 'Informe trimestral consolidado vs. presupuesto vs. período anterior, tendencias por empresa.', 2),
            (5, 'Cierre anual 2026', 'Cierre consolidado con resumen ejecutivo, evolución KPIs, comparativo interanual. Presentar enero 2027.', 2),
            (6, 'Relevar necesidades y diseñar estructura del tablero', 'Trabajar con responsables de producción para definir indicadores, frecuencias y formatos.', 3),
            (7, 'Desarrollar e implementar tablero de producción', 'Construir dashboard con indicadores definidos y dejarlo operativo con actualización periódica.', 3),
        ]
        for num, nombre, desc, sec_id in objetivos_data:
            _execute(conn, "INSERT INTO objetivos (numero, nombre, descripcion, seccion_id) VALUES (?, ?, ?, ?)",
                     (num, nombre, desc, sec_id))

        # Tareas
        tareas_data = [
            (1, 'Worms', 'Adaptar estructura existente de ingresos/egresos, integrar saldo proyectado', 'exists', 3, 'Datos contables, Tesorería', 'Base parcialmente armada'),
            (1, 'Calizm', 'Diseñar desde cero: mapear fuentes de ingreso, estructura de costos, proyección', 'new', 8, 'Contabilidad, Gerencia Calizm', 'Sin base previa. Usan Agriness'),
            (1, 'Frigorífico Max Paz', 'Relevar operación, diseñar flujo adaptado a ciclo productivo frigorífico', 'new', 8, 'Administración FMP, Producción', 'Desde cero. Ciclo productivo diferente'),
            (1, 'Gapre', 'Relevar estructura, diseñar modelo adaptado', 'new', 7, 'Administración Gapre', 'Desde cero'),
            (2, 'Worms', 'Actualizar real vs. proyectado, alertar desvíos a dirección', 'partial', 2, 'Tesorería Worms', 'Proceso semi-armado'),
            (2, 'Calizm', 'Carga mensual, conciliación, reporte desvíos', 'new', 3, 'Contabilidad Calizm', 'Depende de Obj.1 finalizado'),
            (2, 'Frigorífico Max Paz', 'Carga mensual, conciliación, reporte desvíos', 'new', 3, 'Administración FMP', 'Depende de Obj.1 finalizado'),
            (2, 'Gapre', 'Carga mensual, conciliación, reporte desvíos', 'new', 2.5, 'Administración Gapre', 'Depende de Obj.1 finalizado'),
            (3, 'Worms', 'Consolidar estado de resultados, variaciones, KPIs', 'exists', 4, 'Contabilidad Worms', 'Proceso establecido'),
            (3, 'Calizm', 'Armar proceso de cierre, definir KPIs, presentar resultados', 'new', 6, 'Contabilidad Calizm, RRHH', 'Proceso a crear de cero'),
            (3, 'Frigorífico Max Paz', 'Armar proceso de cierre adaptado a frigorífico', 'new', 6, 'Administración FMP', 'Proceso a crear de cero'),
            (3, 'Gapre', 'Armar proceso de cierre, definir indicadores', 'new', 5, 'Administración Gapre', 'Proceso a crear de cero'),
            (4, 'Worms', 'Informe trimestral: acumulado vs. presupuesto vs. período anterior', 'partial', 3, 'Presupuesto aprobado', 'Base existente, ampliar análisis'),
            (4, 'Calizm', 'Diseñar informe trimestral consolidado + tendencias', 'new', 4, 'Obj.3 funcionando', 'Requiere historia mínima 1 trim.'),
            (4, 'Frigorífico Max Paz', 'Diseñar informe trimestral adaptado', 'new', 4, 'Obj.3 funcionando', 'Requiere historia mínima'),
            (4, 'Gapre', 'Diseñar informe trimestral', 'new', 3.5, 'Obj.3 funcionando', ''),
            (5, 'Worms', 'Cierre consolidado: resumen ejecutivo, evolución KPIs, comparativo interanual', 'new', 4, 'Cierres mensuales completos', 'Puntual dic-ene. Aplica a todas las empresas'),
            (6, 'Worms', 'Reuniones con responsables prod., definir indicadores, frecuencias', 'partial', 3, 'Responsable producción Worms', 'Algunos indicadores ya definidos'),
            (6, 'Calizm', 'Relevar Agriness: campos, exports, API. Definir indicadores con producción', 'new', 5, 'Resp. producción Calizm, soporte Agriness', 'Requiere entender integración con Agriness'),
            (6, 'Frigorífico Max Paz', 'Relevar proceso productivo, definir indicadores específicos frigorífico', 'new', 5, 'Jefe planta FMP', 'Industria diferente, indicadores específicos'),
            (6, 'Gapre', 'Relevar operación, definir KPIs producción', 'new', 4, 'Responsable Gapre', 'Desde cero'),
            (7, 'Worms', 'Conectar datos actuales, construir dashboard, automatizar actualización', 'partial', 5, 'Bases de datos Worms, IT', 'Conexión posible con datos existentes'),
            (7, 'Calizm', 'Desarrollar conexión Agriness, armar base, construir dashboard', 'new', 8, 'API/export Agriness, IT Calizm', 'Mayor complejidad: integración con app externa'),
            (7, 'Frigorífico Max Paz', 'Armar base de datos desde cero (Access), construir dashboard', 'new', 7, 'IT FMP, datos manuales planta', 'Base Access nueva + dashboard'),
            (7, 'Gapre', 'Armar base, construir dashboard producción', 'new', 6, 'IT Gapre', 'Desde cero'),
        ]

        # Soporte
        soporte_data = [
            ('Worms', 'Soporte operativo: consultas ad-hoc, reportes urgentes, ajustes', 'exists', 3, '—', 'Recurrente'),
            ('Calizm', 'Soporte operativo y consultas', 'new', 2, '—', 'Estimado inicial'),
            ('Frigorífico Max Paz', 'Soporte operativo y consultas', 'new', 2, '—', 'Estimado inicial'),
            ('Gapre', 'Soporte operativo y consultas', 'new', 1.5, '—', 'Estimado inicial'),
        ]

        _execute(conn, "INSERT INTO objetivos (numero, nombre, descripcion, seccion_id) VALUES (?, ?, ?, ?)",
                 (8, 'Soporte operativo', 'Consultas ad-hoc, reportes urgentes, ajustes varios.', 4))

        for emp, act, estado, hs, dep, notas in soporte_data:
            emp_row = _fetchone(conn, "SELECT id FROM empresas WHERE nombre=?", (emp,))
            obj_row = _fetchone(conn, "SELECT id FROM objetivos WHERE numero=?", (8,))
            _execute(conn, """INSERT INTO tareas (objetivo_id, empresa_id, actividad, estado_base, hs_plan_mes, dependencias, notas)
                             VALUES (?, ?, ?, ?, ?, ?, ?)""",
                     (obj_row['id'], emp_row['id'], act, estado, hs, dep, notas))

        for obj_num, emp, act, estado, hs, dep, notas in tareas_data:
            emp_row = _fetchone(conn, "SELECT id FROM empresas WHERE nombre=?", (emp,))
            obj_row = _fetchone(conn, "SELECT id FROM objetivos WHERE numero=?", (obj_num,))
            _execute(conn, """INSERT INTO tareas (objetivo_id, empresa_id, actividad, estado_base, hs_plan_mes, dependencias, notas)
                             VALUES (?, ?, ?, ?, ?, ?, ?)""",
                     (obj_row['id'], emp_row['id'], act, estado, hs, dep, notas))

        # Seed seguimiento for 2026
        all_tareas = _fetchall(conn, "SELECT id, hs_plan_mes FROM tareas")
        for t in all_tareas:
            for mes in range(1, 13):
                if USE_PG:
                    _execute(conn, """INSERT INTO seguimiento (tarea_id, anio, mes, hs_plan, hs_real, avance, estado)
                                     VALUES (%s, 2026, %s, %s, 0, 0, 'pendiente')
                                     ON CONFLICT (tarea_id, anio, mes) DO NOTHING""",
                             (t['id'], mes, t['hs_plan_mes']))
                else:
                    _execute(conn, """INSERT OR IGNORE INTO seguimiento (tarea_id, anio, mes, hs_plan, hs_real, avance, estado)
                                     VALUES (?, 2026, ?, ?, 0, 0, 'pendiente')""",
                             (t['id'], mes, t['hs_plan_mes']))

        # Default config
        if USE_PG:
            _execute(conn, "INSERT INTO config (key, value) VALUES ('fee_mensual', '2500') ON CONFLICT (key) DO NOTHING")
            _execute(conn, "INSERT INTO config (key, value) VALUES ('capacidad_hs', '35') ON CONFLICT (key) DO NOTHING")
        else:
            _execute(conn, "INSERT OR IGNORE INTO config (key, value) VALUES ('fee_mensual', '2500')")
            _execute(conn, "INSERT OR IGNORE INTO config (key, value) VALUES ('capacidad_hs', '35')")


# ---- CRUD Operations ----

def get_resumen_mensual(anio, mes):
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT e.nombre as empresa, o.numero as obj_num, o.nombre as objetivo,
                   s.nombre as seccion, t.actividad, t.estado_base, t.dependencias, t.responsable,
                   seg.hs_plan, seg.hs_real, seg.avance, seg.estado, seg.notas as seg_notas,
                   seg.id as seg_id, t.id as tarea_id, t.notas as tarea_notas
            FROM seguimiento seg
            JOIN tareas t ON seg.tarea_id = t.id
            JOIN objetivos o ON t.objetivo_id = o.id
            JOIN secciones s ON o.seccion_id = s.id
            JOIN empresas e ON t.empresa_id = e.id
            WHERE seg.anio = ? AND seg.mes = ?
            ORDER BY s.orden, o.numero, e.id
        """, (anio, mes))


def update_seguimiento(seg_id, hs_real, avance, estado, notas):
    with get_conn() as conn:
        _execute(conn, """UPDATE seguimiento
                         SET hs_real=?, avance=?, estado=?, notas=?, fecha_actualizacion=?
                         WHERE id=?""",
                 (hs_real, avance, estado, notas, datetime.now().isoformat(), seg_id))


def update_seguimiento_hs_plan(seg_id, hs_plan):
    """Update planned hours for a specific month of a specific task."""
    with get_conn() as conn:
        _execute(conn, "UPDATE seguimiento SET hs_plan=? WHERE id=?", (hs_plan, seg_id))


def bulk_update_seguimiento(updates):
    """Batch update multiple seguimiento records. updates = list of (seg_id, hs_real, avance, estado, notas)."""
    with get_conn() as conn:
        now = datetime.now().isoformat()
        for seg_id, hs_real, avance, estado, notas in updates:
            _execute(conn, """UPDATE seguimiento
                             SET hs_real=?, avance=?, estado=?, notas=?, fecha_actualizacion=?
                             WHERE id=?""",
                     (hs_real, avance, estado, notas, now, seg_id))


def get_seguimiento_by_tarea(tarea_id, anio=2026):
    """Get all 12 months of seguimiento for a specific task."""
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT seg.*, t.actividad, e.nombre as empresa, o.nombre as objetivo, o.numero as obj_num
            FROM seguimiento seg
            JOIN tareas t ON seg.tarea_id = t.id
            JOIN empresas e ON t.empresa_id = e.id
            JOIN objetivos o ON t.objetivo_id = o.id
            WHERE seg.tarea_id = ? AND seg.anio = ?
            ORDER BY seg.mes
        """, (tarea_id, anio))


def get_tareas_resumen(anio=2026):
    """Get all tasks with aggregated progress."""
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT t.id as tarea_id, t.actividad, t.estado_base, t.hs_plan_mes, t.responsable, t.dependencias, t.notas,
                   e.nombre as empresa, o.nombre as objetivo, o.numero as obj_num, s.nombre as seccion, s.orden,
                   SUM(seg.hs_plan) as total_hs_plan, SUM(seg.hs_real) as total_hs_real,
                   ROUND(AVG(CASE WHEN seg.hs_real > 0 OR seg.avance > 0 THEN seg.avance ELSE NULL END), 0) as avg_avance,
                   SUM(CASE WHEN seg.estado = 'completado' THEN 1 ELSE 0 END) as meses_completados,
                   SUM(CASE WHEN seg.estado = 'bloqueado' THEN 1 ELSE 0 END) as meses_bloqueados
            FROM tareas t
            JOIN empresas e ON t.empresa_id = e.id
            JOIN objetivos o ON t.objetivo_id = o.id
            JOIN secciones s ON o.seccion_id = s.id
            LEFT JOIN seguimiento seg ON seg.tarea_id = t.id AND seg.anio = ?
            GROUP BY t.id, t.actividad, t.estado_base, t.hs_plan_mes, t.responsable, t.dependencias, t.notas,
                     e.nombre, o.nombre, o.numero, s.nombre, s.orden
            ORDER BY s.orden, o.numero, e.nombre
        """, (anio,))


def get_responsables():
    """Get distinct responsables."""
    with get_conn() as conn:
        rows = _fetchall(conn, "SELECT DISTINCT responsable FROM tareas WHERE responsable != '' ORDER BY responsable")
        return [r['responsable'] for r in rows]


def export_seguimiento_mensual(anio, mes):
    """Export data for CSV/Excel download."""
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT e.nombre as "Empresa", s.nombre as "Sección", o.numero as "Obj #", o.nombre as "Objetivo",
                   t.actividad as "Actividad", t.responsable as "Responsable", t.dependencias as "Dependencias",
                   t.estado_base as "Estado Base",
                   seg.hs_plan as "Hs Plan", seg.hs_real as "Hs Real", seg.avance as "Avance %",
                   seg.estado as "Estado", seg.notas as "Notas"
            FROM seguimiento seg
            JOIN tareas t ON seg.tarea_id = t.id
            JOIN objetivos o ON t.objetivo_id = o.id
            JOIN secciones s ON o.seccion_id = s.id
            JOIN empresas e ON t.empresa_id = e.id
            WHERE seg.anio = ? AND seg.mes = ?
            ORDER BY s.orden, o.numero, e.nombre
        """, (anio, mes))


def get_resumen_anual(anio):
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT e.nombre as empresa, o.numero as obj_num, o.nombre as objetivo,
                   s.nombre as seccion,
                   SUM(seg.hs_plan) as total_plan, SUM(seg.hs_real) as total_real,
                   ROUND(AVG(seg.avance), 0) as avg_avance
            FROM seguimiento seg
            JOIN tareas t ON seg.tarea_id = t.id
            JOIN objetivos o ON t.objetivo_id = o.id
            JOIN secciones s ON o.seccion_id = s.id
            JOIN empresas e ON t.empresa_id = e.id
            WHERE seg.anio = ?
            GROUP BY e.nombre, o.numero, o.nombre, s.nombre, s.orden, t.id
            ORDER BY s.orden, o.numero, e.id
        """, (anio,))


def get_horas_por_empresa(anio, mes):
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT e.nombre as empresa, SUM(seg.hs_plan) as plan, SUM(seg.hs_real) as real
            FROM seguimiento seg
            JOIN tareas t ON seg.tarea_id = t.id
            JOIN empresas e ON t.empresa_id = e.id
            WHERE seg.anio = ? AND seg.mes = ?
            GROUP BY e.nombre, e.id
        """, (anio, mes))


def get_horas_por_seccion(anio, mes):
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT s.nombre as seccion, SUM(seg.hs_plan) as plan, SUM(seg.hs_real) as real
            FROM seguimiento seg
            JOIN tareas t ON seg.tarea_id = t.id
            JOIN objetivos o ON t.objetivo_id = o.id
            JOIN secciones s ON o.seccion_id = s.id
            WHERE seg.anio = ? AND seg.mes = ?
            GROUP BY s.nombre, s.id, s.orden ORDER BY s.orden
        """, (anio, mes))


def get_all_empresas():
    with get_conn() as conn:
        return _fetchall(conn, "SELECT * FROM empresas ORDER BY id")


def get_all_objetivos():
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT o.*, s.nombre as seccion
            FROM objetivos o JOIN secciones s ON o.seccion_id = s.id
            ORDER BY s.orden, o.numero
        """)


def get_tareas_by_objetivo(obj_id):
    with get_conn() as conn:
        return _fetchall(conn, """
            SELECT t.*, e.nombre as empresa
            FROM tareas t JOIN empresas e ON t.empresa_id = e.id
            WHERE t.objetivo_id = ?
            ORDER BY e.id
        """, (obj_id,))


def add_tarea(objetivo_id, empresa_id, actividad, estado_base, hs_plan_mes, dependencias, notas, responsable):
    with get_conn() as conn:
        if USE_PG:
            cur = conn.cursor()
            cur.execute("""INSERT INTO tareas (objetivo_id, empresa_id, actividad, estado_base, hs_plan_mes, dependencias, notas, responsable)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                        (objetivo_id, empresa_id, actividad, estado_base, hs_plan_mes, dependencias, notas, responsable))
            tarea_id = cur.fetchone()[0]
        else:
            cur = conn.cursor()
            cur.execute("""INSERT INTO tareas (objetivo_id, empresa_id, actividad, estado_base, hs_plan_mes, dependencias, notas, responsable)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (objetivo_id, empresa_id, actividad, estado_base, hs_plan_mes, dependencias, notas, responsable))
            tarea_id = cur.lastrowid

        for mes in range(1, 13):
            if USE_PG:
                _execute(conn, """INSERT INTO seguimiento (tarea_id, anio, mes, hs_plan)
                                 VALUES (%s, 2026, %s, %s) ON CONFLICT (tarea_id, anio, mes) DO NOTHING""",
                         (tarea_id, mes, hs_plan_mes))
            else:
                _execute(conn, """INSERT OR IGNORE INTO seguimiento (tarea_id, anio, mes, hs_plan)
                                 VALUES (?, 2026, ?, ?)""", (tarea_id, mes, hs_plan_mes))
        return tarea_id


def update_tarea(tarea_id, actividad, estado_base, hs_plan_mes, dependencias, notas, responsable):
    with get_conn() as conn:
        _execute(conn, """UPDATE tareas SET actividad=?, estado_base=?, hs_plan_mes=?, dependencias=?, notas=?, responsable=?
                         WHERE id=?""",
                 (actividad, estado_base, hs_plan_mes, dependencias, notas, responsable, tarea_id))
        # Also update all months of seguimiento for this tarea
        _execute(conn, """UPDATE seguimiento SET hs_plan=? WHERE tarea_id=?""",
                 (hs_plan_mes, tarea_id))


def delete_tarea(tarea_id):
    with get_conn() as conn:
        _execute(conn, "DELETE FROM seguimiento WHERE tarea_id=?", (tarea_id,))
        _execute(conn, "DELETE FROM tareas WHERE id=?", (tarea_id,))


def get_config():
    with get_conn() as conn:
        rows = _fetchall(conn, "SELECT key, value FROM config")
        return {r['key']: r['value'] for r in rows}


def update_config(key, value):
    with get_conn() as conn:
        if USE_PG:
            _execute(conn, "INSERT INTO config (key, value) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                     (key, str(value)))
        else:
            _execute(conn, "INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)", (key, str(value)))


# ---- CRUD Empresas ----

def rename_empresa(empresa_id, nuevo_nombre):
    with get_conn() as conn:
        _execute(conn, "UPDATE empresas SET nombre=? WHERE id=?", (nuevo_nombre, empresa_id))


def add_empresa(nombre):
    with get_conn() as conn:
        _execute(conn, "INSERT INTO empresas (nombre) VALUES (?)", (nombre,))
        row = _fetchone(conn, "SELECT id FROM empresas WHERE nombre=?", (nombre,))
        return row['id'] if row else None


def delete_empresa(empresa_id):
    """Delete empresa and cascade to tareas and seguimiento."""
    with get_conn() as conn:
        tareas = _fetchall(conn, "SELECT id FROM tareas WHERE empresa_id=?", (empresa_id,))
        for t in tareas:
            _execute(conn, "DELETE FROM seguimiento WHERE tarea_id=?", (t['id'],))
        _execute(conn, "DELETE FROM tareas WHERE empresa_id=?", (empresa_id,))
        _execute(conn, "DELETE FROM empresas WHERE id=?", (empresa_id,))


# ---- CRUD Secciones ----

def get_all_secciones():
    with get_conn() as conn:
        return _fetchall(conn, "SELECT * FROM secciones ORDER BY orden, id")


def rename_seccion(seccion_id, nuevo_nombre):
    with get_conn() as conn:
        _execute(conn, "UPDATE secciones SET nombre=? WHERE id=?", (nuevo_nombre, seccion_id))


def update_seccion_orden(seccion_id, orden):
    with get_conn() as conn:
        _execute(conn, "UPDATE secciones SET orden=? WHERE id=?", (orden, seccion_id))


def add_seccion(nombre, orden=0):
    with get_conn() as conn:
        _execute(conn, "INSERT INTO secciones (nombre, orden) VALUES (?, ?)", (nombre, orden))
        row = _fetchone(conn, "SELECT id FROM secciones WHERE nombre=?", (nombre,))
        return row['id'] if row else None


def delete_seccion(seccion_id):
    """Delete seccion. Fails if objetivos reference it."""
    with get_conn() as conn:
        count = _fetchone(conn, "SELECT COUNT(*) as cnt FROM objetivos WHERE seccion_id=?", (seccion_id,))
        if count and count['cnt'] > 0:
            raise ValueError(f"No se puede eliminar: hay {count['cnt']} objetivos asociados")
        _execute(conn, "DELETE FROM secciones WHERE id=?", (seccion_id,))


# ---- CRUD Objetivos ----

def update_objetivo(obj_id, nombre, descripcion, seccion_id):
    with get_conn() as conn:
        _execute(conn, "UPDATE objetivos SET nombre=?, descripcion=?, seccion_id=? WHERE id=?",
                 (nombre, descripcion, seccion_id, obj_id))


def add_objetivo(numero, nombre, descripcion, seccion_id):
    with get_conn() as conn:
        _execute(conn, "INSERT INTO objetivos (numero, nombre, descripcion, seccion_id) VALUES (?, ?, ?, ?)",
                 (numero, nombre, descripcion, seccion_id))
        row = _fetchone(conn, "SELECT id FROM objetivos WHERE numero=?", (numero,))
        return row['id'] if row else None


def delete_objetivo(obj_id):
    """Delete objetivo and cascade."""
    with get_conn() as conn:
        tareas = _fetchall(conn, "SELECT id FROM tareas WHERE objetivo_id=?", (obj_id,))
        for t in tareas:
            _execute(conn, "DELETE FROM seguimiento WHERE tarea_id=?", (t['id'],))
        _execute(conn, "DELETE FROM tareas WHERE objetivo_id=?", (obj_id,))
        _execute(conn, "DELETE FROM objetivos WHERE id=?", (obj_id,))
