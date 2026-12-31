"""
Generador de Stories para Instagram -- herramienta local de un solo
usuario (no hay login, no se expone a internet). Arma un video 1080x1920
a partir de slides subidos + musica, usando el FFmpeg del sistema
(subprocess, sin shell=True). Ver ffmpeg_builder.py para el armado del
filter_complex.
"""

import datetime
import json
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from ffmpeg_builder import TRANSICIONES_VALIDAS, construir_filtro

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
UPLOADS_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"
DEFAULT_ENDING_DIR = BASE_DIR / "default_ending"
AUDIO_DIR = BASE_DIR / "audio"
VIDEOS_DIR = BASE_DIR / "videos"
# Fondo fijo para "Agregar slide personalizado" -- mismo patrón que
# default_ending/ (una sola imagen, la primera por orden alfabetico si
# hay mas de una), el usuario la pone a mano en esta carpeta. El texto
# que se compone encima lo arma el canvas del frontend (ver
# /custom-slide/fondo y app.js) -- este archivo nunca se edita ni se
# copia, solo se sirve de lectura para dibujar arriba.
CUSTOM_SLIDE_DIR = BASE_DIR / "custom_slide"
CONFIG_PATH = BASE_DIR / "config.json"

UPLOADS_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
DEFAULT_ENDING_DIR.mkdir(exist_ok=True)
AUDIO_DIR.mkdir(exist_ok=True)
VIDEOS_DIR.mkdir(exist_ok=True)
CUSTOM_SLIDE_DIR.mkdir(exist_ok=True)

CONFIG_DEFAULT = {"puerto": 5151, "idioma": "es", "tema": "oscuro"}
IDIOMAS_VALIDOS = ("es", "en")
TEMAS_VALIDOS = ("oscuro", "claro")


def _cargar_config():
    # Self-healing: un config.json faltante o con claves de menos (versión
    # vieja, o borrado a mano) se completa con los defaults y se reescribe,
    # en vez de fallar -- esta es la única fuente de verdad para puerto/
    # idioma/tema, se lee una sola vez acá al levantar el proceso.
    config = dict(CONFIG_DEFAULT)
    if CONFIG_PATH.is_file():
        try:
            guardado = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(guardado, dict):
                config.update({k: v for k, v in guardado.items() if k in CONFIG_DEFAULT})
        except (json.JSONDecodeError, OSError):
            pass
    _guardar_config(config)
    return config


def _guardar_config(config):
    CONFIG_PATH.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")


CONFIG = _cargar_config()

EXTENSIONES_IMAGEN_VALIDAS = (".jpg", ".jpeg", ".png", ".webp")
EXTENSIONES_VIDEO_VALIDAS = (".mp4", ".mov", ".webm", ".m4v")
EXTENSIONES_SLIDE_VALIDAS = EXTENSIONES_IMAGEN_VALIDAS + EXTENSIONES_VIDEO_VALIDAS
EXTENSIONES_AUDIO_VALIDAS = (".mp3", ".wav")
DURACION_MINIMA = 0.2
DURACION_MAXIMA = 30.0

# Solo tiene efecto en un slide que sea video real (ver _es_video) -- acelera
# la reproducción del clip, como la velocidad de reproducción de YouTube.
VELOCIDADES_VALIDAS = (1.0, 1.5, 1.75, 2.0)
VELOCIDAD_DEFAULT = 1.0

# Nivel de "zoom" para achicar las franjas negras de un slide que no es
# 9:16 (ver ffmpeg_builder.ZOOM_NIVELES_FRACCION) -- aplica a imagenes y
# videos por igual.
ZOOM_NIVELES_VALIDOS = ("none", "1x", "2x", "3x")
ZOOM_NIVEL_DEFAULT = "none"

# "preset" de libx264 es velocidad de encoding, no resolución -- mas lento
# comprime mejor a igual CRF. CRF mas bajo = mejor calidad/mas pesado.
CALIDADES = {
    "baja": {"preset": "veryfast", "crf": "23", "audio_bitrate": "128k"},
    "media": {"preset": "medium", "crf": "20", "audio_bitrate": "192k"},
    "alta": {"preset": "veryslow", "crf": "16", "audio_bitrate": "256k"},
}
CALIDAD_DEFAULT = "alta"

# Jobs de generación en curso/terminados, por job_id -- un diccionario en
# memoria alcanza (un solo usuario local, el proceso de Flask no se
# comparte entre máquinas). El lock protege el acceso concurrente entre el
# hilo de cada render y los requests de /estado y /cancelar.
JOBS_LOCK = threading.Lock()
JOBS = {}

app = Flask(__name__)


