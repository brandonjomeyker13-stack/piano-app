"""
database.py — Capa de Acceso a Datos (DAL)
============================================
Principio de Responsabilidad Única (SRP):
Este módulo SOLO habla con SQLite. La interfaz gráfica nunca escribe
SQL directamente; siempre llama a las funciones de este módulo.

Esquema relacional:
    grupos    ──┐
                ├──► ensayos  (tabla puente / join table)
    canciones ──┘
"""

import sqlite3
import os


# ── Ruta de la base de datos ──────────────────────────────────────────────────
# os.path.dirname(__file__) devuelve la carpeta donde está este script,
# así el archivo .db siempre se crea junto al código.
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "iglesia_musical.db")


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  CONEXIÓN                                                               ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def _conexion() -> sqlite3.Connection:
    """
    Abre y retorna una conexión a SQLite.

    Notas educativas:
      - row_factory = sqlite3.Row  →  permite acceder columnas por nombre:
            fila["titulo"]  en vez de  fila[0]
      - PRAGMA foreign_keys = ON  →  activa la validación de llaves foráneas,
        que SQLite trae desactivada por defecto.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  DDL — INICIALIZACIÓN DE TABLAS                                        ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def inicializar_db() -> None:
    """
    Crea las tres tablas del esquema si aún no existen.

    CREATE TABLE IF NOT EXISTS  →  es idempotente: se puede llamar varias
    veces sin error ni pérdida de datos.

    ESQUEMA:
    ┌─────────────┐        ┌──────────────────┐        ┌──────────────────┐
    │   grupos    │        │     ensayos       │        │   canciones      │
    ├─────────────┤        ├──────────────────┤        ├──────────────────┤
    │ id (PK)     │◄──────│ grupo_id (FK)     │       │ id (PK)          │
    │ nombre      │        │ cancion_id (FK)  │──────►│ titulo           │
    │ descripcion │        │ nota_usada        │        │ letra            │
    │ fecha_crea. │        │ fecha             │        │ nota_base        │
    └─────────────┘        │ observaciones     │        │ fecha_registro   │
                           └──────────────────┘        └──────────────────┘
    """
    with _conexion() as conn:
        conn.executescript("""
            -- Tabla 1: Grupos de alabanza
            CREATE TABLE IF NOT EXISTS grupos (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre         TEXT    NOT NULL UNIQUE,
                descripcion    TEXT,
                fecha_creacion TEXT    DEFAULT (date('now'))
            );

            -- Tabla 2: Biblioteca global de canciones
            CREATE TABLE IF NOT EXISTS canciones (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo         TEXT    NOT NULL,
                letra          TEXT,
                nota_base      TEXT,
                fecha_registro TEXT    DEFAULT (date('now'))
            );

            -- Tabla 3: Historial de ensayos (une grupos con canciones)
            -- ON DELETE CASCADE: si se borra un grupo o canción, sus ensayos
            -- relacionados se eliminan automáticamente (integridad referencial).
            CREATE TABLE IF NOT EXISTS ensayos (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                grupo_id      INTEGER NOT NULL,
                cancion_id    INTEGER NOT NULL,
                nota_usada    TEXT,
                fecha         TEXT    NOT NULL,
                observaciones TEXT,
                FOREIGN KEY (grupo_id)   REFERENCES grupos(id)    ON DELETE CASCADE,
                FOREIGN KEY (cancion_id) REFERENCES canciones(id) ON DELETE CASCADE
            );
        """)


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  GRUPOS — CRUD                                                         ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def crear_grupo(nombre: str, descripcion: str = "") -> None:
    """Inserta un nuevo grupo. Lanza sqlite3.IntegrityError si el nombre ya existe."""
    with _conexion() as conn:
        conn.execute(
            "INSERT INTO grupos (nombre, descripcion) VALUES (?, ?)",
            (nombre.strip(), descripcion.strip())
        )


def obtener_grupos() -> list:
    """Retorna todos los grupos ordenados alfabéticamente."""
    with _conexion() as conn:
        return conn.execute(
            "SELECT * FROM grupos ORDER BY nombre"
        ).fetchall()


def eliminar_grupo(grupo_id: int) -> None:
    with _conexion() as conn:
        conn.execute("DELETE FROM grupos WHERE id = ?", (grupo_id,))


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  CANCIONES — CRUD                                                      ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def crear_cancion(titulo: str, letra: str, nota_base: str) -> None:
    with _conexion() as conn:
        conn.execute(
            "INSERT INTO canciones (titulo, letra, nota_base) VALUES (?, ?, ?)",
            (titulo.strip(), letra, nota_base)
        )


def obtener_canciones() -> list:
    """Retorna lista resumida (sin letra) para poblar listas y combos."""
    with _conexion() as conn:
        return conn.execute(
            "SELECT id, titulo, nota_base, fecha_registro FROM canciones ORDER BY titulo"
        ).fetchall()


def obtener_cancion_por_id(cancion_id: int):
    """Retorna la fila completa, incluyendo la letra."""
    with _conexion() as conn:
        return conn.execute(
            "SELECT * FROM canciones WHERE id = ?", (cancion_id,)
        ).fetchone()


def actualizar_cancion(cancion_id: int, titulo: str, letra: str, nota_base: str) -> None:
    with _conexion() as conn:
        conn.execute(
            "UPDATE canciones SET titulo = ?, letra = ?, nota_base = ? WHERE id = ?",
            (titulo.strip(), letra, nota_base, cancion_id)
        )


def eliminar_cancion(cancion_id: int) -> None:
    with _conexion() as conn:
        conn.execute("DELETE FROM canciones WHERE id = ?", (cancion_id,))


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  ENSAYOS — CRUD                                                        ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def registrar_ensayo(grupo_id: int, cancion_id: int, nota_usada: str,
                     fecha: str, observaciones: str = "") -> int:
    """Inserta un ensayo y retorna el ID asignado por SQLite (lastrowid)."""
    with _conexion() as conn:
        cursor = conn.execute(
            """INSERT INTO ensayos (grupo_id, cancion_id, nota_usada, fecha, observaciones)
               VALUES (?, ?, ?, ?, ?)""",
            (grupo_id, cancion_id, nota_usada, fecha, observaciones)
        )
        return cursor.lastrowid


def obtener_ensayos_por_grupo(grupo_id: int) -> list:
    """
    Retorna el historial de ensayos de un grupo con un JOIN para obtener
    el nombre de la canción (en vez de solo el ID).
    """
    with _conexion() as conn:
        return conn.execute("""
            SELECT  e.id,
                    e.fecha,
                    c.titulo        AS cancion,
                    e.nota_usada,
                    e.observaciones
            FROM    ensayos   e
            JOIN    canciones c ON c.id = e.cancion_id
            WHERE   e.grupo_id = ?
            ORDER BY e.fecha DESC
        """, (grupo_id,)).fetchall()


def eliminar_ensayo(ensayo_id: int) -> None:
    with _conexion() as conn:
        conn.execute("DELETE FROM ensayos WHERE id = ?", (ensayo_id,))


def obtener_todos_ensayos() -> list:
    """Retorna todos los ensayos (para sincronizacion completa con Firebase)."""
    with _conexion() as conn:
        return conn.execute("SELECT * FROM ensayos").fetchall()


def sincronizar_desde_firebase(datos: dict) -> None:
    """
    Recibe el volcado completo de Firebase y lo aplica a SQLite con upsert.
    Estrategia INSERT OR REPLACE: si el registro ya existe (mismo id) lo
    sobreescribe; si no existe, lo inserta. No borra datos locales huerfanos.

    Se llama al iniciar la app (Internet-First) y al recuperar conexion.
    """
    grupos_fb    = datos.get("grupos",    {}) or {}
    canciones_fb = datos.get("canciones", {}) or {}
    ensayos_fb   = datos.get("ensayos",   {}) or {}

    with _conexion() as conn:
        for gid, g in grupos_fb.items():
            conn.execute(
                "INSERT OR REPLACE INTO grupos "
                "    (id, nombre, descripcion, fecha_creacion) "
                "VALUES (?, ?, ?, ?)",
                (int(gid),
                 g.get("nombre", ""),
                 g.get("descripcion", ""),
                 g.get("fecha_creacion", ""))
            )
        for cid, c in canciones_fb.items():
            conn.execute(
                "INSERT OR REPLACE INTO canciones "
                "    (id, titulo, letra, nota_base, fecha_registro) "
                "VALUES (?, ?, ?, ?, ?)",
                (int(cid),
                 c.get("titulo", ""),
                 c.get("letra", ""),
                 c.get("nota_base", ""),
                 c.get("fecha_registro", ""))
            )
        for eid, e in ensayos_fb.items():
            conn.execute(
                "INSERT OR REPLACE INTO ensayos "
                "    (id, grupo_id, cancion_id, nota_usada, fecha, observaciones) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (int(eid),
                 e.get("grupo_id"),
                 e.get("cancion_id"),
                 e.get("nota_usada", ""),
                 e.get("fecha", ""),
                 e.get("observaciones", ""))
            )