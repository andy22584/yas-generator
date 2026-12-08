"""
Arma el filter_complex de FFmpeg para el generador de Stories, sin tocar
disco ni saber nada de Flask -- recibe duraciones/transiciones y
devuelve texto, para poder probarlo con un print() suelto antes de
integrar nada (ver "if __name__" al final).

Orden de inputs que asume este modulo (el caller -- app.py -- debe armar
los "-i" de ffmpeg en este mismo orden):
  0..N-1        = slides normales (imagen o video, el caller decide los
                  flags de entrada segun el tipo; a este modulo no le
                  importa, solo filtra el stream de video)
  N             = imagen de cierre      (solo si hay_cierre -- es lo
                  ultimo que se ve, con su propio Ken Burns + transicion
                  circleopen; no hay ningun slide fijo despues)
  ultimo indice = musica                (solo si hay_musica -- si no hay
                  musica el caller no agrega ningun "-i" para audio, ver
                  _agregar_audio mas abajo)

Formato de salida fijo: 1080x1920 (9:16), 30fps -- mismo spec confirmado
via ffprobe sobre un Story real del negocio.
"""

ANCHO = 1080
ALTO = 1920
FPS = 30

DURACION_CIERRE = 3.0
DURACION_TRANSICION_CIRCLEOPEN = 0.9

# Fade in desde negro del primer slide -- fijo, no configurable desde la
# UI (igual que el cierre, pero al revés: la apertura siempre es la misma).
DURACION_FADE_INICIAL = 0.5

# Zoom suave en los slides normales (mas sutil que el del cierre, que ya
# es mas marcado por diseño -- ver zoompan del cierre mas abajo).
ZOOM_INCREMENTO_SLIDE = 0.0008
ZOOM_MAXIMO_SLIDE = 1.15

DURACION_TRANSICION_ENTRE_SLIDES = 0.8
DURACION_TRANSICION_CORTE = 0.08  # "corte directo": casi instantaneo, sin perderse en un caso especial aparte

# Nombres de transicion xfade validados contra "ffmpeg -h filter=xfade"
# en este build -- "corte" es un alias nuestro (no existe en ffmpeg) que
# mapeamos a un fundido brevisimo para no necesitar una rama de codigo
# aparte (concat vs xfade) en la cadena.
TRANSICIONES_VALIDAS = {
    "corte": "fade",
    "fade": "fade",
    "dissolve": "dissolve",
    "slideleft": "slideleft",
    "slideright": "slideright",
    "slideup": "slideup",
    "slidedown": "slidedown",
    "wipeleft": "wipeleft",
    "wiperight": "wiperight",
    "wipeup": "wipeup",
    "wipedown": "wipedown",
    "circleopen": "circleopen",
    "zoomin": "zoomin",
    "radial": "radial",
    "pixelize": "pixelize",
}

_NORMALIZAR = (
    f"scale={ANCHO}:{ALTO}:force_original_aspect_ratio=decrease,"
    f"pad={ANCHO}:{ALTO}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
)


def _duracion_transicion(clave_transicion: str, dur_a: float, dur_b: float) -> float:
    base = DURACION_TRANSICION_CORTE if clave_transicion == "corte" else DURACION_TRANSICION_ENTRE_SLIDES
    # Nunca mas larga que el 40% del clip mas corto de los dos lados --
    # evita offsets invalidos si el usuario puso una duracion muy chica.
    return min(base, dur_a * 0.4, dur_b * 0.4)