@app.errorhandler(Exception)
def manejar_error_inesperado(exc):
    # Red de seguridad: sin esto, cualquier excepcion no prevista (p.ej.
    # un PermissionError transitorio de Windows al limpiar uploads/)
    # devuelve la pagina HTML de error por defecto de Flask, y el
    # frontend explota con "Unexpected token '<'" al intentar
    # resp.json() -- este handler garantiza que /generar (y cualquier
    # otra ruta) siempre responda JSON.
    if isinstance(exc, HTTPException):
        return exc
    app.logger.exception("Error inesperado")
    return jsonify({"error": True, "mensaje": f"Error inesperado: {exc}"}), 500


def _extension_valida(nombre_archivo, extensiones_validas):
    return Path(nombre_archivo).suffix.lower() in extensiones_validas


def _es_video(nombre_archivo):
    return Path(nombre_archivo).suffix.lower() in EXTENSIONES_VIDEO_VALIDAS


def _buscar_imagen_cierre_fija():
    # El toggle "usar siempre la imagen de default_ending/" del frontend no
    # sube nada -- toma lo que haya en esta carpeta del proyecto. Si hay
    # mas de una imagen, se usa la primera por orden alfabetico (determinista).
    candidatas = sorted(
        p for p in DEFAULT_ENDING_DIR.iterdir()
        if p.is_file() and _extension_valida(p.name, EXTENSIONES_IMAGEN_VALIDAS)
    )
    return candidatas[0] if candidatas else None


def _buscar_fondo_custom_slide():
    # Mismo criterio que _buscar_imagen_cierre_fija(): toma lo que haya en
    # la carpeta del proyecto, primera por orden alfabetico si hay mas de
    # un archivo (determinista).
    candidatas = sorted(
        p for p in CUSTOM_SLIDE_DIR.iterdir()
        if p.is_file() and _extension_valida(p.name, EXTENSIONES_IMAGEN_VALIDAS)
    )
    return candidatas[0] if candidatas else None


def _buscar_audio_galeria(nombre_pedido):
    # El valor viaja del frontend como texto suelto en el form -- se limpia
    # con Path(...).name para tirar cualquier componente de carpeta antes
    # de resolver contra AUDIO_DIR (evita un path traversal tipo "../../x").
    nombre_limpio = Path(nombre_pedido).name
    candidata = AUDIO_DIR / nombre_limpio
    if not candidata.is_file() or not _extension_valida(nombre_limpio, EXTENSIONES_AUDIO_VALIDAS):
        return None
    return candidata


def _buscar_video_galeria(nombre_pedido):
    # Misma lógica que _buscar_audio_galeria -- un slide "de galería" (ver
    # slides_tipo/slides_galeria_nombres en /generar) resuelve su ruta acá
    # en vez de venir de un upload.
    nombre_limpio = Path(nombre_pedido).name
    candidata = VIDEOS_DIR / nombre_limpio
    if not candidata.is_file() or not _extension_valida(nombre_limpio, EXTENSIONES_VIDEO_VALIDAS):
        return None
    return candidata


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/css/<path:nombre>")
def css(nombre):
    return send_from_directory(STATIC_DIR / "css", nombre)


@app.route("/js/<path:nombre>")
def js(nombre):
    return send_from_directory(STATIC_DIR / "js", nombre)


@app.route("/icon.svg")
def icon():
    return send_from_directory(STATIC_DIR, "icon.svg")


@app.route("/i18n/<idioma>")
def i18n(idioma):
    if idioma not in IDIOMAS_VALIDOS:
        return jsonify({"error": True, "mensaje": f"Idioma no soportado: {idioma!r}"}), 404
    return send_from_directory(STATIC_DIR / "i18n", f"{idioma}.json")


@app.route("/config", methods=["GET"])
def obtener_config():
    return jsonify(CONFIG)


@app.route("/config", methods=["POST"])
def actualizar_config():
    # Un solo endpoint para los tres campos -- el frontend manda solo lo
    # que cambió (ver guardarConfig() en app.js), así que cada uno se
    # valida solo si vino en el body.
    cambios = request.get_json(silent=True) or {}

    if "puerto" in cambios:
        try:
            puerto = int(cambios["puerto"])
        except (TypeError, ValueError):
            return jsonify({"error": True, "mensaje": "El puerto tiene que ser un número."}), 400
        if not (1 <= puerto <= 65535):
            return jsonify({"error": True, "mensaje": "El puerto tiene que estar entre 1 y 65535."}), 400
        CONFIG["puerto"] = puerto

    if "idioma" in cambios:
        if cambios["idioma"] not in IDIOMAS_VALIDOS:
            return jsonify({"error": True, "mensaje": f"Idioma no soportado: {cambios['idioma']!r}"}), 400
        CONFIG["idioma"] = cambios["idioma"]

    if "tema" in cambios:
        if cambios["tema"] not in TEMAS_VALIDOS:
            return jsonify({"error": True, "mensaje": f"Tema no soportado: {cambios['tema']!r}"}), 400
        CONFIG["tema"] = cambios["tema"]

    _guardar_config(CONFIG)
    return jsonify(CONFIG)


