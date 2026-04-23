"""
main.py — Iglesia Musical · App de Ministerio de Musica
=========================================================
Framework : Flet (cross-platform: Android, iOS, macOS, Windows, Web)
DB Local  : SQLite a traves de database.py
Nube      : Firebase Realtime Database a traves de firebase_sync.py
Transpos. : transposer.py (motor puro Python, sin internet)

Para ejecutar:
    pip install flet requests
    python main.py

Para compilar APK (Android):
    flet build apk

Para compilar exe (Windows):
    flet build windows
"""

import flet as ft
import threading
from datetime import date

# ── Modulos propios ───────────────────────────────────────────────────────────
import database as db
import transposer as tr
from firebase_sync import firebase


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  PALETA Y CONSTANTES DE DISENO PROFESIONAL                              ║
# ╚══════════════════════════════════════════════════════════════════════════╝

# Paleta moderna y elegante
PRIMARIO      = "#0F172A"   # Slate 900 - profundo y profesional
PRIMARIO_L    = "#1E293B"   # Slate 800
SECUNDARIO    = "#3B82F6"   # Blue 500 - acento vibrante
ACENTO        = "#10B981"   # Emerald 500 - exito/confirmacion
ACENTO_WARN   = "#F59E0B"   # Amber 500 - advertencia
FONDO         = "#F8FAFC"   # Slate 50 - fondo claro
SUPERFICIE    = "#FFFFFF"
SUPERFICIE_2  = "#F1F5F9"   # Slate 100 - superficie alternativa
ERROR_CLR     = "#EF4444"   # Red 500
TEXTO         = "#0F172A"   # Slate 900
TEXTO_SUAVE   = "#64748B"   # Slate 500
BORDE         = "#E2E8F0"   # Slate 200

# Tamano de fuente adaptativo
FUENTE_ACORDES = 14
FUENTE_LETRA   = 14
FUENTE_TITULO  = 24
FUENTE_SUBTIT  = 16

# Radios de borde
RADIO_SM = 8
RADIO_MD = 12
RADIO_LG = 16
RADIO_XL = 24


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  HELPERS DE UI PROFESIONAL                                              ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def tarjeta(contenido: ft.Control, padding: int = 16) -> ft.Container:
    """Tarjeta moderna con sombra elegante."""
    return ft.Container(
        content=contenido,
        bgcolor=SUPERFICIE,
        border_radius=RADIO_MD,
        padding=padding,
        border=ft.border.all(1, BORDE),
        shadow=ft.BoxShadow(
            blur_radius=8,
            spread_radius=0,
            color="#0A000000",
            offset=ft.Offset(0, 2)
        ),
        margin=ft.margin.only(bottom=8),
    )


def chip_nota(nota: str) -> ft.Container:
    """Chip moderno para mostrar la nota base."""
    return ft.Container(
        content=ft.Text(
            nota,
            size=11,
            weight=ft.FontWeight.W_600,
            color=SUPERFICIE,
        ),
        bgcolor=SECUNDARIO,
        border_radius=RADIO_XL,
        padding=ft.padding.symmetric(horizontal=10, vertical=4),
    )


def seccion_titulo(titulo: str, subtitulo: str = None) -> ft.Container:
    """Encabezado de seccion con titulo y subtitulo."""
    contenido = [
        ft.Text(titulo, size=FUENTE_TITULO, weight=ft.FontWeight.BOLD, color=TEXTO),
    ]
    if subtitulo:
        contenido.append(ft.Text(subtitulo, size=13, color=TEXTO_SUAVE))
    
    return ft.Container(
        content=ft.Column(controls=contenido, spacing=2),
        margin=ft.margin.only(bottom=16),
    )


def estado_vacio(icono, mensaje: str, submensaje: str = None) -> ft.Container:
    """Componente para mostrar estado vacio."""
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Container(
                    content=ft.Icon(icono, size=48, color=TEXTO_SUAVE),
                    bgcolor=SUPERFICIE_2,
                    border_radius=50,
                    padding=20,
                ),
                ft.Text(mensaje, size=16, weight=ft.FontWeight.W_500, color=TEXTO),
                ft.Text(submensaje or "", size=13, color=TEXTO_SUAVE, text_align=ft.TextAlign.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
        ),
        padding=40,
    )


def snack(page: ft.Page, mensaje: str, tipo: str = "info") -> None:
    """SnackBar moderno con tipos semanticos."""
    colores = {
        "info": PRIMARIO,
        "success": ACENTO,
        "warning": ACENTO_WARN,
        "error": ERROR_CLR,
    }
    iconos = {
        "info": ft.Icons.INFO_OUTLINE,
        "success": ft.Icons.CHECK_CIRCLE_OUTLINE,
        "warning": ft.Icons.WARNING_AMBER_OUTLINED,
        "error": ft.Icons.ERROR_OUTLINE,
    }
    page.snack_bar = ft.SnackBar(
        content=ft.Row(
            controls=[
                ft.Icon(iconos.get(tipo, ft.Icons.INFO_OUTLINE), color=SUPERFICIE, size=20),
                ft.Text(mensaje, color=SUPERFICIE, size=14),
            ],
            spacing=12,
        ),
        bgcolor=colores.get(tipo, PRIMARIO),
        duration=2500,
    )
    page.snack_bar.open = True
    page.update()