def construir_filtro(
    slides: list[dict],
    hay_cierre: bool,
    hay_musica: bool = True,
    musica_offset: float = 0.0,
) -> tuple[str, float]:
    """slides: lista de {"duracion": float, "transicion": str, "audio_original":
    bool, "es_video": bool, "musica_volumen_original": float}. El campo
    "transicion" del primer slide se ignora (no hay slide anterior con el
    que mezclarse). "audio_original" solo tiene sentido en un slide que sea
    un video real (el caller es responsable de no pasarlo en True para una
    imagen, acá no se valida el tipo de archivo) -- cuando es True, el
    audio propio de ese tramo de video se escucha en vez de la música
    durante su ventana de tiempo. "musica_volumen_original" (0.0-1.0, default
    0.0 = silencio total) controla cuánta música de fondo queda sonando por
    debajo del audio original en esa ventana. "es_video" determina la rama
    del Ken Burns (ver el loop mas abajo). "musica_offset" (segundos, default
    0.0) corre el punto de arranque de la pista de música -- el stream de
    entrada ya llega en loop infinito, así que un offset mayor al largo real
    del archivo simplemente seguir después de la primera vuelta.
    Devuelve (texto_filter_complex, duracion_total_seg).
    """
    if not slides:
        raise ValueError("Se necesita al menos un slide")

    n = len(slides)
    lineas = []
    offsets_inicio = [0.0] * n

    for i, slide in enumerate(slides):
        # settb explicito evita el "timebase do not match" de xfade mas
        # abajo. El fade inicial (fijo, no configurable) solo va en el
        # primer slide, cualquiera sea su tipo.
        fade_inicial = f",fade=t=in:st=0:d={DURACION_FADE_INICIAL}" if i == 0 else ""

        if slide.get("es_video"):
            # Un video ya trae sus propios frames distintos cuadro a
            # cuadro (-stream_loop -1 -t <duracion> en el input) -- d=1
            # hace que zoompan reciba un frame real de entrada por cada
            # frame de salida y zoomee sobre el contenido que cambia solo,
            # sin congelarlo en el primer cuadro.
            lineas.append(
                f"[{i}:v]{_NORMALIZAR},scale={ANCHO*2}:{ALTO*2},"
                f"zoompan=z='min(zoom+{ZOOM_INCREMENTO_SLIDE},{ZOOM_MAXIMO_SLIDE})':d=1:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={ANCHO}x{ALTO}:fps={FPS}"
                f"{fade_inicial},format=yuv420p,settb=1/{FPS}[v{i}]"
            )
        else:
            # Una imagen es un solo frame real -- "d" en zoompan es la
            # cantidad de cuadros de SALIDA que arma el propio filtro a
            # partir de ese unico frame (no "cuadros de entrada
            # consumidos"); con d=1 el acumulador de zoom se reiniciaba en
            # cada cuadro y el zoom nunca avanzaba (confirmado: frame
            # inicial y final identicos). El input llega en loop infinito
            # (sin "-t" -- lo acota el trim de aca abajo), para que
            # zoompan siempre tenga de donde arrancar su propio ciclo.
            cuadros = round(slide["duracion"] * FPS)
            lineas.append(
                f"[{i}:v]{_NORMALIZAR},scale={ANCHO*2}:{ALTO*2},"
                f"zoompan=z='min(zoom+{ZOOM_INCREMENTO_SLIDE},{ZOOM_MAXIMO_SLIDE})':d={cuadros}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={ANCHO}x{ALTO}:fps={FPS},"
                f"trim=end_frame={cuadros},setpts=PTS-STARTPTS"
                f"{fade_inicial},format=yuv420p,settb=1/{FPS}[v{i}]"
            )

    if n == 1:
        lineas.append("[v0]copy[vslides]")
        duracion_slides = slides[0]["duracion"]
    else:
        acumulado = slides[0]["duracion"]
        etiqueta_actual = "v0"
        for i in range(1, n):
            es_ultimo_joint = i == n - 1
            etiqueta_nueva = "vslides" if es_ultimo_joint else f"vs{i}"
            clave = slides[i].get("transicion", "fade")
            transicion_ffmpeg = TRANSICIONES_VALIDAS.get(clave, "fade")
            dur_transicion = _duracion_transicion(clave, acumulado, slides[i]["duracion"])
            offset = acumulado - dur_transicion
            offsets_inicio[i] = offset
            lineas.append(
                f"[{etiqueta_actual}][v{i}]xfade=transition={transicion_ffmpeg}:"
                f"duration={dur_transicion:.3f}:offset={offset:.3f}[{etiqueta_nueva}]"
            )
            acumulado = acumulado + slides[i]["duracion"] - dur_transicion
            etiqueta_actual = etiqueta_nueva
        duracion_slides = acumulado

    indice_siguiente = n

    if not hay_cierre:
        duracion_total = duracion_slides
        # El armado de arriba siempre deja el video en [vslides] (lo
        # reutiliza como input del xfade con el cierre cuando lo hay) --
        # sin cierre nadie lo renombra a [vout], que es lo que app.py
        # siempre espera mapear.
        lineas.append("[vslides]copy[vout]")
        filtro_video = ";\n".join(lineas)
        return _agregar_audio(
            filtro_video, duracion_total, indice_siguiente, hay_musica, slides, offsets_inicio, musica_offset
        ), duracion_total

    idx_cierre = indice_siguiente
    cuadros_cierre = round(DURACION_CIERRE * FPS)

    lineas.append(
        f"[{idx_cierre}:v]{_NORMALIZAR},scale={ANCHO*2}:{ALTO*2},"
        f"zoompan=z='min(zoom+0.0015,1.3)':d={cuadros_cierre}:"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={ANCHO}x{ALTO}:fps={FPS},"
        f"trim=end_frame={cuadros_cierre},setpts=PTS-STARTPTS,"
        f"format=yuv420p,settb=1/{FPS}[vclose]"
    )

    dur_circleopen = min(DURACION_TRANSICION_CIRCLEOPEN, duracion_slides * 0.4, DURACION_CIERRE * 0.4)
    offset1 = duracion_slides - dur_circleopen
    lineas.append(
        f"[vslides][vclose]xfade=transition=circleopen:"
        f"duration={dur_circleopen:.3f}:offset={offset1:.3f}[vout]"
    )

    duracion_total = duracion_slides + DURACION_CIERRE - dur_circleopen

    filtro_video = ";\n".join(lineas)
    indice_audio = idx_cierre + 1
    return _agregar_audio(
        filtro_video, duracion_total, indice_audio, hay_musica, slides, offsets_inicio, musica_offset
    ), duracion_total