@app.route("/output/<path:nombre>")
def output(nombre):
    return send_from_directory(OUTPUT_DIR, nombre)


@app.route("/audio")
def listar_audio():
    # Galería reutilizable de audios (música, efectos, lo que sea) --
    # vive en audio/ junto al proyecto, el usuario la va llenando a mano
    # (mismo patrón que default_ending/ para la imagen de cierre fija).
    archivos = sorted(
        p.name for p in AUDIO_DIR.iterdir()
        if p.is_file() and _extension_valida(p.name, EXTENSIONES_AUDIO_VALIDAS)
    )
    return jsonify({"error": False, "archivos": archivos})


@app.route("/audio/<path:nombre>")
def audio(nombre):
    # Sirve un archivo de la galería para la escucha previa (<audio>) del
    # frontend -- la generación en sí no pasa por HTTP, lee directo del
    # disco (ver _buscar_audio_galeria).
    return send_from_directory(AUDIO_DIR, nombre)


@app.route("/videos")
def listar_videos():
    # Galería reutilizable de videos -- vive en videos/ junto al proyecto,
    # el usuario la va llenando a mano (mismo patrón que audio/ y
    # default_ending/). El modal "Agregar video de galería" del frontend
    # lista esto y agrega un slide "de galería" (sin File real) por cada
    # video elegido.
    archivos = sorted(
        p.name for p in VIDEOS_DIR.iterdir()
        if p.is_file() and _extension_valida(p.name, EXTENSIONES_VIDEO_VALIDAS)
    )
    return jsonify({"error": False, "archivos": archivos})


@app.route("/videos/<path:nombre>")
def videos(nombre):
    # Sirve un archivo de la galería para la vista previa (<video> con
    # controles, incluye audio si lo tiene) del modal de selección -- la
    # generación en sí no pasa por HTTP, lee directo del disco (ver
    # _buscar_video_galeria).
    return send_from_directory(VIDEOS_DIR, nombre)


@app.route("/custom-slide/fondo")
def custom_slide_fondo():
    # Sirve el fondo fijo para que el canvas del modal "Agregar slide
    # personalizado" lo cargue como <img> y dibuje el texto encima -- la
    # composición final (fondo + texto) la arma el frontend y la manda a
    # /generar como un slide de imagen común (tipo "archivo"), nunca pasa
    # por acá de nuevo.
    ruta = _buscar_fondo_custom_slide()
    if ruta is None:
        return jsonify({
            "error": True,
            "mensaje": "No hay ninguna imagen en la carpeta custom_slide/. Poné un archivo ahí.",
        }), 404
    return send_from_directory(CUSTOM_SLIDE_DIR, ruta.name)


@app.route("/limpiar", methods=["POST"])
def limpiar():
    # "Clear All": borra los videos generados en output/ y las carpetas de
    # uploads/ que hayan quedado sueltas (jobs viejos que terminaron en
    # error, o que se cortó el proceso antes de que el finally de
    # _ejecutar_ffmpeg_en_segundo_plano las borrara). A proposito NO toca
    # audio/, videos/, default_ending/ ni custom_slide/ -- esas son
    # galerías reutilizables que el usuario va llenando a mano, no basura.
    videos_borrados = 0
    for p in OUTPUT_DIR.iterdir():
        if p.name == ".gitkeep" or not p.is_file():
            continue
        p.unlink()
        videos_borrados += 1

    # No borrar la carpeta de un job que todavía está procesando -- un
    # render en curso tiene su job_dir vivo bajo uploads/<job_id>/ hasta
    # que termina (ver _ejecutar_ffmpeg_en_segundo_plano).
    with JOBS_LOCK:
        jobs_en_curso = {job_id for job_id, job in JOBS.items() if job["estado"] == "procesando"}

    temporales_borrados = 0
    for p in UPLOADS_DIR.iterdir():
        if p.name == ".gitkeep" or not p.is_dir() or p.name in jobs_en_curso:
            continue
        shutil.rmtree(p, ignore_errors=True)
        temporales_borrados += 1

    return jsonify({
        "error": False,
        "videos_borrados": videos_borrados,
        "temporales_borrados": temporales_borrados,
    })


def _duracion_real_video(ruta):
    """Duración real en segundos de un archivo de video vía ffprobe, o
    None si no se pudo leer (archivo corrupto, ffprobe no está en el
    PATH, timeout, etc.) -- el caller decide el fallback en cada caso.
    """
    try:
        resultado = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(ruta)],
            capture_output=True, text=True, timeout=15,
        )
        return float(resultado.stdout.strip())
    except (subprocess.TimeoutExpired, FileNotFoundError, ValueError):
        return None