def dialogo_confirmar(page: ft.Page, titulo: str, cuerpo: str,
                      on_confirmar: callable) -> None:
    """Dialogo de confirmacion moderno."""
    def _confirmar(e):
        dlg.open = False
        page.update()
        on_confirmar()

    def _cancelar(e):
        dlg.open = False
        page.update()

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            controls=[
                ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=ERROR_CLR, size=24),
                ft.Text(titulo, size=18, weight=ft.FontWeight.W_600),
            ],
            spacing=12,
        ),
        content=ft.Text(cuerpo, size=14, color=TEXTO_SUAVE),
        actions=[
            ft.TextButton("Cancelar", on_click=_cancelar),
            ft.ElevatedButton(
                "Eliminar",
                bgcolor=ERROR_CLR,
                color=SUPERFICIE,
                on_click=_confirmar
            ),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.overlay.append(dlg)
    dlg.open = True
    page.update()


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  VISTA: CANCIONES                                                      ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def vista_canciones(page: ft.Page) -> ft.Column:
    """Biblioteca global de canciones con diseno profesional."""
    lista_ctrl = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO)
    
    campo_busq = ft.TextField(
        hint_text="Buscar canciones...",
        border_radius=RADIO_XL,
        bgcolor=SUPERFICIE,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
        prefix_icon=ft.Icons.SEARCH,
        text_style=ft.TextStyle(size=14),
        content_padding=ft.padding.symmetric(horizontal=16, vertical=12),
        on_change=lambda e: _cargar_lista(filtro=e.control.value)
    )

    # ── Formulario nueva cancion ──────────────────────────────────────────────
    tf_titulo = ft.TextField(
        label="Titulo",
        hint_text="Nombre de la cancion",
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
        autofocus=True
    )
    tf_letra = ft.TextField(
        label="Letra y acordes",
        multiline=True,
        min_lines=6,
        max_lines=12,
        hint_text="G      Em     C      D\nEn tu presencia Senor...",
        text_style=ft.TextStyle(font_family="monospace", size=FUENTE_ACORDES),
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )
    # Lista de notas mayores y menores
    notas_con_menores = []
    for nota in ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]:
        notas_con_menores.append(nota)
        notas_con_menores.append(nota + "m")
    
    dd_nota = ft.Dropdown(
        label="Nota base",
        width=140,
        options=[ft.dropdown.Option(n) for n in notas_con_menores],
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )
    id_editando = {"v": None}

    # ── Botones rapidos para insertar acordes ────────────────────────────────
    def _insertar_acorde(acorde: str):
        def _handler(e):
            texto_actual = tf_letra.value or ""
            tf_letra.value = texto_actual + acorde + "  "
            page.update()
        return _handler

    # Acordes mayores mas comunes
    acordes_mayores = ["C", "D", "E", "F", "G", "A", "B"]
    # Acordes menores mas comunes
    acordes_menores = ["Am", "Bm", "Cm", "Dm", "Em", "Fm", "Gm"]
    # Acordes con sostenidos/bemoles
    acordes_alterados = ["C#", "D#", "F#", "G#", "A#", "Bb", "Eb", "Ab"]
    # Acordes septima
    acordes_septima = ["C7", "D7", "E7", "G7", "A7", "Cmaj7", "Dm7", "Am7", "Em7"]

    def _crear_botones_acordes(acordes: list, color_bg: str = f"{SECUNDARIO}15", color_txt: str = SECUNDARIO):
        return ft.Row(
            controls=[
                ft.Container(
                    content=ft.Text(ac, size=12, weight=ft.FontWeight.W_600, color=color_txt),
                    bgcolor=color_bg,
                    border_radius=RADIO_SM,
                    padding=ft.padding.symmetric(horizontal=10, vertical=6),
                    on_click=_insertar_acorde(ac),
                    ink=True,
                )
                for ac in acordes
            ],
            wrap=True,
            spacing=6,
            run_spacing=6,
        )

    acordes_rapidos = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text("Acordes rapidos (toca para insertar)", size=12, color=TEXTO_SUAVE, weight=ft.FontWeight.W_500),
                ft.Container(height=4),
                ft.Text("Mayores", size=10, color=TEXTO_SUAVE),
                _crear_botones_acordes(acordes_mayores),
                ft.Text("Menores", size=10, color=TEXTO_SUAVE),
                _crear_botones_acordes(acordes_menores, f"{ACENTO}15", ACENTO),
                ft.Text("Alterados (#/b)", size=10, color=TEXTO_SUAVE),
                _crear_botones_acordes(acordes_alterados, f"{ACENTO_WARN}15", ACENTO_WARN),
                ft.Text("Septima", size=10, color=TEXTO_SUAVE),
                _crear_botones_acordes(acordes_septima, f"{PRIMARIO}10", PRIMARIO),
            ],
            spacing=4,
        ),
        bgcolor=SUPERFICIE_2,
        border_radius=RADIO_MD,
        padding=12,
    )

    def _guardar_cancion(e):
        titulo = tf_titulo.value.strip()
        letra = tf_letra.value
        nota = dd_nota.value or ""

        if not titulo:
            snack(page, "El titulo es obligatorio", tipo="error")
            return

        if id_editando["v"] is None:
            db.crear_cancion(titulo, letra, nota)
            canciones = db.obtener_canciones()
            if canciones:
                ultima = dict(canciones[-1])
                firebase.sincronizar_en_bg(f"canciones/{ultima['id']}", ultima)
            snack(page, "Cancion guardada correctamente", tipo="success")
        else:
            db.actualizar_cancion(id_editando["v"], titulo, letra, nota)
            firebase.sincronizar_en_bg(
                f"canciones/{id_editando['v']}",
                {"id": id_editando["v"], "titulo": titulo, "letra": letra, "nota_base": nota}
            )
            id_editando["v"] = None
            snack(page, "Cancion actualizada", tipo="success")

        tf_titulo.value = ""
        tf_letra.value = ""
        dd_nota.value = None
        bs.open = False
        page.update()
        _cargar_lista()

    def _cerrar_bs(e=None):
        bs.open = False
        page.update()

    bs = ft.BottomSheet(
        content=ft.Container(
            padding=20,
            bgcolor=SUPERFICIE,
            border_radius=ft.border_radius.only(top_left=RADIO_LG, top_right=RADIO_LG),
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text("Nueva cancion", size=20, weight=ft.FontWeight.BOLD, color=TEXTO),
                            ft.IconButton(icon=ft.Icons.CLOSE, icon_color=TEXTO_SUAVE, on_click=_cerrar_bs),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Divider(height=16, color=BORDE),
                    tf_titulo,
                    ft.Row([dd_nota], spacing=12),
                    acordes_rapidos,
                    tf_letra,
                    ft.ElevatedButton(
                        "Guardar cancion",
                        icon=ft.Icons.SAVE,
                        bgcolor=SECUNDARIO,
                        color=SUPERFICIE,
                        on_click=_guardar_cancion,
                        expand=True,
                    ),
                ],
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
            ),
            height=700,
        )
    )
    page.overlay.append(bs)

    # ── Vista de letra con transpositor ──────────────────────────────────────
    def _abrir_cancion(cancion_id: int):
        fila = db.obtener_cancion_por_id(cancion_id)
        if not fila:
            return

        nota_orig = fila["nota_base"] or "C"
        semitonos = {"v": 0}
        usar_bemol = {"v": False}

        tf_vista = ft.TextField(
            value=fila["letra"] or "",
            multiline=True,
            read_only=True,
            text_style=ft.TextStyle(font_family="monospace", size=FUENTE_ACORDES, color=TEXTO),
            border=ft.InputBorder.NONE,
            min_lines=10,
            max_lines=999,
            bgcolor=SUPERFICIE_2,
        )
        
        txt_tonalidad = ft.Container(
            content=ft.Text(nota_orig, size=16, weight=ft.FontWeight.BOLD, color=SUPERFICIE),
            bgcolor=SECUNDARIO,
            border_radius=RADIO_SM,
            padding=ft.padding.symmetric(horizontal=16, vertical=8),
        )

        def _actualizar_vista():
            nueva_nota = tr.obtener_nota_resultante(nota_orig, semitonos["v"], usar_bemol["v"])
            txt_tonalidad.content = ft.Text(nueva_nota, size=16, weight=ft.FontWeight.BOLD, color=SUPERFICIE)
            tf_vista.value = tr.transponer_texto(fila["letra"] or "", semitonos["v"], usar_bemol["v"])
            page.update()

        def _subir(e):
            semitonos["v"] = (semitonos["v"] + 1) % 12
            _actualizar_vista()

        def _bajar(e):
            semitonos["v"] = (semitonos["v"] - 1) % 12
            _actualizar_vista()

        def _toggle_bemol(e):
            usar_bemol["v"] = e.control.value
            _actualizar_vista()

        def _cerrar_sheet(e):
            bs_letra.open = False
            page.update()

        bs_letra = ft.BottomSheet(
            content=ft.Container(
                padding=ft.padding.only(left=20, right=20, top=20, bottom=30),
                bgcolor=SUPERFICIE,
                border_radius=ft.border_radius.only(top_left=RADIO_LG, top_right=RADIO_LG),
                height=page.height * 0.9 if page.height else 650,
                content=ft.Column(
                    controls=[
                        # Header
                        ft.Row(
                            controls=[
                                ft.Column(
                                    controls=[
                                        ft.Text(fila["titulo"], size=20, weight=ft.FontWeight.BOLD, color=TEXTO),
                                        ft.Text(f"Nota original: {nota_orig}", size=12, color=TEXTO_SUAVE),
                                    ],
                                    spacing=2,
                                    expand=True,
                                ),
                                ft.IconButton(icon=ft.Icons.CLOSE, icon_color=TEXTO_SUAVE, on_click=_cerrar_sheet)
                            ]
                        ),
                        ft.Divider(height=16, color=BORDE),
                        # Controles de transposicion
                        ft.Container(
                            content=ft.Row(
                                controls=[
                                    ft.IconButton(
                                        icon=ft.Icons.REMOVE_CIRCLE,
                                        icon_color=SECUNDARIO,
                                        icon_size=32,
                                        tooltip="-1 semitono",
                                        on_click=_bajar
                                    ),
                                    txt_tonalidad,
                                    ft.IconButton(
                                        icon=ft.Icons.ADD_CIRCLE,
                                        icon_color=SECUNDARIO,
                                        icon_size=32,
                                        tooltip="+1 semitono",
                                        on_click=_subir
                                    ),
                                    ft.Container(width=16),
                                    ft.Row(
                                        controls=[
                                            ft.Text("Bemoles", size=12, color=TEXTO_SUAVE),
                                            ft.Switch(value=False, active_color=SECUNDARIO, on_change=_toggle_bemol, scale=0.8),
                                        ],
                                        spacing=4,
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.CENTER,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            bgcolor=SUPERFICIE_2,
                            border_radius=RADIO_MD,
                            padding=12,
                        ),
                        ft.Container(height=8),
                        # Letra con scroll
                        ft.Container(
                            content=tf_vista,
                            expand=True,
                            border_radius=RADIO_SM,
                            bgcolor=SUPERFICIE_2,
                            padding=12,
                        ),
                    ],
                    expand=True,
                )
            )
        )
        page.overlay.append(bs_letra)
        bs_letra.open = True
        page.update()

    # ── Cargar lista de canciones ─────────────────────────────────────────────
    def _cargar_lista(filtro: str = ""):
        filas = db.obtener_canciones()
        lista_ctrl.controls.clear()
        filtro = filtro.lower()

        for fila in filas:
            if filtro and filtro not in fila["titulo"].lower():
                continue

            cancion_id = fila["id"]
            cancion_titulo = fila["titulo"]
            nota_txt = fila["nota_base"] or "?"

            def _hacer_abrir(cid=cancion_id):
                def _handler(e):
                    _abrir_cancion(cid)
                return _handler

            def _hacer_editar(fid=cancion_id):
                def _handler(e):
                    f2 = db.obtener_cancion_por_id(fid)
                    tf_titulo.value = f2["titulo"]
                    tf_letra.value = f2["letra"] or ""
                    dd_nota.value = f2["nota_base"]
                    id_editando["v"] = fid
                    bs.open = True
                    page.update()
                return _handler

            def _hacer_eliminar(cid=cancion_id, ctitulo=cancion_titulo):
                def _confirmar():
                    db.eliminar_cancion(cid)
                    firebase.eliminar_en_bg(f"canciones/{cid}")
                    snack(page, f"'{ctitulo}' eliminada", tipo="success")
                    _cargar_lista()
                def _handler(e):
                    dialogo_confirmar(
                        page, "Eliminar cancion",
                        f"Estas seguro de eliminar '{ctitulo}'? Esta accion no se puede deshacer.",
                        _confirmar
                    )
                return _handler

            lista_ctrl.controls.append(
                tarjeta(
                    ft.Row(
                        controls=[
                            ft.Container(
                                content=ft.Icon(ft.Icons.MUSIC_NOTE, color=SECUNDARIO, size=20),
                                bgcolor=f"{SECUNDARIO}15",
                                border_radius=RADIO_SM,
                                padding=10,
                            ),
                            ft.Column(
                                controls=[
                                    ft.Text(cancion_titulo, size=15, weight=ft.FontWeight.W_600, color=TEXTO),
                                    ft.Row([
                                        chip_nota(nota_txt),
                                        ft.Text(fila["fecha_registro"] or "", size=11, color=TEXTO_SUAVE)
                                    ], spacing=8)
                                ],
                                expand=True,
                                spacing=4,
                            ),
                            ft.PopupMenuButton(
                                icon=ft.Icons.MORE_VERT,
                                icon_color=TEXTO_SUAVE,
                                items=[
                                    ft.PopupMenuItem(content=ft.Text("Ver / Transponer"), icon=ft.Icons.MUSIC_NOTE, on_click=_hacer_abrir()),
                                    ft.PopupMenuItem(content=ft.Text("Editar"), icon=ft.Icons.EDIT, on_click=_hacer_editar()),
                                    ft.PopupMenuItem(content=ft.Text("Eliminar"), icon=ft.Icons.DELETE_OUTLINE, on_click=_hacer_eliminar()),
                                ],
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    padding=12,
                )
            )

        if not lista_ctrl.controls:
            lista_ctrl.controls.append(
                estado_vacio(ft.Icons.LIBRARY_MUSIC_OUTLINED, "Sin canciones aun", "Toca el boton + para agregar tu primera cancion")
            )
        page.update()

    _cargar_lista()

    def _abrir_formulario(e):
        tf_titulo.value = ""
        tf_letra.value = ""
        dd_nota.value = None
        id_editando["v"] = None
        bs.open = True
        page.update()

    return ft.Column(
        controls=[
            ft.Row(
                controls=[
                    ft.Column(
                        controls=[
                            ft.Text("Canciones", size=FUENTE_TITULO, weight=ft.FontWeight.BOLD, color=TEXTO),
                            ft.Text("Tu biblioteca musical", size=13, color=TEXTO_SUAVE),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.FloatingActionButton(
                        icon=ft.Icons.ADD,
                        bgcolor=SECUNDARIO,
                        foreground_color=SUPERFICIE,
                        mini=True,
                        tooltip="Nueva cancion",
                        on_click=_abrir_formulario
                    )
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Container(height=8),
            campo_busq,
            ft.Container(content=lista_ctrl, expand=True),
        ],
        expand=True,
        spacing=12,
    )


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  VISTA: GRUPOS                                                         ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def vista_grupos(page: ft.Page) -> ft.Column:
    """Gestion de grupos de alabanza con diseno profesional."""
    lista_ctrl = ft.Column(spacing=8)

    tf_nombre = ft.TextField(
        label="Nombre del grupo",
        hint_text="Ej: Alabanza Domingo",
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
        autofocus=True
    )
    tf_desc = ft.TextField(
        label="Descripcion",
        hint_text="Breve descripcion del grupo...",
        multiline=True,
        max_lines=3,
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )

    def _guardar_grupo(e):
        nombre = tf_nombre.value.strip()
        if not nombre:
            snack(page, "El nombre es obligatorio", tipo="error")
            return
        try:
            db.crear_grupo(nombre, tf_desc.value)
            grupos = db.obtener_grupos()
            if grupos:
                ultimo = dict(grupos[-1])
                firebase.sincronizar_en_bg(f"grupos/{ultimo['id']}", ultimo)
            tf_nombre.value = ""
            tf_desc.value = ""
            bs.open = False
            page.update()
            _cargar_lista()
            snack(page, f"Grupo '{nombre}' creado", tipo="success")
            # Notificar a la vista de Ensayos para refrescar sus Dropdowns.
            # El guard hasattr protege el caso en que el usuario nunca haya
            # navegado a la tab de Ensayos (inicializacion lazy).
            if hasattr(page, "_actualizar_dropdown_grupos"):
                page._actualizar_dropdown_grupos()
        except Exception:
            snack(page, "Ya existe un grupo con ese nombre", tipo="error")

    def _cerrar_bs(e=None):
        bs.open = False
        page.update()

    bs = ft.BottomSheet(
        content=ft.Container(
            padding=24,
            bgcolor=SUPERFICIE,
            border_radius=ft.border_radius.only(top_left=RADIO_LG, top_right=RADIO_LG),
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text("Nuevo grupo", size=20, weight=ft.FontWeight.BOLD, color=TEXTO),
                            ft.IconButton(icon=ft.Icons.CLOSE, icon_color=TEXTO_SUAVE, on_click=_cerrar_bs),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Divider(height=20, color=BORDE),
                    tf_nombre,
                    tf_desc,
                    ft.Container(height=8),
                    ft.ElevatedButton(
                        "Crear grupo",
                        icon=ft.Icons.GROUP_ADD,
                        bgcolor=SECUNDARIO,
                        color=SUPERFICIE,
                        expand=True,
                        on_click=_guardar_grupo,
                    ),
                ],
                spacing=12,
            ),
            height=350,
        )
    )
    page.overlay.append(bs)

    def _cargar_lista():
        grupos = db.obtener_grupos()
        lista_ctrl.controls.clear()

        if not grupos:
            lista_ctrl.controls.append(
                estado_vacio(ft.Icons.GROUPS_OUTLINED, "Sin grupos aun", "Crea tu primer grupo de alabanza")
            )
            page.update()
            return

        for g in grupos:
            grupo_id = g["id"]
            grupo_nombre = g["nombre"]
            grupo_desc = g["descripcion"] or "Sin descripcion"

            def _hacer_eliminar(gid=grupo_id, gnombre=grupo_nombre):
                def _confirmar():
                    db.eliminar_grupo(gid)
                    firebase.eliminar_en_bg(f"grupos/{gid}")
                    snack(page, f"Grupo '{gnombre}' eliminado", tipo="success")
                    _cargar_lista()
                    # Limpiar Dropdowns para que no quede seleccionado
                    # un grupo que ya no existe en ninguna fuente de datos.
                    if hasattr(page, "_actualizar_dropdown_grupos"):
                        page._actualizar_dropdown_grupos()
                def _handler(e):
                    dialogo_confirmar(
                        page, "Eliminar grupo",
                        f"Estas seguro de eliminar '{gnombre}'? Esta accion no se puede deshacer.",
                        _confirmar,
                    )
                return _handler

            lista_ctrl.controls.append(
                tarjeta(
                    ft.Row(
                        controls=[
                            ft.Container(
                                content=ft.Icon(ft.Icons.GROUPS, color=ACENTO, size=24),
                                bgcolor=f"{ACENTO}15",
                                border_radius=RADIO_SM,
                                padding=12,
                            ),
                            ft.Column(
                                controls=[
                                    ft.Text(grupo_nombre, size=15, weight=ft.FontWeight.W_600, color=TEXTO),
                                    ft.Text(grupo_desc, size=12, color=TEXTO_SUAVE),
                                ],
                                expand=True,
                                spacing=2,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINE,
                                icon_color=ERROR_CLR,
                                tooltip="Eliminar grupo",
                                on_click=_hacer_eliminar(),
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    padding=12,
                )
            )

        page.update()
    
    _cargar_lista()

    def _abrir_formulario(e):
        bs.open = True
        page.update()

    return ft.Column(
        controls=[
            ft.Row(
                controls=[
                    ft.Column(
                        controls=[
                            ft.Text("Grupos", size=FUENTE_TITULO, weight=ft.FontWeight.BOLD, color=TEXTO),
                            ft.Text("Tus equipos de alabanza", size=13, color=TEXTO_SUAVE),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.FloatingActionButton(
                        icon=ft.Icons.ADD,
                        bgcolor=SECUNDARIO,
                        foreground_color=SUPERFICIE,
                        mini=True,
                        tooltip="Nuevo grupo",
                        on_click=_abrir_formulario
                    )
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Container(height=8),
            ft.Container(content=lista_ctrl, expand=True),
        ],
        expand=True,
        spacing=12,
    )


# ╔═════════════════════════════════════════════════════════���════════════════╗
# ║  VISTA: ENSAYOS                                                        ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def vista_ensayos(page: ft.Page) -> ft.Column:
    """Historial de ensayos con diseno profesional."""
    lista_ctrl = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO)
    
    dd_grupo = ft.Dropdown(
        label="Grupo",
        expand=True,
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )
    dd_cancion = ft.Dropdown(
        label="Cancion",
        expand=True,
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )
    dd_nota = ft.Dropdown(
        label="Nota usada",
        width=140,
        options=[ft.dropdown.Option(n) for n in tr.listar_notas_escala()],
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )
    tf_obs = ft.TextField(
        label="Observaciones",
        hint_text="Notas adicionales...",
        multiline=True,
        max_lines=3,
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )
    tf_fecha = ft.TextField(
        label="Fecha",
        value=str(date.today()),
        hint_text="YYYY-MM-DD",
        width=160,
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )

    # ── Opcion neutra fija que siempre encabeza los Dropdowns de grupo ─────────
    # Valor "" es falsy en Python, por lo que la validacion `if not dd_grupo.value`
    # la captura igual que un None, sin necesidad de comparaciones extra.
    def _opciones_grupos(grupos: list) -> list:
        """Devuelve la lista de opciones con el placeholder siempre al inicio."""
        return [ft.dropdown.Option("", "— Seleccionar grupo —")] + [
            ft.dropdown.Option(str(g["id"]), g["nombre"]) for g in grupos
        ]

    def _poblar_combos():
        dd_grupo.options   = _opciones_grupos(db.obtener_grupos())
        dd_cancion.options = [
            ft.dropdown.Option(str(c["id"]), c["titulo"])
            for c in db.obtener_canciones()
        ]

    _poblar_combos()

    def _cargar_historial():
        lista_ctrl.controls.clear()
        if not dd_grupo_filtro.value:
            lista_ctrl.controls.append(
                estado_vacio(ft.Icons.HISTORY, "Selecciona un grupo", "Elige un grupo para ver su historial de ensayos")
            )
            page.update()
            return

        ensayos = db.obtener_ensayos_por_grupo(int(dd_grupo_filtro.value))
        if not ensayos:
            lista_ctrl.controls.append(
                estado_vacio(ft.Icons.EVENT_BUSY, "Sin ensayos registrados", "Este grupo aun no tiene ensayos")
            )
        else:
            for ens in ensayos:
                ensayo_id = ens["id"]

                def _hacer_eliminar(eid=ensayo_id):
                    def _confirmar():
                        db.eliminar_ensayo(eid)
                        firebase.eliminar_en_bg(f"ensayos/{eid}")
                        _cargar_historial()
                        snack(page, "Registro eliminado", tipo="success")
                    def _handler(ev):
                        dialogo_confirmar(
                            page, "Eliminar registro",
                            "Estas seguro de eliminar este registro de ensayo?",
                            _confirmar
                        )
                    return _handler

                obs_control = ft.Text(ens["observaciones"] or "", size=12, color=TEXTO_SUAVE, italic=True) if ens["observaciones"] else ft.Container()

                lista_ctrl.controls.append(
                    tarjeta(
                        ft.Row(
                            controls=[
                                ft.Container(
                                    content=ft.Icon(ft.Icons.CALENDAR_TODAY, color=ACENTO_WARN, size=20),
                                    bgcolor=f"{ACENTO_WARN}15",
                                    border_radius=RADIO_SM,
                                    padding=10,
                                ),
                                ft.Column(
                                    controls=[
                                        ft.Row([
                                            ft.Text(ens["cancion"], size=14, weight=ft.FontWeight.W_600, color=TEXTO),
                                            chip_nota(ens["nota_usada"] or "?"),
                                        ], spacing=8),
                                        ft.Row([
                                            ft.Icon(ft.Icons.EVENT, size=12, color=TEXTO_SUAVE),
                                            ft.Text(ens["fecha"], size=12, color=TEXTO_SUAVE),
                                        ], spacing=4),
                                        obs_control,
                                    ],
                                    expand=True,
                                    spacing=4,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.DELETE_OUTLINE,
                                    icon_color=ERROR_CLR,
                                    tooltip="Eliminar",
                                    on_click=_hacer_eliminar(),
                                )
                            ],
                            vertical_alignment=ft.CrossAxisAlignment.START,
                            spacing=12,
                        ),
                        padding=12,
                    )
                )
        page.update()

    def _registrar_ensayo(e):
        # Validacion granular: mensaje especifico por campo faltante.
        # `not dd_grupo.value` captura tanto None como "" (placeholder).
        if not dd_grupo.value:
            snack(page, "Por favor, selecciona un grupo valido", tipo="error")
            return
        if not dd_cancion.value:
            snack(page, "Selecciona una cancion para el ensayo", tipo="error")
            return
        if not tf_fecha.value:
            snack(page, "La fecha es obligatoria", tipo="error")
            return

        # Guardar en SQLite y obtener el ID asignado
        nuevo_id = db.registrar_ensayo(
            grupo_id=int(dd_grupo.value),
            cancion_id=int(dd_cancion.value),
            nota_usada=dd_nota.value or "",
            fecha=tf_fecha.value,
            observaciones=tf_obs.value,
        )

        # Sincronizar con Firebase usando el mismo ID de SQLite como clave.
        # Esto garantiza consistencia con la eliminacion (eliminar_en_bg usa
        # "ensayos/{eid}" con el mismo ID entero).
        datos_sync = {
            "id":           nuevo_id,
            "grupo_id":     int(dd_grupo.value),
            "cancion_id":   int(dd_cancion.value),
            "nota_usada":   dd_nota.value or "",
            "fecha":        tf_fecha.value,
            "observaciones": tf_obs.value,
        }
        firebase.sincronizar_en_bg(f"ensayos/{nuevo_id}", datos_sync)

        dd_nota.value = None
        tf_obs.value = ""
        bs.open = False

        if dd_grupo_filtro.value == dd_grupo.value:
            _cargar_historial()

        page.update()
        snack(page, "Ensayo registrado", tipo="success")

    def _cerrar_bs(e=None):
        bs.open = False
        page.update()

    bs = ft.BottomSheet(
        content=ft.Container(
            padding=24,
            bgcolor=SUPERFICIE,
            border_radius=ft.border_radius.only(top_left=RADIO_LG, top_right=RADIO_LG),
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text("Registrar ensayo", size=20, weight=ft.FontWeight.BOLD, color=TEXTO),
                            ft.IconButton(icon=ft.Icons.CLOSE, icon_color=TEXTO_SUAVE, on_click=_cerrar_bs),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Divider(height=20, color=BORDE),
                    dd_grupo,
                    dd_cancion,
                    ft.Row([dd_nota, tf_fecha], spacing=12),
                    tf_obs,
                    ft.Container(height=8),
                    ft.ElevatedButton(
                        "Guardar registro",
                        icon=ft.Icons.SAVE,
                        bgcolor=SECUNDARIO,
                        color=SUPERFICIE,
                        expand=True,
                        on_click=_registrar_ensayo,
                    ),
                ],
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
            ),
            height=480,
        )
    )
    page.overlay.append(bs)

    def _on_grupo_change(e):
        _cargar_historial()

    dd_grupo_filtro = ft.Dropdown(
        label="Ver historial de...",
        expand=True,
        options=_opciones_grupos(db.obtener_grupos()),
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
    )
    dd_grupo_filtro.on_change = _on_grupo_change

    def actualizar_dropdown_grupos() -> None:
        """
        Relee los grupos priorizando Firebase (Internet-First) y actualiza
        los dos Dropdowns de esta vista en tiempo real.

        Pasos:
          1. Reset: limpia el valor seleccionado para evitar selecciones huerfanas.
          2. Clear: vacia options antes de rellenar (limpieza de cache visual).
          3. Fetch: si hay internet, descarga /grupos de Firebase y sincroniza SQLite.
          4. Rebuild: reconstruye options con placeholder + grupos actuales.
          5. Render: page.update() refresca los controles en pantalla.
        """
        # 1 + 2  Reset y limpieza de cache visual
        dd_grupo.value          = None
        dd_grupo_filtro.value   = None
        dd_grupo.options        = []
        dd_grupo_filtro.options = []
        page.update()   # fuerza repintado del estado vacio antes del fetch

        # 3  Fetch Internet-First
        if firebase.disponible:
            datos_fb = firebase.obtener_coleccion("grupos")
            if datos_fb:
                db.sincronizar_desde_firebase({"grupos": datos_fb})

        # 4 + 5  Reconstruir con placeholder y renderizar
        nuevas_opciones             = _opciones_grupos(db.obtener_grupos())
        dd_grupo.options            = nuevas_opciones
        dd_grupo_filtro.options     = nuevas_opciones
        page.update()

    # Registrar en page como canal de comunicacion cross-vista.
    # vista_grupos la invocara tras crear o eliminar un grupo.
    page._actualizar_dropdown_grupos = actualizar_dropdown_grupos

    def _abrir_formulario(e):
        _poblar_combos()
        bs.open = True
        page.update()

    return ft.Column(
        controls=[
            ft.Row(
                controls=[
                    ft.Column(
                        controls=[
                            ft.Text("Ensayos", size=FUENTE_TITULO, weight=ft.FontWeight.BOLD, color=TEXTO),
                            ft.Text("Historial de practicas", size=13, color=TEXTO_SUAVE),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.FloatingActionButton(
                        icon=ft.Icons.ADD,
                        bgcolor=SECUNDARIO,
                        foreground_color=SUPERFICIE,
                        mini=True,
                        tooltip="Registrar ensayo",
                        on_click=_abrir_formulario
                    )
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Container(height=8),
            dd_grupo_filtro,
            ft.Container(content=lista_ctrl, expand=True),
        ],
        expand=True,
        spacing=12,
    )


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  VISTA: TRANSPONER (standalone)                                        ║
# ╚══════════════════════════════════════════════════════════════════════════╝

def vista_transponer(page: ft.Page) -> ft.Column:
    """Transpositor libre con diseno profesional."""
    semitonos = {"v": 0}
    usar_bemol = {"v": False}

    tf_entrada = ft.TextField(
        label="Pega aqui la letra con acordes",
        multiline=True,
        min_lines=6,
        max_lines=12,
        text_style=ft.TextStyle(font_family="monospace", size=FUENTE_ACORDES),
        hint_text="G      Em     C      D\nEn tu presencia Senor...",
        border_radius=RADIO_SM,
        border_color=BORDE,
        focused_border_color=SECUNDARIO,
        on_change=lambda e: _actualizar(),
    )
    tf_salida = ft.TextField(
        label="Resultado",
        multiline=True,
        read_only=True,
        min_lines=6,
        max_lines=12,
        text_style=ft.TextStyle(font_family="monospace", size=FUENTE_ACORDES, color=TEXTO),
        border_color="transparent",
        bgcolor=SUPERFICIE_2,
        border_radius=RADIO_SM,
    )
    
    txt_semis = ft.Container(
        content=ft.Text("0", size=24, weight=ft.FontWeight.BOLD, color=SECUNDARIO),
        bgcolor=f"{SECUNDARIO}15",
        border_radius=RADIO_SM,
        padding=ft.padding.symmetric(horizontal=20, vertical=8),
    )

    def _actualizar():
        tf_salida.value = tr.transponer_texto(tf_entrada.value or "", semitonos["v"], usar_bemol["v"])
        signo = "+" if semitonos["v"] >= 0 else ""
        txt_semis.content = ft.Text(f"{signo}{semitonos['v']}", size=24, weight=ft.FontWeight.BOLD, color=SECUNDARIO)
        page.update()

    def _subir(e):
        semitonos["v"] = (semitonos["v"] + 1) % 12
        _actualizar()

    def _bajar(e):
        semitonos["v"] = (semitonos["v"] - 1) % 12
        _actualizar()

    def _reset(e):
        semitonos["v"] = 0
        _actualizar()

    def _toggle_bemol(e):
        usar_bemol["v"] = e.control.value
        _actualizar()

    return ft.Column(
        controls=[
            ft.Column(
                controls=[
                    ft.Text("Transpositor", size=FUENTE_TITULO, weight=ft.FontWeight.BOLD, color=TEXTO),
                    ft.Text("Cambia la tonalidad facilmente", size=13, color=TEXTO_SUAVE),
                ],
                spacing=2,
            ),
            ft.Container(height=8),
            # Panel de control
            tarjeta(
                ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.IconButton(
                                    icon=ft.Icons.REMOVE_CIRCLE,
                                    icon_color=SECUNDARIO,
                                    icon_size=36,
                                    tooltip="-1 semitono",
                                    on_click=_bajar
                                ),
                                txt_semis,
                                ft.IconButton(
                                    icon=ft.Icons.ADD_CIRCLE,
                                    icon_color=SECUNDARIO,
                                    icon_size=36,
                                    tooltip="+1 semitono",
                                    on_click=_subir
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Row(
                            controls=[
                                ft.OutlinedButton("Reset", icon=ft.Icons.REFRESH, on_click=_reset),
                                ft.Row(
                                    controls=[
                                        ft.Text("Usar bemoles", size=13, color=TEXTO_SUAVE),
                                        ft.Switch(value=False, active_color=SECUNDARIO, on_change=_toggle_bemol),
                                    ],
                                    spacing=8,
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=20,
                        ),
                    ],
                    spacing=12,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=20,
            ),
            tf_entrada,
            tf_salida,
        ],
        expand=True,
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
    )


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  APP PRINCIPAL                                                         ║
# ╚═══════════════════════════���══════════════════════════════════════════════╝

def main(page: ft.Page):
    """Punto de entrada de la aplicacion Flet."""
    
    # ── Configuracion general de la pagina ───────────────────────────────────
    page.title = "Iglesia Musical"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = FONDO
    page.padding = ft.padding.symmetric(horizontal=16, vertical=12)
    page.fonts = {"monospace": "Courier New"}
    page.theme = ft.Theme(
        color_scheme_seed=SECUNDARIO,
    )
    page.scroll = ft.ScrollMode.AUTO

    # ── Inicializar base de datos SQLite ──────────────────────────────────────
    db.inicializar_db()

    # ── Sincronizacion Internet-First con Firebase ────────────────────────────
    def _subir_local_a_firebase():
        """Sube el estado completo de SQLite a Firebase (usado offline→online)."""
        try:
            grupos   = db.obtener_grupos()
            canciones = db.obtener_canciones()
            ensayos  = db.obtener_todos_ensayos()
            firebase.subir_volcado_completo(grupos, canciones, ensayos)
            print("[Firebase] Datos locales subidos a la nube")
        except Exception as ex:
            print(f"[Firebase] Error subiendo datos locales: {ex}")

    def _sync_inicial():
        """
        Estrategia Internet-First:
          - CON conexion : descarga Firebase → aplica a SQLite (Firebase manda).
                           Si Firebase esta vacio, sube el estado local.
          - SIN conexion : usa SQLite sin tocar nada (modo offline).
        """
        if firebase.verificar_conexion():
            try:
                datos_fb = firebase.descargar_todo()
                if datos_fb:
                    db.sincronizar_desde_firebase(datos_fb)
                    print("[Firebase] Datos descargados y aplicados a SQLite")
                else:
                    # Firebase vacio (primera ejecucion): sube estado local
                    _subir_local_a_firebase()
            except Exception as ex:
                print(f"[Firebase] Error en sync inicial: {ex}")
        else:
            print("[Firebase] Sin conexion - modo offline activo")

    threading.Thread(target=_sync_inicial, daemon=True).start()

    # ── Indicador de estado Firebase ──────────────────────────────────────────
    estado_firebase = ft.Container(
        content=ft.ProgressRing(width=16, height=16, stroke_width=2, color=SUPERFICIE),
        tooltip="Verificando conexion...",
        margin=ft.margin.only(right=8),
    )

    def _actualizar_icono_firebase(online: bool):
        if online:
            estado_firebase.content = ft.Icon(ft.Icons.CLOUD_DONE, size=20, color=ACENTO)
            estado_firebase.tooltip = "Conectado a la nube"
        else:
            estado_firebase.content = ft.Icon(ft.Icons.CLOUD_OFF, size=20, color=TEXTO_SUAVE)
            estado_firebase.tooltip = "Modo offline"
        page.update()

    def _actualizar_estado_firebase():
        import time
        time.sleep(2)
        _actualizar_icono_firebase(firebase.disponible)

    threading.Thread(target=_actualizar_estado_firebase, daemon=True).start()

    # ── Monitor de reconexion (detecta cambios OFFLINE ↔ ONLINE) ─────────────
    def _on_reconexion():
        """Se ejecuta cuando la app pasa de OFFLINE → ONLINE."""
        print("[Firebase] Reconexion detectada - sincronizando...")
        try:
            datos_fb = firebase.descargar_todo()
            if datos_fb:
                db.sincronizar_desde_firebase(datos_fb)
            else:
                _subir_local_a_firebase()
        except Exception as ex:
            print(f"[Firebase] Error en reconexion: {ex}")
        _actualizar_icono_firebase(True)

    def _on_desconexion():
        """Se ejecuta cuando la app pasa de ONLINE → OFFLINE."""
        print("[Firebase] Conexion perdida - modo offline")
        _actualizar_icono_firebase(False)

    firebase.iniciar_monitor_conexion(
        intervalo=30,
        on_conectado=_on_reconexion,
        on_desconectado=_on_desconexion,
    )

    # ── Vistas (lazy initialization) ──────────��────────────────────────────���──
    _vistas = [None, None, None, None]

    def _obtener_vista(idx: int):
        if _vistas[idx] is None:
            if idx == 0:
                _vistas[0] = vista_canciones(page)
            elif idx == 1:
                _vistas[1] = vista_grupos(page)
            elif idx == 2:
                _vistas[2] = vista_ensayos(page)
            elif idx == 3:
                _vistas[3] = vista_transponer(page)
        return _vistas[idx]

    contenedor_vista = ft.Container(content=_obtener_vista(0), expand=True)

    # ── NavigationBar moderno ─────────────────────────────────────────────────
    def _cambiar_tab(e):
        contenedor_vista.content = _obtener_vista(e.control.selected_index)
        page.update()

    nav_bar = ft.NavigationBar(
        selected_index=0,
        bgcolor=SUPERFICIE,
        indicator_color=f"{SECUNDARIO}20",
        elevation=8,
        on_change=_cambiar_tab,
        destinations=[
            ft.NavigationBarDestination(
                icon=ft.Icons.LIBRARY_MUSIC_OUTLINED,
                selected_icon=ft.Icons.LIBRARY_MUSIC,
                label="Canciones"
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.GROUPS_OUTLINED,
                selected_icon=ft.Icons.GROUPS,
                label="Grupos"
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.CALENDAR_MONTH_OUTLINED,
                selected_icon=ft.Icons.CALENDAR_MONTH,
                label="Ensayos"
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.PIANO_OUTLINED,
                selected_icon=ft.Icons.PIANO,
                label="Transponer"
            ),
        ]
    )

    # ── AppBar moderno ────────────────────────────────────────────────────────
    page.appbar = ft.AppBar(
        title=ft.Row(
            controls=[
                ft.Icon(ft.Icons.CHURCH, color=SUPERFICIE, size=24),
                ft.Text("Iglesia Musical", size=18, weight=ft.FontWeight.BOLD, color=SUPERFICIE),
            ],
            spacing=8,
        ),
        bgcolor=PRIMARIO,
        center_title=False,
        actions=[estado_firebase],
        elevation=0,
    )

    page.navigation_bar = nav_bar
    page.add(contenedor_vista)


# ── Arranque ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    ft.app(
        target=main,

        # view=ft.AppView.WEB_BROWSER,
        # port=8080,
    )