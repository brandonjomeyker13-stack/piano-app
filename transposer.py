"""
transposer.py — Motor de Transposición Musical
================================================
Algoritmo puro de Python. Sin IA, sin internet.

Tipos de acordes reconocidos:
  ✔ Mayores          C  D  G  A
  ✔ Menores          Cm Am  F#m  Bbm
  ✔ Mayor 7ª         Cmaj7  Gmaj9  Fmaj7
  ✔ Menor 7ª         Am7  Dm9  Bm11
  ✔ Dominante 7ª     G7  B7  C9  D13
  ✔ Disminuidos      Bdim  Cdim7  F#dim
  ✔ Semidisminuido   Bm7b5  (m7 con quinta bemol)
  ✔ Aumentados       Caug  Gaug
  ✔ Suspendidos      Asus4  Dsus2  Esus4
  ✔ Agregados        Cadd9  Gadd11
  ✔ Slash chords     G/B  C/E  Am/G  F#m/A
  ✔ Bemoles/sostenidos en raíz: Bb  Eb  F#  C#  Ab  Db
"""

import re

# ── Escalas cromáticas ────────────────────────────────────────────────────────
# La escala cromática tiene 12 semitonos. Cada posición tiene dos nombres:
# el del sostenido (#) y el del bemol (b). Son enarmónicos (mismo sonido).
#
#  Pos:  0   1    2   3    4   5   6    7   8    9   10   11
ESCALA_SOSTENIDOS = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
ESCALA_BEMOLES    = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']

# Mapa de equivalencias enarmónicas → normaliza todo a sostenidos para indexar
ENHARMONICOS: dict[str, str] = {
    'Cb': 'B',   'Db': 'C#',  'Eb': 'D#',  'Fb': 'E',
    'Gb': 'F#',  'Ab': 'G#',  'Bb': 'A#',  'E#': 'F',  'B#': 'C',
}

# Lista de todas las notas válidas (para validación rápida)
NOTAS_VALIDAS: set[str] = set(ESCALA_SOSTENIDOS) | set(ESCALA_BEMOLES)


# ── Funciones de nota individual ──────────────────────────────────────────────

def _nota_a_indice(nota: str) -> int:
    """
    Convierte una nota a su índice cromático (0–11).
    Retorna -1 si la nota no es reconocida.

    Ejemplos:
        'C'  → 0
        'C#' → 1
        'Bb' → 10  (equivale a A#, posición 10)
        'Db' → 1   (equivale a C#, posición 1)
    """
    normalizada = ENHARMONICOS.get(nota, nota)   # Bb → A#, Db → C#, etc.
    try:
        return ESCALA_SOSTENIDOS.index(normalizada)
    except ValueError:
        return -1


def _transponer_nota(nota: str, semitonos: int, usar_bemoles: bool) -> str:
    """
    Desplaza una nota N semitonos en la escala cromática (circular).

    El operador módulo (%) hace que la escala sea circular:
        B + 1 semitono → índice 12 % 12 = 0 → C  ✓

    Parámetros:
        nota         : ej. 'G', 'Bb', 'F#'
        semitonos    : positivo (sube) o negativo (baja)
        usar_bemoles : True → Eb, Bb; False → D#, A#
    """
    idx = _nota_a_indice(nota)
    if idx == -1:
        return nota                   # Nota no reconocida: devolver sin cambios
    nuevo_idx = (idx + semitonos) % 12
    return ESCALA_BEMOLES[nuevo_idx] if usar_bemoles else ESCALA_SOSTENIDOS[nuevo_idx]


# ── Expresión Regular para detectar acordes ───────────────────────────────────
#
# ANATOMÍA DE UN ACORDE:
#
#   G  maj  7   /  B
#   ▲   ▲   ▲      ▲
#   │   │   │      └─ Nota de bajo (slash chord) — opcional
#   │   │   └──────── Extensión numérica (7, 9, 11, 13)
#   │   └──────────── Calidad (maj, m, dim, aug, sus, add) — opcional
#   └──────────────── Nota raíz — obligatoria
#
# ORDEN EN LA ALTERNANCIA: el más largo/específico PRIMERO para evitar
# que "m" capture antes que "maj", o "dim" antes que "dim7".
#
# Sufijos soportados (ordenados de más específico a menos):
_SUFIJO = (
    r'(?:'
    r'mmaj\d*'      # Acorde menor-mayor: Cmmaj7
    r'|maj\d*'      # Mayor extendido: maj, maj7, maj9
    r'|m7b5'        # Semidisminuido: Bm7b5
    r'|m\d*'        # Menor: m, m7, m9, m11, m13
    r'|dim\d*'      # Disminuido: dim, dim7
    r'|aug\d*'      # Aumentado: aug, aug7
    r'|sus[24]'     # Suspendido: sus4, sus2
    r'|add\d+'      # Agregado: add9, add11
    r'|b\d+'        # Alteración: b5, b9
    r'|\d+'         # Solo número: 7, 9, 11, 13
    r')*'
)