@app.route("/duracion-video", methods=["POST"])
def duracion_video():
    # Detecta la duración real de un video (recién subido o de la galería)
    # vía ffprobe, para precargar el campo "duración" del slide en vez de
    # dejarlo en el default de 3s -- así no se termina recortando el clip
    # sin querer con "-t" en /generar (ver armado de args más abajo).
    archivo = request.files.get("video")
    galeria_nombre = request.form.get("galeria", "").strip()

    ruta = None
    temporal = None
    if archivo:
        temporal = UPLOADS_DIR / f"_duracion_{uuid.uuid4()}{Path(archivo.filename).suffix.lower()}"
        archivo.save(temporal)
        ruta = temporal
    elif galeria_nombre:
        ruta = _buscar_video_galeria(galeria_nombre)

    if ruta is None:
        return jsonify({"error": True, "mensaje": "No se encontró el video."}), 400

    try:
        duracion = _duracion_real_video(ruta)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)

    if duracion is None:
        return jsonify({"error": True, "mensaje": "No se pudo leer la duración del video."}), 400
    return jsonify({"error": False, "duracion": round(duracion, 1)})


def _ejecutar_ffmpeg_en_segundo_plano(job_id, args, job_dir, ruta_salida_temporal, nombre_salida, duracion_total):
    job = JOBS[job_id]
    try:
        proceso = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        with JOBS_LOCK:
            if job["estado"] == "cancelado":
                # Se pidió cancelar en la ventana entre crear el job y que
                # este hilo llegue a arrancar el proceso -- lo matamos ya.
                proceso.kill()
            else:
                job["proceso"] = proceso

        try:
            _, stderr = proceso.communicate(timeout=1800)
        except subprocess.TimeoutExpired:
            proceso.kill()
            proceso.communicate()
            with JOBS_LOCK:
                if job["estado"] == "procesando":
                    job["estado"] = "error"
                    job["mensaje"] = "FFmpeg tardó demasiado y se canceló (timeout de 30 minutos)."
            return

        with JOBS_LOCK:
            if job["estado"] == "cancelado":
                return  # ya resuelto por /cancelar -- la limpieza queda en el finally
            if proceso.returncode != 0:
                detalle = "\n".join(stderr.strip().splitlines()[-40:])
                job["estado"] = "error"
                job["mensaje"] = "FFmpeg falló generando el video."
                job["detalle"] = detalle
                return
            shutil.move(str(ruta_salida_temporal), str(OUTPUT_DIR / nombre_salida))
            job["estado"] = "listo"
            job["archivo"] = nombre_salida
            job["duracion"] = round(duracion_total, 2)
    except FileNotFoundError:
        with JOBS_LOCK:
            job["estado"] = "error"
            job["mensaje"] = "No se encontró ffmpeg en el PATH. Verificá la instalación."
    except Exception as exc:
        with JOBS_LOCK:
            job["estado"] = "error"
            job["mensaje"] = f"Error inesperado ejecutando FFmpeg: {exc}"
    finally:
        with JOBS_LOCK:
            estado_final = job["estado"]
        if estado_final in ("listo", "cancelado"):
            # Si quedó "error" se deja job_dir intacto a propósito (filtro.txt
            # + el comando, para debug manual) -- en "listo" ya se movió el
            # resultado a output/ y en "cancelado" no sirve nada del parcial.
            try:
                shutil.rmtree(job_dir)
            except OSError as exc:
                # No es fatal (ver aviso original): puede pasar por un lock
                # transitorio de Windows (Defender/indexado) justo despues
                # de mover/borrar archivos muy rapido.
                print(f"Aviso: no se pudo borrar {job_dir}: {exc}")


