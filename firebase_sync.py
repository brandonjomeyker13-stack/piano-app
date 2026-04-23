"""
firebase_sync.py — Sincronización con Firebase Realtime Database
=================================================================
Estrategia OFFLINE-FIRST:
  1. SQLite responde SIEMPRE e INSTANTÁNEAMENTE (fuente de verdad local).
  2. Firebase se usa como espejo en la nube: se actualiza en segundo plano.
  3. Si Firebase falla (sin internet, credenciales incorrectas, etc.),
     la app sigue funcionando sin mostrar errores al usuario.

API utilizada: Firebase REST API (sin SDK pesado)
  → Requiere solo la librería `requests` (pip install requests)
  → Funciona en escritorio y en Android/iOS vía Flet
  → No necesita archivo google-services.json

CÓMO CONFIGURAR:
  1. Ve a https://console.firebase.google.com
  2. Crea un proyecto → Realtime Database → Crear base de datos
  3. En "Reglas", permite lectura/escritura temporal para pruebas:
         { "rules": { ".read": true, ".write": true } }
  4. Copia la URL de tu base de datos (ej: https://mi-iglesia-default-rtdb.firebaseio.com)
  5. Pégala en FIREBASE_URL abajo.

Para producción, usa autenticación:
  → Genera una API Key en Configuración del proyecto → General
  → Implementa login con email/contraseña de Firebase Auth
"""

import threading
import requests
import json
import os
from typing import Callable, Optional

# ── Configuración ─────────────────────────────────────────────────────────────
# Reemplaza con la URL de TU proyecto Firebase
FIREBASE_URL = os.environ.get(
    "FIREBASE_URL",
    "https://iglesiamusical-ca60a-default-rtdb.firebaseio.com"
)

# Timeout en segundos para peticiones HTTP (evita que la app se cuelgue)
TIMEOUT = 8


# ╔══════════════════════════════════════════════════════════════════════════╗
# ║  CLIENTE FIREBASE REST                                                 ║
# ╚══════════════════════════════════════════════════════════════════════════╝

