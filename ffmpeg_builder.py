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

# Interpolacion entre "fit" (como siempre: se ve el cuadro entero, puede
# dejar franjas negras arriba/abajo o a los costados) y "fill" (cero
# franjas, recorta lo que sobre en el eje mas largo) -- 0.0 = fit puro
# (nivel "none"), 1.0 = fill puro ("3x"). "1x"/"2x" son pasos intermedios
# en tercios de ese camino. Pedido del dueño: sus timelapses en 1920x1080
# quedaban con franjas grandes arriba/abajo al entrar en el cuadro 9:16.
ZOOM_NIVELES_FRACCION = {"none": 0.0, "1x": 1 / 3, "2x": 2 / 3, "3x": 1.0}


def _normalizar(nivel_zoom: str = "none") -> str:
    """Fragmento de filtro que lleva cualquier frame de entrada a
    exactamente ANCHOxALTO -- primer paso en los 4 lugares donde se arma
    un stream de video (slide normal con/sin Ken Burns, video con/sin Ken
    Burns) y en el cierre.

    nivel_zoom="none" (default): idéntico byte a byte al _NORMALIZAR fijo
    de siempre (scale decrease + pad) -- cero cambio de comportamiento
    para quien no toca el control nuevo.

    nivel_zoom="1x"/"2x"/"3x": en vez de "decrease" (fija la escala en el
    minimo de los dos ejes, dejando franjas si el aspect ratio de origen
    no es 9:16), se calcula una escala intermedia entre esa ("fit") y la
    maxima de los dos ejes ("fill", cero franjas) usando iw/ih -- expresiones
    de FFmpeg resueltas en tiempo de ejecucion contra el ancho/alto real de
    cada clip, no un numero fijo. Como a niveles bajos un eje puede seguir
    quedando mas chico que el cuadro, el pad de abajo primero garantiza "al
    menos ANCHOxALTO" en los dos ejes antes del crop final al tamaño exacto.
    """
    t = ZOOM_NIVELES_FRACCION.get(nivel_zoom, 0.0)
    if t <= 0.0:
        return (
            f"scale={ANCHO}:{ALTO}:force_original_aspect_ratio=decrease,"
            f"pad={ANCHO}:{ALTO}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
        )
    escala = (
        f"(min({ANCHO}/iw\\,{ALTO}/ih)"
        f"+{t}*(max({ANCHO}/iw\\,{ALTO}/ih)-min({ANCHO}/iw\\,{ALTO}/ih)))"
    )
    # "2*trunc(.../2)" fuerza el ancho resultante a ser siempre par --
    # confirmado con un render real que, sin esto, un ancho impar (p.ej.
    # 2635px) hace que el "pad" de abajo lo redondee hacia abajo para
    # mantener yuv420p, quedando MAS CHICO que la entrada y tirando
    # "Padded dimensions cannot be smaller than input dimensions". h=-2
    # (en vez de -1) fuerza lo mismo del lado de la altura derivada.
    return (
        f"scale=w='2*trunc(iw*{escala}/2)':h=-2,"
        f"pad=w='max(iw\\,{ANCHO})':h='max(ih\\,{ALTO})':x='(ow-iw)/2':y='(oh-ih)/2':color=black,"
        f"crop={ANCHO}:{ALTO},setsar=1"
    )