@app.route("/generar", methods=["POST"])
def generar():
    archivos_slides = request.files.getlist("slides")
    # Un slide puede venir subido a mano ("archivo", en archivos_slides,
    # misma posición relativa) o elegido de videos/ ("galeria", el nombre
    # viaja en slides_galeria_nombres en vez de un File real) -- esta lista
    # marca cuál es cuál, en el mismo orden que duraciones/transiciones.
    slides_tipo_crudos = request.form.getlist("slides_tipo")
    slides_galeria_nombres = request.form.getlist("slides_galeria_nombres")
    duraciones_crudas = request.form.getlist("duraciones")
    transiciones_crudas = request.form.getlist("transiciones")
    audio_original_crudos = request.form.getlist("audio_original")
    sin_zoom_crudos = request.form.getlist("sin_zoom")
    velocidades_crudas = request.form.getlist("velocidades")
    zoom_nivel_crudos = request.form.getlist("zoom_nivel")
    inicios_crudos = request.form.getlist("inicios")
    archivo_cierre = request.files.get("cierre")
    archivo_musica = request.files.get("musica")
    musica_galeria_nombre = request.form.get("musica_galeria", "").strip()
    calidad = request.form.get("calidad", CALIDAD_DEFAULT)
    cierre_fijo = request.form.get("cierre_fijo") == "1"
    musica_offset_crudo = request.form.get("musica_offset", "0")
    musica_volumen_crudos = request.form.getlist("musica_volumen_original")

    ruta_musica_galeria = None
    if musica_galeria_nombre and not archivo_musica:
        # Un archivo recien subido (archivo_musica) tiene prioridad si por
        # algun motivo llegaran los dos -- igual que cierre_fijo vs. cierre.
        ruta_musica_galeria = _buscar_audio_galeria(musica_galeria_nombre)
        if ruta_musica_galeria is None:
            return jsonify({
                "error": True,
                "mensaje": f"No se encontró el audio de la galería: {musica_galeria_nombre!r}",
            }), 400

    if calidad not in CALIDADES:
        return jsonify({"error": True, "mensaje": f"Calidad no soportada: {calidad!r}"}), 400

    try:
        musica_offset = float(musica_offset_crudo)
    except ValueError:
        return jsonify({"error": True, "mensaje": f"Inicio de música inválido: {musica_offset_crudo!r}."}), 400
    if musica_offset < 0:
        return jsonify({"error": True, "mensaje": "El inicio de la música no puede ser negativo."}), 400

    ruta_cierre_fija = None
    if cierre_fijo:
        # El switch tiene prioridad -- si por algun motivo tambien llego un
        # archivo subido a mano, se ignora para no generar ambiguedad.
        archivo_cierre = None
        ruta_cierre_fija = _buscar_imagen_cierre_fija()
        if ruta_cierre_fija is None:
            return jsonify({
                "error": True,
                "mensaje": "No hay ninguna imagen en la carpeta default_ending/. Poné un archivo ahí o desactivá el switch.",
            }), 400

    if not slides_tipo_crudos:
        # Compatibilidad con un form que no manda slides_tipo -- todos los
        # slides son del tipo "archivo" de toda la vida.
        slides_tipo_crudos = ["archivo"] * len(duraciones_crudas)

    if not sin_zoom_crudos:
        # Compatibilidad con un form viejo que no manda sin_zoom -- el Ken
        # Burns queda prendido como siempre (comportamiento previo).
        sin_zoom_crudos = ["0"] * len(duraciones_crudas)

    if not velocidades_crudas:
        # Compatibilidad con un form viejo que no manda velocidades -- todos
        # los clips quedan a velocidad normal (comportamiento previo).
        velocidades_crudas = [str(VELOCIDAD_DEFAULT)] * len(duraciones_crudas)

    if not zoom_nivel_crudos:
        # Compatibilidad con un form viejo que no manda zoom_nivel -- todos
        # los slides quedan con el "fit" de siempre (comportamiento previo).
        zoom_nivel_crudos = [ZOOM_NIVEL_DEFAULT] * len(duraciones_crudas)

    if not inicios_crudos:
        # Compatibilidad con un form viejo que no manda inicios -- todos los
        # videos arrancan desde el principio del clip (comportamiento previo).
        inicios_crudos = ["0"] * len(duraciones_crudas)

    if not duraciones_crudas:
        return jsonify({"error": True, "mensaje": "Subí al menos un slide."}), 400
    if len(slides_tipo_crudos) != len(duraciones_crudas):
        return jsonify({"error": True, "mensaje": "La cantidad de slides y de duraciones no coincide."}), 400
    if len(slides_tipo_crudos) != len(transiciones_crudas):
        return jsonify({"error": True, "mensaje": "La cantidad de slides y de transiciones no coincide."}), 400
    if len(slides_tipo_crudos) != len(audio_original_crudos):
        return jsonify({"error": True, "mensaje": "La cantidad de slides y de audio_original no coincide."}), 400
    if len(slides_tipo_crudos) != len(sin_zoom_crudos):
        return jsonify({"error": True, "mensaje": "La cantidad de slides y de sin_zoom no coincide."}), 400
    if len(slides_tipo_crudos) != len(velocidades_crudas):
        return jsonify({"error": True, "mensaje": "La cantidad de slides y de velocidades no coincide."}), 400
    if len(slides_tipo_crudos) != len(zoom_nivel_crudos):
        return jsonify({"error": True, "mensaje": "La cantidad de slides y de zoom_nivel no coincide."}), 400
    if len(slides_tipo_crudos) != len(inicios_crudos):
        return jsonify({"error": True, "mensaje": "La cantidad de slides y de inicios no coincide."}), 400
    if musica_volumen_crudos and len(musica_volumen_crudos) != len(slides_tipo_crudos):
        return jsonify({"error": True, "mensaje": "La cantidad de slides y de musica_volumen_original no coincide."}), 400
    for tipo in slides_tipo_crudos:
        if tipo not in ("archivo", "galeria"):
            return jsonify({"error": True, "mensaje": f"Tipo de slide no soportado: {tipo!r}"}), 400
    if slides_tipo_crudos.count("archivo") != len(archivos_slides):
        return jsonify({"error": True, "mensaje": "La cantidad de slides subidos no coincide con lo esperado."}), 400
    if slides_tipo_crudos.count("galeria") != len(slides_galeria_nombres):
        return jsonify({"error": True, "mensaje": "La cantidad de slides de galería no coincide con lo esperado."}), 400

    rutas_galeria_resueltas = []
    for nombre in slides_galeria_nombres:
        ruta_galeria = _buscar_video_galeria(nombre)
        if ruta_galeria is None:
            return jsonify({
                "error": True,
                "mensaje": f"No se encontró el video de la galería: {nombre!r}",
            }), 400
        rutas_galeria_resueltas.append(ruta_galeria)

    musicas_volumen = []
    for valor in (musica_volumen_crudos or ["0"] * len(slides_tipo_crudos)):
        try:
            porcentaje = float(valor)
        except ValueError:
            return jsonify({"error": True, "mensaje": f"Volumen de música inválido: {valor!r}."}), 400
        if not (0 <= porcentaje <= 100):
            return jsonify({"error": True, "mensaje": f"El volumen de música {porcentaje} debe estar entre 0 y 100."}), 400
        musicas_volumen.append(porcentaje / 100)

    duraciones = []
    for valor in duraciones_crudas:
        try:
            duracion = float(valor)
        except ValueError:
            return jsonify({"error": True, "mensaje": f"Duración inválida: {valor!r}."}), 400
        if not (DURACION_MINIMA <= duracion <= DURACION_MAXIMA):
            return jsonify({"error": True, "mensaje": f"La duración {duracion}s está fuera de rango ({DURACION_MINIMA}-{DURACION_MAXIMA}s)."}), 400
        duraciones.append(duracion)

    # Mismo criterio que las transiciones: valor va embebido en un f-string
    # de "-filter_complex" (setpts=PTS/{velocidad}), así que se valida
    # contra una lista blanca antes de usarlo.
    velocidades = []
    for valor in velocidades_crudas:
        try:
            velocidad = float(valor)
        except ValueError:
            return jsonify({"error": True, "mensaje": f"Velocidad inválida: {valor!r}."}), 400
        if velocidad not in VELOCIDADES_VALIDAS:
            return jsonify({"error": True, "mensaje": f"Velocidad no soportada: {velocidad!r}"}), 400
        velocidades.append(velocidad)

    # Offset (en segundos) de donde arranca el recorte dentro del clip
    # original -- lo elige el usuario con el timeline visual del modal
    # "Edit Video" (ver abrirModalEditarVideo en app.js). Solo tiene
    # sentido en un video real, pero igual viaja para todos los slides
    # (mismo patrón que "velocidades"/"zoom_nivel") para no tener que
    # mandar listas de distinto largo.
    inicios = []
    for valor in inicios_crudos:
        try:
            inicio = float(valor)
        except ValueError:
            return jsonify({"error": True, "mensaje": f"Inicio de recorte inválido: {valor!r}."}), 400
        if inicio < 0:
            return jsonify({"error": True, "mensaje": "El inicio de recorte no puede ser negativo."}), 400
        inicios.append(inicio)

    # Validar contra la lista blanca de ffmpeg_builder -- el valor viaja
    # directo a un argumento de "-filter_complex" (sin shell de por
    # medio, pero igual embebido en un f-string), asi que un valor
    # arbitrario no filtrado podria romper o manipular el filtergraph.
    for valor in transiciones_crudas:
        if valor not in TRANSICIONES_VALIDAS:
            return jsonify({"error": True, "mensaje": f"Transición no soportada: {valor!r}"}), 400

    # Mismo criterio: viaja directo a un argumento de "-filter_complex".
    for valor in zoom_nivel_crudos:
        if valor not in ZOOM_NIVELES_VALIDOS:
            return jsonify({"error": True, "mensaje": f"Nivel de zoom no soportado: {valor!r}"}), 400

    for archivo in archivos_slides:
        if not _extension_valida(archivo.filename, EXTENSIONES_SLIDE_VALIDAS):
            return jsonify({"error": True, "mensaje": f"Extensión no soportada para un slide: {archivo.filename}"}), 400
    if archivo_cierre and not _extension_valida(archivo_cierre.filename, EXTENSIONES_IMAGEN_VALIDAS):
        return jsonify({"error": True, "mensaje": f"Extensión de imagen no soportada para el cierre: {archivo_cierre.filename}"}), 400
    if archivo_musica and not _extension_valida(archivo_musica.filename, EXTENSIONES_AUDIO_VALIDAS):
        return jsonify({"error": True, "mensaje": f"Extensión de audio no soportada: {archivo_musica.filename}"}), 400

    job_id = str(uuid.uuid4())
    job_dir = UPLOADS_DIR / job_id
    job_dir.mkdir()

    rutas_slides = []
    iter_archivos_slides = iter(archivos_slides)
    iter_rutas_galeria = iter(rutas_galeria_resueltas)
    for i, tipo in enumerate(slides_tipo_crudos):
        if tipo == "galeria":
            # Ya es un archivo estable en disco (videos/), igual que la
            # imagen de cierre fija o el audio de galería -- no hace falta
            # copiarlo al job_dir.
            rutas_slides.append(next(iter_rutas_galeria))
            continue
        archivo = next(iter_archivos_slides)
        ruta = job_dir / f"slide_{i:02d}{Path(archivo.filename).suffix.lower()}"
        archivo.save(ruta)
        rutas_slides.append(ruta)

    ruta_cierre = None
    if ruta_cierre_fija is not None:
        # Ya es un archivo estable en disco (default_ending/), no hace
        # falta copiarlo al job_dir -- ffmpeg lo puede leer directo de ahi.
        ruta_cierre = ruta_cierre_fija
    elif archivo_cierre:
        ruta_cierre = job_dir / f"cierre{Path(archivo_cierre.filename).suffix.lower()}"
        archivo_cierre.save(ruta_cierre)

    ruta_musica = None
    if archivo_musica:
        ruta_musica = job_dir / f"musica{Path(archivo_musica.filename).suffix.lower()}"
        archivo_musica.save(ruta_musica)
    elif ruta_musica_galeria is not None:
        # Ya es un archivo estable en disco (audio/), igual que la imagen
        # de cierre fija -- no hace falta copiarlo al job_dir.
        ruta_musica = ruta_musica_galeria

    hay_cierre = ruta_cierre is not None
    hay_musica = ruta_musica is not None

    # Cuanto "-t" pedirle a cada video de entrada, y si hace falta
    # "-stream_loop" para cubrirlo -- se decide ACA (antes de armar el
    # filtro). A velocidad 1.0 Y sin recorte (inicio == 0, el video nunca
    # pasó por el modal "Edit Video") se mantiene el comportamiento
    # historico (loopear para estirar un clip mas corto que la duracion
    # asignada). En cualquier otro caso (velocidad > 1.0, o el usuario
    # recortó un tramo puntual con el timeline visual) no se loopea --
    # evita el bug ya resuelto ("el clip se repetia completo dos veces en
    # 2x") y, para un recorte, loopear no tendria sentido: si volviera a
    # arrancar desde "inicio" en vez de seguir avanzando, se veria como un
    # salto raro hacia atras en medio del tramo elegido a mano. Tampoco
    # hace falta decidir acá si el clip real alcanza o no -- ffmpeg_builder.py
    # siempre congela el ultimo cuadro como margen y recorta a la duracion
    # exacta de la slide, pase lo que pase con el metraje real. Antes esa
    # decision se tomaba con la duracion que reporta ffprobe
    # (_duracion_real_video), pero un bug real (2026-12-22) mostro que en
    # una grabacion de pantalla de celular esa duracion de metadata puede
    # no coincidir con la cantidad real de cuadros decodificables: cuando
    # decia "alcanza" sin alcanzar de verdad, no se aplicaba ningun freeze
    # de respaldo y el video final cortaba a mitad de los slides siguientes.
    raws_a_pedir = []
    loops_necesarios = []
    for ruta, duracion, velocidad, inicio in zip(rutas_slides, duraciones, velocidades, inicios):
        if not _es_video(ruta.name):
            raws_a_pedir.append(None)
            loops_necesarios.append(False)
            continue
        if velocidad == 1.0 and inicio == 0:
            raws_a_pedir.append(duracion)
            loops_necesarios.append(True)
        else:
            raws_a_pedir.append(duracion * velocidad)
            loops_necesarios.append(False)

    slides_para_filtro = [
        {
            "duracion": duracion,
            "transicion": transicion,
            # Solo tiene efecto en un slide que sea video de verdad -- un
            # valor "1" en una imagen se ignora (no tiene audio para mapear).
            "audio_original": audio_original == "1" and _es_video(ruta.name),
            "es_video": _es_video(ruta.name),
            "musica_volumen_original": volumen,
            "sin_zoom": sin_zoom == "1",
            # Solo tiene sentido en un video real -- en una imagen se ignora
            # (no hay fuente cruda que acelerar, su duración ya es exacta).
            "velocidad": velocidad if _es_video(ruta.name) else VELOCIDAD_DEFAULT,
            "nivel_zoom": zoom_nivel,
        }
        for duracion, transicion, audio_original, volumen, ruta, sin_zoom, velocidad, zoom_nivel in zip(
            duraciones, transiciones_crudas, audio_original_crudos, musicas_volumen, rutas_slides, sin_zoom_crudos,
            velocidades, zoom_nivel_crudos,
        )
    ]
    filtro, duracion_total = construir_filtro(slides_para_filtro, hay_cierre, hay_musica, musica_offset)

    ruta_filtro = job_dir / "filtro.txt"
    ruta_filtro.write_text(filtro, encoding="utf-8")

    args = ["ffmpeg", "-y", "-hide_banner"]
    for ruta, raw_a_pedir, hace_falta_loop, inicio in zip(rutas_slides, raws_a_pedir, loops_necesarios, inicios):
        if _es_video(ruta.name):
            # El audio propio del clip nunca se mapea mas abajo, asi que
            # queda mudo en el resultado final sin hacer nada extra.
            # "-ss" ANTES del "-i" (seek rápido, decodifica desde ahí en
            # vez de leer todo el archivo y descartar el principio) -- en
            # el caso con loop siempre es 0.0 (ver el criterio de arriba),
            # así que no cambia nada del comportamiento histórico.
            if hace_falta_loop:
                args += ["-stream_loop", "-1", "-ss", str(inicio), "-t", str(raw_a_pedir), "-i", str(ruta)]
            else:
                args += ["-ss", str(inicio), "-t", str(raw_a_pedir), "-i", str(ruta)]
        else:
            # Sin "-t" acá a propósito: es un loop infinito de una sola
            # imagen -- el "trim" dentro del filtro (ver ffmpeg_builder.py)
            # es lo que corta cada slide a su duración exacta, necesario
            # para que zoompan pueda armar su propio ciclo de zoom en vez
            # de reiniciarlo en cada cuadro duplicado.
            args += ["-loop", "1", "-framerate", "30", "-i", str(ruta)]
    if hay_cierre:
        args += ["-loop", "1", "-framerate", "30", "-i", str(ruta_cierre)]
    if hay_musica:
        args += ["-stream_loop", "-1", "-i", str(ruta_musica)]
    ajustes_calidad = CALIDADES[calidad]
    args += [
        # Este build de FFmpeg no soporta "-filter_complex_script" (no
        # aparece en "ffmpeg -h full"), así que el filtro se pasa inline
        # como un solo argumento de la lista -- al no usar shell=True no
        # hay problema de escaping/longitud. filtro.txt queda igual en
        # job_dir solo como copia legible para debug manual.
        "-filter_complex", filtro,
        "-map", "[vout]", "-map", "[aout]",
        "-r", "30", "-pix_fmt", "yuv420p",
        "-c:v", "libx264", "-preset", ajustes_calidad["preset"], "-crf", ajustes_calidad["crf"],
        "-c:a", "aac", "-b:a", ajustes_calidad["audio_bitrate"], "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
    ]

    nombre_salida = f"story_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
    ruta_salida_temporal = job_dir / nombre_salida
    args.append(str(ruta_salida_temporal))

    with JOBS_LOCK:
        JOBS[job_id] = {"estado": "procesando", "inicio": time.monotonic(), "proceso": None}

    hilo = threading.Thread(
        target=_ejecutar_ffmpeg_en_segundo_plano,
        args=(job_id, args, job_dir, ruta_salida_temporal, nombre_salida, duracion_total),
        daemon=True,
    )
    hilo.start()

    return jsonify({"error": False, "job": job_id})


@app.route("/estado/<job_id>")
def estado(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            return jsonify({"error": True, "mensaje": "Job no encontrado."}), 404
        respuesta = {
            "error": False,
            "estado": job["estado"],
            "transcurrido": round(time.monotonic() - job["inicio"], 1),
        }
        if job["estado"] == "listo":
            respuesta["archivo"] = job["archivo"]
            respuesta["duracion"] = job["duracion"]
        elif job["estado"] == "error":
            respuesta["mensaje"] = job.get("mensaje", "Error desconocido.")
            respuesta["detalle"] = job.get("detalle", "")
    return jsonify(respuesta)


@app.route("/cancelar/<job_id>", methods=["POST"])
def cancelar(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            return jsonify({"error": True, "mensaje": "Job no encontrado."}), 404
        if job["estado"] != "procesando":
            # Ya terminó (listo/error) o ya se había cancelado -- no hay
            # nada que hacer, pero no es un error para el frontend.
            return jsonify({"error": False})
        job["estado"] = "cancelado"
        proceso = job.get("proceso")
    if proceso is not None:
        proceso.kill()
    return jsonify({"error": False})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=CONFIG["puerto"], threaded=True)