# Fade cortito en el audio original del video al entrar/salir de su ventana
# -- sin esto el "mute" del resto de la pista contra su propio audio suena
# como un corte seco en vez de una transicion.
_FADE_AUDIO_ORIGINAL = 0.12


def _agregar_audio(
    filtro_video: str,
    duracion_total: float,
    indice_audio: int,
    hay_musica: bool,
    slides: list[dict],
    offsets_inicio: list[float],
    musica_offset: float = 0.0,
) -> str:
    indices_audio_original = [i for i, s in enumerate(slides) if s.get("audio_original")]
    etiqueta_base = "aout" if not indices_audio_original else "abase"

    if not hay_musica:
        # Sin musica el caller no agrega ningun "-i" de audio -- generamos
        # silencio del largo exacto del video en vez de referenciar un
        # input que no existe, asi el video final queda mudo salvo en los
        # tramos de video con audio_original activado.
        lineas_audio = [f"anullsrc=channel_layout=stereo:sample_rate=48000:d={duracion_total:.3f}[{etiqueta_base}]"]
    else:
        inicio_fade_out = max(duracion_total - 1.5, 0.0)
        fin_musica = musica_offset + duracion_total
        lineas_audio = [
            f"[{indice_audio}:a]atrim={musica_offset:.3f}:{fin_musica:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.4,afade=t=out:st={inicio_fade_out:.3f}:d=1.5[{etiqueta_base}]"
        ]

    # Por cada slide de video con "audio original": silenciar la musica/base
    # durante su ventana de tiempo (misma ventana que su crossfade visual,
    # ver offsets_inicio) y mezclar ahi el audio propio del clip en su lugar.
    etiqueta_actual = etiqueta_base
    for pos, i in enumerate(indices_audio_original):
        duracion_i = slides[i]["duracion"]
        inicio_i = offsets_inicio[i]
        fin_i = inicio_i + duracion_i
        fin_fade = max(duracion_i - _FADE_AUDIO_ORIGINAL, 0.0)
        delay_ms = round(inicio_i * 1000)
        lineas_audio.append(
            f"[{i}:a]atrim=0:{duracion_i:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={_FADE_AUDIO_ORIGINAL},afade=t=out:st={fin_fade:.3f}:d={_FADE_AUDIO_ORIGINAL},"
            f"adelay=delays={delay_ms}|{delay_ms}[aorig{i}]"
        )
        etiqueta_ducked = f"aduck{i}"
        # Por defecto 0.0 (silencio total durante la ventana, comportamiento
        # original) -- el caller puede subir esto si quiere que la música
        # se escuche de fondo, más baja, en vez de cortarse del todo.
        volumen_musica = slides[i].get("musica_volumen_original", 0.0)
        lineas_audio.append(
            f"[{etiqueta_actual}]volume=enable='between(t,{inicio_i:.3f},{fin_i:.3f})':volume={volumen_musica:.3f}[{etiqueta_ducked}]"
        )
        es_ultimo = pos == len(indices_audio_original) - 1
        etiqueta_mix = "aout" if es_ultimo else f"amix{i}"
        lineas_audio.append(
            f"[{etiqueta_ducked}][aorig{i}]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[{etiqueta_mix}]"
        )
        etiqueta_actual = etiqueta_mix

    return filtro_video + ";\n" + ";\n".join(lineas_audio)


if __name__ == "__main__":
    print("=== Sin cierre, 2 slides con transicion dissolve ===")
    filtro, dur = construir_filtro(
        [{"duracion": 3.0, "transicion": "fade"}, {"duracion": 4.0, "transicion": "dissolve"}],
        hay_cierre=False,
    )
    print(filtro)
    print(f"Duracion total esperada: {dur}s\n")

    print("=== Con cierre, 3 slides con transiciones variadas ===")
    filtro, dur = construir_filtro(
        [
            {"duracion": 3.0, "transicion": "fade"},
            {"duracion": 3.0, "transicion": "slideleft"},
            {"duracion": 3.0, "transicion": "corte"},
        ],
        hay_cierre=True,
    )
    print(filtro)
    print(f"Duracion total esperada: {dur}s")