def _tpad_congelado(duracion_slide: float) -> str:
    """Fragmento de filtro (con coma final) que congela el ultimo cuadro
    del clip durante "duracion_slide" segundos extra -- un margen a
    proposito generoso (siempre alcanza con un solo frame real para
    clonar), pensado para que el "trim=end_frame=..." que sigue siempre
    tenga de donde cortar, sin importar cuanto contenido real haya
    decodificado el clip.

    Antes esto se activaba solo si "duracion_real_video" (via ffprobe,
    ver app.py) decia que el clip no alcanzaba -- bug real encontrado
    (2026-12-22): en una grabacion de pantalla de celular, la duracion
    que reporta ffprobe sobre el contenedor no siempre coincide con la
    cantidad real de cuadros decodificables (conocido en grabadores de
    pantalla), asi que esa cuenta decia "alcanza" cuando en realidad el
    video cortaba antes -- sin ningun freeze de respaldo, el resto de la
    cadena de xfade se quedaba esperando cuadros que nunca llegaban y
    el video final cortaba ahi (el audio seguia porque se arma aparte,
    con una duracion fija). Aplicar el margen siempre, sin confiar en
    esa cuenta, y recortar siempre al cuadro exacto despues, hace que la
    duracion de esta slide sea correcta pase lo que pase con el metraje
    real -- tambien reemplaza al viejo bug ya resuelto de "el loop
    entero se repetia dos veces en 2x" (el margen frena en seco en el
    trim, nunca repite el clip).
    """
    return f"tpad=stop_mode=clone:stop_duration={duracion_slide:.3f},"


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
    bool, "es_video": bool, "musica_volumen_original": float, "velocidad":
    float}. El campo "transicion" del primer slide se ignora (no hay slide
    anterior con el que mezclarse). "audio_original" solo tiene sentido en
    un slide que sea un video real (el caller es responsable de no pasarlo
    en True para una imagen, acá no se valida el tipo de archivo) -- cuando
    es True, el audio propio de ese tramo de video se escucha en vez de la
    música durante su ventana de tiempo. "musica_volumen_original" (0.0-1.0,
    default 0.0 = silencio total) controla cuánta música de fondo queda
    sonando por debajo del audio original en esa ventana. "es_video"
    determina la rama del Ken Burns (ver el loop mas abajo). "velocidad"
    (default 1.0, solo tiene efecto en un slide con "es_video") acelera la
    reproducción del clip -- el caller debe haber pedido "duracion *
    velocidad" segundos de fuente cruda via "-t" para que, una vez
    comprimida esa ventana a "duracion" segundos acá adentro, el resultado
    dure exactamente lo pedido. "musica_offset" (segundos, default 0.0)
    corre el punto de arranque de la pista de música -- el stream de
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
        # settb explicito evita el "timebase do not match" de xfade mas abajo.
        if slide.get("sin_zoom"):
            # Sin Ken Burns: ni zoompan ni el sobre-escalado previo (solo
            # existia para evitar el jitter de zoompan). En un video evita
            # el recorte de hasta ~7.5% por lado que el zoom-in le comia a
            # los bordes que ya llegaban justos al cuadro (ver pregunta del
            # dueño sobre el timelapse de la Snapmaker U1).
            if slide.get("es_video"):
                velocidad = slide.get("velocidad", 1.0)
                cuadros = round(slide["duracion"] * FPS)
                lineas.append(
                    f"[{i}:v]{_normalizar(slide.get('nivel_zoom', 'none'))},"
                    f"setpts=PTS/{velocidad},fps={FPS},"
                    f"{_tpad_congelado(slide['duracion'])}"
                    f"trim=end_frame={cuadros},setpts=PTS-STARTPTS,"
                    f"format=yuv420p,settb=1/{FPS}[v{i}]"
                )
            else:
                cuadros = round(slide["duracion"] * FPS)
                lineas.append(
                    f"[{i}:v]{_normalizar(slide.get('nivel_zoom', 'none'))},fps={FPS},trim=end_frame={cuadros},"
                    f"setpts=PTS-STARTPTS,format=yuv420p,settb=1/{FPS}[v{i}]"
                )
        elif slide.get("es_video"):
            # Un video ya trae sus propios frames distintos cuadro a
            # cuadro (-stream_loop -1 -t <duracion*velocidad> en el input)
            # -- d=1 hace que zoompan reciba un frame real de entrada por
            # cada frame de salida y zoomee sobre el contenido que cambia
            # solo, sin congelarlo en el primer cuadro. OJO: el "fps" que
            # recibe zoompan es solo metadata de salida -- zoompan con d=1
            # pasa cuadros 1 a 1 sin re-muestrear por PTS, asi que un
            # setpts solo (sin un filtro "fps" de verdad antes) no acelera
            # nada: zoompan igual emite un cuadro de salida por cada cuadro
            # de entrada que haya, sea cual sea su timestamp (confirmado
            # con un render real: duracion resultante = duracion*velocidad,
            # el doble de lo esperado a 2x). Por eso el filtro "fps={FPS}"
            # real va ANTES del zoompan: descarta/duplica cuadros segun la
            # linea de tiempo ya comprimida por setpts, dejando ya la
            # cantidad correcta de cuadros (duracion*FPS) para que zoompan
            # los pase 1 a 1 sin alterar la duracion.
            velocidad = slide.get("velocidad", 1.0)
            cuadros = round(slide["duracion"] * FPS)
            lineas.append(
                f"[{i}:v]{_normalizar(slide.get('nivel_zoom', 'none'))},"
                f"setpts=PTS/{velocidad},fps={FPS},"
                f"{_tpad_congelado(slide['duracion'])}"
                f"trim=end_frame={cuadros},setpts=PTS-STARTPTS,"
                f"scale={ANCHO*2}:{ALTO*2},"
                f"zoompan=z='min(zoom+{ZOOM_INCREMENTO_SLIDE},{ZOOM_MAXIMO_SLIDE})':d=1:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={ANCHO}x{ALTO}:fps={FPS}"
                f",format=yuv420p,settb=1/{FPS}[v{i}]"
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
                f"[{i}:v]{_normalizar(slide.get('nivel_zoom', 'none'))},scale={ANCHO*2}:{ALTO*2},"
                f"zoompan=z='min(zoom+{ZOOM_INCREMENTO_SLIDE},{ZOOM_MAXIMO_SLIDE})':d={cuadros}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={ANCHO}x{ALTO}:fps={FPS},"
                f"trim=end_frame={cuadros},setpts=PTS-STARTPTS"
                f",format=yuv420p,settb=1/{FPS}[v{i}]"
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
        f"[{idx_cierre}:v]{_normalizar('none')},scale={ANCHO*2}:{ALTO*2},"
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
        velocidad_i = slides[i].get("velocidad", 1.0)
        inicio_i = offsets_inicio[i]
        fin_i = inicio_i + duracion_i
        fin_fade = max(duracion_i - _FADE_AUDIO_ORIGINAL, 0.0)
        delay_ms = round(inicio_i * 1000)
        # atempo antes del atrim: el audio crudo de [i:a] llega con el
        # mismo "-t" que se le pidio al video de ese input en app.py
        # (duracion*velocidad, o menos si el clip no alcanzaba) --
        # atempo lo comprime por velocidad y el atrim de abajo listo
        # corta (o, si quedo corto, simplemente toma todo lo que hay) a
        # "duracion" segundos para que quede sincronizado con el video.
        lineas_audio.append(
            f"[{i}:a]atempo={velocidad_i},atrim=0:{duracion_i:.3f},asetpts=PTS-STARTPTS,"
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

    print("\n=== Video con zoom 2x y clip corto (menos metraje que duracion*velocidad) ===")
    filtro, dur = construir_filtro(
        [{
            "duracion": 4.0, "transicion": "fade", "es_video": True,
            "velocidad": 2.0, "nivel_zoom": "2x",
        }],
        hay_cierre=False,
    )
    print(filtro)
    print(f"Duracion total esperada: {dur}s")