# El patrón completo con lookbehind y lookahead para no capturar palabras
# que comiencen con A-G pero no sean acordes (ej: "Dios", "Gloria")
PATRON_ACORDE = re.compile(
    r'(?<![A-Za-z#b])'      # Lookbehind: no precedido de letra/símbolo musical
    r'([A-G][#b]?)'          # (Grupo 1) Nota raíz
    + _SUFIJO +               # Sufijo del acorde (sin capturar)
    r'(?:/([A-G][#b]?))?'    # (Grupo 2) Nota de bajo — opcional
    r'(?![a-zA-Z])'          # Lookahead: no seguido de letra (evita "Gloria", "Do")
)


# ── Función principal: transponer texto completo ──────────────────────────────

def transponer_texto(texto: str, semitonos: int, usar_bemoles: bool = False) -> str:
    """
    Transpone todos los acordes encontrados en `texto` por N semitonos.

    El texto puede contener mezcla de líneas de acordes y líneas de letra.
    Solo se modifican los tokens que el patrón identifica como acordes;
    el resto del texto (letra, espacios, signos) se preserva intacto.

    Parámetros:
        texto        : texto con acordes intercalados (ej: "G  Em  C  D\\nEn tu presencia...")
        semitonos    : entero (positivo = sube, negativo = baja, 0 = sin cambio)
        usar_bemoles : si True, prefiere notación con ♭ (Eb, Bb) en vez de # (D#, A#)

    Ejemplo:
        transponer_texto("G  Em  C  D", 2)
        → "A  F#m  D  E"

        transponer_texto("Bb  Gm  Eb  F", -2, usar_bemoles=True)
        → "Ab  Fm  Db  Eb"
    """
    if semitonos == 0:
        return texto    # Optimización: nada que hacer

    def _reemplazar(m: re.Match) -> str:
        """Función de sustitución llamada por re.sub para cada acorde encontrado."""
        texto_match = m.group(0)    # Acorde completo, ej: "F#m7"
        raiz  = m.group(1)          # Solo la raíz, ej: "F#"
        bajo  = m.group(2)          # Nota del bajo si hay slash, ej: "A" en "F#m/A"

        # El sufijo es todo lo que hay entre raíz y bajo (o raíz y fin)
        if bajo:
            # Ej: "F#m/A" → sufijo = "m"
            sufijo = texto_match[len(raiz): texto_match.rfind('/' + bajo)]
        else:
            # Ej: "Cmaj7" → sufijo = "maj7"
            sufijo = texto_match[len(raiz):]

        nueva_raiz = _transponer_nota(raiz, semitonos, usar_bemoles)
        resultado  = nueva_raiz + sufijo

        if bajo:
            resultado += '/' + _transponer_nota(bajo, semitonos, usar_bemoles)

        return resultado

    return PATRON_ACORDE.sub(_reemplazar, texto)


# ── Funciones auxiliares ──────────────────────────────────────────────────────

def obtener_nota_resultante(nota_original: str, semitonos: int,
                            usar_bemoles: bool = False) -> str:
    """
    Devuelve la nota resultante sin modificar texto completo.
    Útil para mostrar la tonalidad actual en la UI.

    Ejemplo:
        obtener_nota_resultante('G', 2)   → 'A'
        obtener_nota_resultante('A', -2)  → 'G'
    """
    return _transponer_nota(nota_original, semitonos, usar_bemoles)


def listar_notas_escala(usar_bemoles: bool = False) -> list[str]:
    """Retorna la escala cromática completa (útil para poblar ComboBoxes)."""
    return ESCALA_BEMOLES if usar_bemoles else ESCALA_SOSTENIDOS


# ── Bloque de prueba (ejecutar directamente para verificar) ───────────────────
if __name__ == "__main__":
    casos_prueba = [
        ("C",         2,  False, "D"),
        ("G",         5,  False, "C"),
        ("Bb",       -2,  True,  "Ab"),
        ("F#m",       2,  False, "G#m"),
        ("Cmaj7",     1,  False, "C#maj7"),
        ("Bdim7",     3,  False, "Ddim7"),
        ("Asus4",    -1,  True,  "Absus4"),
        ("Am7b5",     4,  False, "C#m7b5"),
        ("G/B",       2,  False, "A/C#"),
    ]

    print("═" * 50)
    print("  PRUEBAS DE TRANSPOSICIÓN")
    print("═" * 50)
    for acorde, semi, bemoles, esperado in casos_prueba:
        resultado = transponer_texto(acorde, semi, bemoles)
        estado = "✅" if resultado == esperado else "❌"
        print(f"  {estado}  {acorde:10} +{semi:2}st → {resultado:10} (esperado: {esperado})")
    print("═" * 50)

    # Prueba de texto completo
    letra_ejemplo = """G      Em     C      D
En tu presencia Señor
G      Em     Am     D7
Quiero adorarte hoy"""

    print("\nTexto original:")
    print(letra_ejemplo)
    print("\nTranspuesto +2 semitonos:")
    print(transponer_texto(letra_ejemplo, 2))
    print("\nTranspuesto -3 semitonos (con bemoles):")
    print(transponer_texto(letra_ejemplo, -3, usar_bemoles=True))