class FirebaseClient:
    """
    Cliente minimalista para Firebase Realtime Database usando la REST API.

    Cada método de escritura lanza un hilo daemon (background thread) para
    no bloquear el hilo principal de la UI de Flet.

    Estructura de datos en Firebase:
    {
      "grupos":   { "1": { "nombre": "Alabanza", ... }, ... },
      "canciones":{ "1": { "titulo": "Eres Fiel", ... }, ... },
      "ensayos":  { "1": { "grupo_id": 1, "fecha": "2025-01-01", ... }, ... }
    }
    """

    def __init__(self, base_url: str = FIREBASE_URL):
        self.base_url = base_url.rstrip("/")
        self._disponible: Optional[bool] = None   # None = no verificado aún

    # ── Verificación de conectividad ──────────────────────────────────────────

    def verificar_conexion(self) -> bool:
        """
        Hace un GET liviano para saber si Firebase está accesible.
        Guarda el resultado en caché para no repetir la petición.
        """
        try:
            r = requests.get(
                f"{self.base_url}/.json?shallow=true",
                timeout=TIMEOUT
            )
            self._disponible = r.status_code == 200
        except Exception:
            self._disponible = False
        return self._disponible

    @property
    def disponible(self) -> bool:
        """True si la última verificación fue exitosa."""
        return bool(self._disponible)

    # ── Método interno de escritura ───────────────────────────────────────────

    def _put(self, ruta: str, datos: dict) -> bool:
        """
        PUT /ruta.json  →  crea o sobreescribe el nodo completo.

        Se llama siempre en un hilo separado.
        Retorna True si tuvo éxito, False si falló.
        """
        try:
            url = f"{self.base_url}/{ruta}.json"
            r = requests.put(url, json=datos, timeout=TIMEOUT)
            return r.status_code == 200
        except Exception:
            return False

    def _post(self, ruta: str, datos: dict) -> str | None:
        """
        POST /ruta.json → Firebase genera un ID unico (push semantics).
        Equivale a .push() del SDK oficial.
        Retorna el nombre/key generado por Firebase, o None si falla.
        """
        try:
            url = f"{self.base_url}/{ruta}.json"
            r = requests.post(url, json=datos, timeout=TIMEOUT)
            if r.status_code == 200:
                return r.json().get("name")
        except Exception:
            pass
        return None

    def _delete(self, ruta: str) -> bool:
        """DELETE /ruta.json  →  elimina el nodo."""
        try:
            url = f"{self.base_url}/{ruta}.json"
            r = requests.delete(url, timeout=TIMEOUT)
            return r.status_code == 200
        except Exception:
            return False

    def _get(self, ruta: str) -> Optional[dict]:
        """GET /ruta.json  →  lee el nodo completo."""
        try:
            url = f"{self.base_url}/{ruta}.json"
            r = requests.get(url, timeout=TIMEOUT)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        return None

    # ── API pública: escritura en background ──────────────────────────────────

    def sincronizar_en_bg(self, ruta: str, datos: dict,
                          callback: Optional[Callable[[bool], None]] = None) -> None:
        """
        Lanza _put en un hilo daemon para no bloquear la UI.

        Parámetros:
            ruta     : ej. "grupos/3"
            datos    : dict con los datos a guardar
            callback : función opcional que recibe True/False (éxito/fallo)
        """
        def _tarea():
            exito = self._put(ruta, datos)
            if callback:
                callback(exito)

        t = threading.Thread(target=_tarea, daemon=True)
        t.start()

    def eliminar_en_bg(self, ruta: str,
                       callback: Optional[Callable[[bool], None]] = None) -> None:
        """Lanza _delete en un hilo daemon."""
        def _tarea():
            exito = self._delete(ruta)
            if callback:
                callback(exito)

        t = threading.Thread(target=_tarea, daemon=True)
        t.start()

    def push_en_bg(self, ruta: str, datos: dict,
                   callback: Optional[Callable[[Optional[str]], None]] = None) -> None:
        """
        Equivalente a .push() del SDK oficial de Firebase.
        Usa POST para que Firebase genere un key unico automaticamente.

        Util cuando no se tiene un ID local previo.

        Parametros:
            ruta     : nodo padre, ej. "ensayos"
            datos    : dict a guardar como hijo nuevo
            callback : recibe el firebase_key generado (str) o None si fallo
        """
        def _tarea():
            firebase_key = self._post(ruta, datos)
            if callback:
                callback(firebase_key)

        threading.Thread(target=_tarea, daemon=True).start()

    # ── Sincronización inicial completa ───────────────────────────────────────

    def obtener_coleccion(self, coleccion: str) -> Optional[dict]:
        """
        Lee una coleccion especifica de Firebase sin descargar el arbol completo.

        Parametros:
            coleccion : "grupos" | "canciones" | "ensayos"

        Retorna un dict {id: datos} o None si falla / no hay conexion.
        """
        return self._get(coleccion)

    def descargar_todo(self) -> Optional[dict]:
        """
        Descarga toda la base de datos remota de una sola vez.
        Útil al iniciar la app para detectar cambios hechos en otro dispositivo.

        Retorna un dict con llaves "grupos", "canciones", "ensayos",
        o None si falla la conexión.
        """
        return self._get("")   # GET /.json descarga el árbol completo

    def subir_volcado_completo(self, grupos: list, canciones: list,
                               ensayos: list) -> None:
        """
        Sube todos los datos locales a Firebase de una sola vez.
        Util la primera vez que hay conexion, o para resolver conflictos.

        Convierte los sqlite3.Row (que no son JSON serializables) a dicts.
        """
        def _row_a_dict(fila) -> dict:
            return dict(fila) if fila else {}

        datos = {
            "grupos":    {str(g["id"]): _row_a_dict(g) for g in grupos},
            "canciones": {str(c["id"]): _row_a_dict(c) for c in canciones},
            "ensayos":   {str(e["id"]): _row_a_dict(e) for e in ensayos},
        }
        self.sincronizar_en_bg("", datos)

    def iniciar_monitor_conexion(
        self,
        intervalo: int = 30,
        on_conectado: Optional[Callable[[], None]] = None,
        on_desconectado: Optional[Callable[[], None]] = None,
    ) -> None:
        """
        Lanza un hilo daemon que verifica la conectividad cada `intervalo` seg.

        - on_conectado   : se llama cuando pasa de OFFLINE → ONLINE (reconexion)
        - on_desconectado: se llama cuando pasa de ONLINE  → OFFLINE

        El estado inicial (None) no dispara ningun callback; solo los CAMBIOS
        de estado lo hacen.
        """
        def _monitor():
            import time
            estado_previo = self._disponible   # None en el primer ciclo
            while True:
                time.sleep(intervalo)
                nuevo_estado = self.verificar_conexion()
                if nuevo_estado and not estado_previo:
                    # Transicion OFFLINE → ONLINE
                    if on_conectado:
                        on_conectado()
                elif not nuevo_estado and estado_previo:
                    # Transicion ONLINE → OFFLINE
                    if on_desconectado:
                        on_desconectado()
                estado_previo = nuevo_estado

        threading.Thread(target=_monitor, daemon=True).start()


# ── Instancia global (singleton) ─────────────────────────────────────────────
# Importar así desde main.py:
#   from firebase_sync import firebase
firebase = FirebaseClient()