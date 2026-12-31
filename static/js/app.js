let slides = [];
let cierreFile = null;
let musicaFile = null;
let musicaGaleriaNombre = null;
let musicaOffsetSeg = 0;
const seleccionados = new Set();

// Un solo <audio> compartido para la escucha previa de la galería -- no
// tiene nada que ver con el audio final del video generado.
const previewAudio = new Audio();
let previewNombreActual = null;

const listaSlides = document.getElementById("lista-slides");
const estadoVacio = document.getElementById("estado-vacio");
const inputSlide = document.getElementById("input-slide");
const inputCierre = document.getElementById("input-cierre");
const inputMusica = document.getElementById("input-musica");
const musicaInfo = document.getElementById("musica-info");
const musicaOpciones = document.getElementById("musica-opciones");
const inputMusicaOffset = document.getElementById("input-musica-offset");
const btnAbrirGaleria = document.getElementById("btn-abrir-galeria");
const galeriaAudioEl = document.getElementById("galeria-audio");
const btnQuitarMusica = document.getElementById("btn-quitar-musica");
const modalGaleriaAudio = document.getElementById("modal-galeria-audio");
const btnCerrarGaleriaAudio = document.getElementById("btn-cerrar-galeria-audio");
const btnAgregarVideoGaleria = document.getElementById("btn-agregar-video-galeria");
const modalGaleriaVideo = document.getElementById("modal-galeria-video");
const btnCerrarGaleriaVideo = document.getElementById("btn-cerrar-galeria-video");
const galeriaVideoEl = document.getElementById("galeria-video");
const btnGenerar = document.getElementById("btn-generar");
const btnCancelarGeneracion = document.getElementById("btn-cancelar-generacion");
const estadoEl = document.getElementById("estado");
const estadoTextoEl = document.getElementById("estado-texto");
const resultadoEl = document.getElementById("resultado");
const duracionEstimadaEl = document.getElementById("duracion-estimada");
const barraSeleccion = document.getElementById("barra-seleccion");
const seleccionContador = document.getElementById("seleccion-contador");
const btnMoverArribaSel = document.getElementById("btn-mover-arriba-sel");
const btnMoverAbajoSel = document.getElementById("btn-mover-abajo-sel");
const btnCancelarSeleccion = document.getElementById("btn-cancelar-seleccion");
const selectCalidad = document.getElementById("select-calidad");
const checkCierreFijo = document.getElementById("check-cierre-fijo");
const btnAgregarCierre = document.getElementById("btn-agregar-cierre");

// --- "Agregar slide personalizado": fondo fijo de custom_slide/ + texto
// por línea dibujado encima con canvas (ver dibujarCanvasCustomSlide
// más abajo) -- el resultado se manda a /generar como un slide de imagen
// común (slide.file), no hace falta ningún endpoint nuevo para eso. ---
const btnAgregarSlideCustom = document.getElementById("btn-agregar-slide-custom");
const modalSlideCustom = document.getElementById("modal-slide-custom");
const btnCerrarSlideCustom = document.getElementById("btn-cerrar-slide-custom");
const customSlideErrorEl = document.getElementById("custom-slide-error");
const canvasSlideCustom = document.getElementById("canvas-slide-custom");
const ctxSlideCustom = canvasSlideCustom.getContext("2d");
const lineasSlideCustomEl = document.getElementById("lineas-slide-custom");
const btnAgregarLineaCustom = document.getElementById("btn-agregar-linea-custom");
const inputCustomSlideTamano = document.getElementById("input-custom-slide-tamano");
const inputCustomSlidePosicion = document.getElementById("input-custom-slide-posicion");
const btnConfirmarSlideCustom = document.getElementById("btn-confirmar-slide-custom");

const btnLimpiarTodo = document.getElementById("btn-limpiar-todo");
const limpiarMensajeEl = document.getElementById("limpiar-mensaje");

// --- "Edit Video": timeline visual para elegir el tramo (inicio/fin) de
// un video ya agregado -- ver abrirModalEditarVideo más abajo. ---
const modalEditarVideo = document.getElementById("modal-editar-video");
const btnCerrarEditarVideo = document.getElementById("btn-cerrar-editar-video");
const videoEditarVideo = document.getElementById("video-editar-video");
const pistaEditarVideo = document.getElementById("pista-editar-video");
const rangoEditarVideo = document.getElementById("rango-editar-video");
const manijaInicioEditarVideo = document.getElementById("manija-inicio-editar-video");
const manijaFinEditarVideo = document.getElementById("manija-fin-editar-video");
const lecturaInicioEditarVideo = document.getElementById("lectura-inicio-editar-video");
const lecturaFinEditarVideo = document.getElementById("lectura-fin-editar-video");
const lecturaDuracionEditarVideo = document.getElementById("lectura-duracion-editar-video");
const btnConfirmarEditarVideo = document.getElementById("btn-confirmar-editar-video");

const checkTema = document.getElementById("check-tema");
const btnIdioma = document.getElementById("btn-idioma");
const idiomaLista = document.getElementById("idioma-lista");
const idiomaBanderaActual = document.getElementById("idioma-bandera-actual");
const idiomaTextoActual = document.getElementById("idioma-texto-actual");
const btnOpciones = document.getElementById("btn-opciones");
const modalOpciones = document.getElementById("modal-opciones");
const btnCerrarOpciones = document.getElementById("btn-cerrar-opciones");
const inputPuerto = document.getElementById("input-puerto");
const btnGuardarOpciones = document.getElementById("btn-guardar-opciones");
const opcionesMensaje = document.getElementById("opciones-mensaje");

const ICONO_SUBIR = '<svg viewBox="0 0 24 24" fill="none"><path d="M12 19V5M5 12l7-7 7 7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const ICONO_BAJAR = '<svg viewBox="0 0 24 24" fill="none"><path d="M12 5v14M5 12l7 7 7-7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const ICONO_BORRAR = '<svg viewBox="0 0 24 24" fill="none"><path d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2m2 0-.7 12.1a2 2 0 0 1-2 1.9H9.7a2 2 0 0 1-2-1.9L7 7" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const ICONO_PLAY = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5-11-6.5z"/></svg>';
const ICONO_PAUSE = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5h3v13H8zM13 5.5h3v13h-3z"/></svg>';
const ICONO_EDITAR_VIDEO = '<svg viewBox="0 0 24 24" fill="none"><path d="M6 7a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM6 13a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM7.5 8.5 19 17M7.5 15.5 19 7" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';

// Mismas claves que TRANSICIONES_VALIDAS en ffmpeg_builder.py -- si se
// agrega una acá hay que agregarla (y validarla) también del lado del
// servidor, nunca confiar solo en este <select>. La "clave" es la del
// diccionario de traducciones (ver i18n/es.json y i18n/en.json), no el
// texto final -- eso lo resuelve t() al armar el <select> en render().
const TRANSICIONES = [
  { valor: "corte", clave: "transicion_corte" },
  { valor: "fade", clave: "transicion_fade" },
  { valor: "dissolve", clave: "transicion_dissolve" },
  { valor: "slideleft", clave: "transicion_slideleft" },
  { valor: "slideright", clave: "transicion_slideright" },
  { valor: "slideup", clave: "transicion_slideup" },
  { valor: "slidedown", clave: "transicion_slidedown" },
  { valor: "wipeleft", clave: "transicion_wipeleft" },
  { valor: "wiperight", clave: "transicion_wiperight" },
  { valor: "wipeup", clave: "transicion_wipeup" },
  { valor: "wipedown", clave: "transicion_wipedown" },
  { valor: "circleopen", clave: "transicion_circleopen" },
  { valor: "zoomin", clave: "transicion_zoomin" },
  { valor: "radial", clave: "transicion_radial" },
  { valor: "pixelize", clave: "transicion_pixelize" },
];
const TRANSICION_DEFAULT = "fade";

// Mismos valores que VELOCIDADES_VALIDAS en app.py (server) -- solo tiene
// efecto en slides de video (ver esVideoSlide mas abajo).
const VELOCIDADES = [1.0, 1.5, 1.75, 2.0];

// Mismas claves que ZOOM_NIVELES_VALIDOS en app.py (server) -- a diferencia
// de "velocidad", aplica a imagenes y videos por igual (ver render() mas
// abajo, no esta adentro del if esVideoSlide).
const ZOOM_NIVELES = [
  { valor: "none", clave: "zoom_nivel_none" },
  { valor: "1x", clave: "zoom_nivel_1x" },
  { valor: "2x", clave: "zoom_nivel_2x" },
  { valor: "3x", clave: "zoom_nivel_3x" },
];
const ZOOM_NIVEL_DEFAULT = "none";

// Mismas constantes que ffmpeg_builder.py -- se duplican acá solo para
// mostrar una duración ESTIMADA antes de generar (la real la devuelve el
// servidor al terminar). Si se cambia un valor allá, hay que repetirlo acá.
const DURACION_TRANSICION_ENTRE_SLIDES = 0.8;
const DURACION_TRANSICION_CORTE = 0.08;
const DURACION_CIERRE = 3.0;
const DURACION_TRANSICION_CIRCLEOPEN = 0.9;

// --- Idioma: diccionario cargado de /i18n/<idioma> (ver i18n/es.json y
// i18n/en.json) -- t() devuelve la clave tal cual si no está traducida,
// para que un faltante se note en la UI en vez de romper algo. ---
let I18N = {};
let idiomaActual = "es";

function t(clave, variables) {
  let texto = I18N[clave] ?? clave;
  if (variables) {
    for (const [k, v] of Object.entries(variables)) {
      texto = texto.replace(`{${k}}`, v);
    }
  }
  return texto;
}

function aplicarTraducciones() {
  document.documentElement.lang = idiomaActual;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    el.title = t(el.dataset.i18nTitle);
  });
}

async function cargarIdioma(idioma) {
  try {
    const resp = await fetch(`/i18n/${idioma}`);
    I18N = await resp.json();
  } catch (err) {
    I18N = {};
  }
  idiomaActual = idioma;
  aplicarTraducciones();
  render();
}

const IDIOMAS_VALIDOS = ["es", "en"];

function establecerIdiomaUI(idioma) {
  const li = idiomaLista.querySelector(`li[data-idioma="${idioma}"]`);
  if (li) {
    idiomaBanderaActual.innerHTML = li.querySelector(".bandera").innerHTML;
    idiomaTextoActual.textContent = li.querySelector(".idioma-nombre").textContent;
  }
  idiomaLista.querySelectorAll("li").forEach((el) => {
    el.classList.toggle("seleccionado", el.dataset.idioma === idioma);
  });
}

btnIdioma.addEventListener("click", () => {
  idiomaLista.hidden = !idiomaLista.hidden;
});

idiomaLista.querySelectorAll("li").forEach((li) => {
  li.addEventListener("click", async () => {
    const idioma = li.dataset.idioma;
    idiomaLista.hidden = true;
    establecerIdiomaUI(idioma);
    await cargarIdioma(idioma);
    guardarConfig({ idioma });
  });
});

document.addEventListener("click", (ev) => {
  if (!idiomaLista.hidden && !ev.target.closest(".idioma-selector")) {
    idiomaLista.hidden = true;
  }
});

// --- Tema claro/oscuro: aplicado como atributo en <html> -- todo el CSS
// está construido sobre variables de :root, así que no hace falta tocar
// nada más (ver :root[data-tema="claro"] en style.css). ---
function aplicarTema(tema) {
  const esClaro = tema === "claro";
  document.documentElement.dataset.tema = esClaro ? "claro" : "oscuro";
  checkTema.checked = !esClaro;
}

checkTema.addEventListener("change", () => {
  const nuevoTema = checkTema.checked ? "oscuro" : "claro";
  document.documentElement.dataset.tema = nuevoTema;
  guardarConfig({ tema: nuevoTema });
});

// --- Configuración persistida en config.json (servidor) -- puerto,
// idioma y tema se leen una vez al cargar la página y se van guardando
// de vuelta ahí a medida que el usuario los cambia. ---
async function guardarConfig(cambios) {
  try {
    await fetch("/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cambios),
    });
  } catch (err) {
    // Si el servidor no respondió, el cambio sigue aplicado en esta
    // pestaña -- simplemente no quedó guardado como default para la
    // próxima vez que se abra la app.
  }
}

async function iniciarConfig() {
  let config = { puerto: 5151, idioma: "es", tema: "oscuro" };
  try {
    const resp = await fetch("/config");
    const datos = await resp.json();
    if (!datos.error) config = datos;
  } catch (err) {
    // Sin respuesta del servidor -- se sigue con los defaults de arriba.
  }
  aplicarTema(config.tema);
  const idioma = IDIOMAS_VALIDOS.includes(config.idioma) ? config.idioma : "es";
  establecerIdiomaUI(idioma);
  if (inputPuerto) inputPuerto.value = config.puerto;
  await cargarIdioma(idioma);
}

btnOpciones.addEventListener("click", () => {
  opcionesMensaje.hidden = true;
  modalOpciones.hidden = false;
});

btnCerrarOpciones.addEventListener("click", () => {
  modalOpciones.hidden = true;
});

modalOpciones.addEventListener("click", (ev) => {
  if (ev.target === modalOpciones) modalOpciones.hidden = true;
});

btnGuardarOpciones.addEventListener("click", async () => {
  const puerto = parseInt(inputPuerto.value, 10);
  if (!Number.isInteger(puerto) || puerto < 1 || puerto > 65535) {
    opcionesMensaje.textContent = t("puerto_invalido");
    opcionesMensaje.hidden = false;
    return;
  }
  try {
    await fetch("/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ puerto }),
    });
    opcionesMensaje.textContent = t("puerto_guardado");
  } catch (err) {
    opcionesMensaje.textContent = t("error_guardando");
  }
  opcionesMensaje.hidden = false;
});

document.getElementById("btn-agregar-slide").addEventListener("click", () => inputSlide.click());
document.getElementById("btn-agregar-cierre").addEventListener("click", () => inputCierre.click());
document.getElementById("btn-agregar-musica").addEventListener("click", () => inputMusica.click());

inputSlide.addEventListener("change", () => {
  // Al elegir varios archivos de una, el orden que entrega el input no es
  // confiable (depende del SO/explorador) -- se ordenan por nombre
  // ("numeric" para que "2" quede antes que "10", no como texto plano).
  const archivos = [...inputSlide.files].sort((a, b) =>
    a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" })
  );
  for (const file of archivos) {
    const slide = {
      id: crypto.randomUUID(),
      file,
      duracion: 3,
      transicion: TRANSICION_DEFAULT,
      audioOriginal: false,
      musicaVolumenOriginal: 0,
      sinZoom: false,
    };
    slides.push(slide);
    if (esVideoFile(file)) precargarDuracionVideo(slide);
  }
  inputSlide.value = "";
  render();
});

inputCierre.addEventListener("change", () => {
  if (inputCierre.files.length > 0) {
    cierreFile = inputCierre.files[0];
  }
  inputCierre.value = "";
  render();
});

inputMusica.addEventListener("change", () => {
  if (inputMusica.files.length > 0) {
    musicaFile = inputMusica.files[0];
    // Subir un archivo nuevo reemplaza cualquier selección de la galería
    // -- son mutuamente excluyentes, mismo criterio que cierre/cierre_fijo.
    musicaGaleriaNombre = null;
  }
  inputMusica.value = "";
  render();
});

let galeriaAudioArchivos = null;

async function cargarGaleriaAudio() {
  galeriaAudioEl.innerHTML = `<li class="galeria-vacia">${t("cargando")}</li>`;
  try {
    const resp = await fetch("/audio");
    const datos = await resp.json();
    galeriaAudioArchivos = datos.error ? [] : datos.archivos;
  } catch (err) {
    galeriaAudioArchivos = [];
  }
  renderGaleriaAudio();
}

function detenerPreview() {
  previewAudio.pause();
  previewNombreActual = null;
}

function renderGaleriaAudio() {
  galeriaAudioEl.innerHTML = "";
  if (!galeriaAudioArchivos || galeriaAudioArchivos.length === 0) {
    galeriaAudioEl.innerHTML = `<li class="galeria-vacia">${t("galeria_audio_vacia")}</li>`;
    return;
  }
  galeriaAudioArchivos.forEach((nombre) => {
    const li = document.createElement("li");
    li.className = "galeria-item";
    if (nombre === musicaGaleriaNombre) li.classList.add("seleccionado");

    const reproducir = document.createElement("button");
    reproducir.type = "button";
    reproducir.className = "icono-btn reproducir";
    reproducir.title = t("escuchar");
    const sonando = previewNombreActual === nombre && !previewAudio.paused;
    reproducir.innerHTML = sonando ? ICONO_PAUSE : ICONO_PLAY;
    if (sonando) reproducir.classList.add("reproduciendo");
    reproducir.addEventListener("click", () => {
      if (previewNombreActual === nombre && !previewAudio.paused) {
        detenerPreview();
      } else {
        previewAudio.src = `/audio/${encodeURIComponent(nombre)}`;
        previewAudio.play();
        previewNombreActual = nombre;
      }
      renderGaleriaAudio();
    });
    li.appendChild(reproducir);

    const span = document.createElement("span");
    span.className = "nombre";
    span.textContent = nombre;
    li.appendChild(span);

    const usar = document.createElement("button");
    usar.type = "button";
    usar.className = "btn-texto";
    usar.textContent = nombre === musicaGaleriaNombre ? t("usando") : t("usar");
    usar.addEventListener("click", () => {
      musicaFile = null;
      musicaGaleriaNombre = nombre;
      detenerPreview();
      modalGaleriaAudio.hidden = true;
      render();
    });
    li.appendChild(usar);

    galeriaAudioEl.appendChild(li);
  });
}

previewAudio.addEventListener("ended", () => {
  previewNombreActual = null;
  renderGaleriaAudio();
});

btnAbrirGaleria.addEventListener("click", () => {
  modalGaleriaAudio.hidden = false;
  cargarGaleriaAudio();
});

btnCerrarGaleriaAudio.addEventListener("click", () => {
  modalGaleriaAudio.hidden = true;
  detenerPreview();
});

modalGaleriaAudio.addEventListener("click", (ev) => {
  if (ev.target === modalGaleriaAudio) {
    modalGaleriaAudio.hidden = true;
    detenerPreview();
  }
});

btnQuitarMusica.addEventListener("click", () => {
  musicaFile = null;
  musicaGaleriaNombre = null;
  detenerPreview();
  render();
});

let videoGaleriaArchivos = null;

async function cargarGaleriaVideo() {
  galeriaVideoEl.innerHTML = `<li class="galeria-vacia">${t("cargando")}</li>`;
  try {
    const resp = await fetch("/videos");
    const datos = await resp.json();
    videoGaleriaArchivos = datos.error ? [] : datos.archivos;
  } catch (err) {
    videoGaleriaArchivos = [];
  }
  renderGaleriaVideo();
}

function detenerPreviewsVideo() {
  galeriaVideoEl.querySelectorAll("video").forEach((v) => v.pause());
}

function renderGaleriaVideo() {
  galeriaVideoEl.innerHTML = "";
  if (!videoGaleriaArchivos || videoGaleriaArchivos.length === 0) {
    galeriaVideoEl.innerHTML = `<li class="galeria-vacia">${t("galeria_video_vacia")}</li>`;
    return;
  }
  videoGaleriaArchivos.forEach((nombre) => {
    const li = document.createElement("li");
    li.className = "galeria-item-video";

    const video = document.createElement("video");
    video.className = "galeria-video-preview";
    video.src = `/videos/${encodeURIComponent(nombre)}`;
    video.controls = true;
    video.preload = "metadata";
    video.playsInline = true;
    li.appendChild(video);

    const span = document.createElement("span");
    span.className = "nombre";
    span.textContent = nombre;
    li.appendChild(span);

    const usar = document.createElement("button");
    usar.type = "button";
    usar.className = "btn-texto";
    usar.textContent = t("usar");
    usar.addEventListener("click", () => {
      video.pause();
      const slide = {
        id: crypto.randomUUID(),
        file: null,
        galeriaNombre: nombre,
        esVideo: true,
        duracion: 3,
        transicion: TRANSICION_DEFAULT,
        audioOriginal: false,
        musicaVolumenOriginal: 0,
        sinZoom: false,
      };
      slides.push(slide);
      precargarDuracionVideo(slide);
      modalGaleriaVideo.hidden = true;
      detenerPreviewsVideo();
      render();
    });
    li.appendChild(usar);

    galeriaVideoEl.appendChild(li);
  });
}

btnAgregarVideoGaleria.addEventListener("click", () => {
  modalGaleriaVideo.hidden = false;
  cargarGaleriaVideo();
});

btnCerrarGaleriaVideo.addEventListener("click", () => {
  modalGaleriaVideo.hidden = true;
  detenerPreviewsVideo();
});

modalGaleriaVideo.addEventListener("click", (ev) => {
  if (ev.target === modalGaleriaVideo) {
    modalGaleriaVideo.hidden = true;
    detenerPreviewsVideo();
  }
});

inputMusicaOffset.addEventListener("input", () => {
  musicaOffsetSeg = Math.max(0, parseFloat(inputMusicaOffset.value) || 0);
});

checkCierreFijo.addEventListener("change", () => {
  btnAgregarCierre.disabled = checkCierreFijo.checked;
  if (checkCierreFijo.checked) {
    // El cierre fijo de carpeta reemplaza a cualquier foto subida a mano
    // -- si habia una, ya no se va a usar, mejor sacarla de la lista.
    cierreFile = null;
  }
  render();
});

function moverSlide(indice, delta) {
  const nuevo = indice + delta;
  if (nuevo < 0 || nuevo >= slides.length) return;
  [slides[indice], slides[nuevo]] = [slides[nuevo], slides[indice]];
  render();
}

function moverSeleccionados(delta) {
  if (seleccionados.size === 0) return;
  const indices = slides
    .map((s, i) => (seleccionados.has(s.id) ? i : -1))
    .filter((i) => i !== -1);

  if (delta < 0) {
    for (const i of indices) {
      if (i === 0 || seleccionados.has(slides[i - 1].id)) continue;
      [slides[i - 1], slides[i]] = [slides[i], slides[i - 1]];
    }
  } else {
    for (const i of [...indices].reverse()) {
      if (i === slides.length - 1 || seleccionados.has(slides[i + 1].id)) continue;
      [slides[i], slides[i + 1]] = [slides[i + 1], slides[i]];
    }
  }
  render();
}

function actualizarBarraSeleccion() {
  const n = seleccionados.size;
  barraSeleccion.hidden = n === 0;
  seleccionContador.textContent = n === 1 ? t("seleccionado_singular") : t("seleccionados_plural", { n });
}

function borrarSlide(id) {
  slides = slides.filter((s) => s.id !== id);
  seleccionados.delete(id);
  render();
}

function quitarCierre() {
  cierreFile = null;
  render();
}

function esVideoFile(file) {
  return file.type.startsWith("video/");
}

// Un slide "de galería" (video.esVideo, sin slide.file) no tiene un File
// real subido -- estas funciones cubren ambos casos para no repetir el
// chequeo "slide.file ? ... : ..." en cada lugar del render.
function esVideoSlide(slide) {
  return slide.file ? esVideoFile(slide.file) : !!slide.esVideo;
}

// Límite mínimo de las duraciones que acepta /generar (ver DURACION_MAXIMA
// en app.py) -- duplicado a propósito, no hay build step que comparta
// constantes entre backend y frontend.
const DURACION_MAXIMA_SLIDE = 30;

// Detecta la duración real del video (vía /duracion-video, que corre
// ffprobe del lado del servidor) y precarga el campo "duración" del
// slide con ese valor en vez del default de 3s -- así no se termina
// recortando el clip sin querer si el usuario se olvida de ajustarlo a
// mano (ver pregunta del dueño sobre el timelapse de la Snapmaker U1).
// Guarda la duración cruda en slide.duracionRealVideo para que
// recalcularDuracionPorVelocidad() la pueda usar después (ver ahí).
async function precargarDuracionVideo(slide) {
  const fd = new FormData();
  if (slide.file) {
    fd.append("video", slide.file);
  } else if (slide.galeriaNombre) {
    fd.append("galeria", slide.galeriaNombre);
  } else {
    return;
  }
  try {
    const resp = await fetch("/duracion-video", { method: "POST", body: fd });
    const datos = await resp.json();
    if (datos.error) return;
    slide.duracionRealVideo = datos.duracion;
    recalcularDuracionPorVelocidad(slide);
  } catch (err) {
    // Si falla queda el default de 3s -- no bloquea nada, el usuario
    // puede seguir ajustando la duración a mano.
    return;
  }
  render();
}

// Bug real reportado (2026-12-22): con la duración precargada igual al
// largo real del clip, poner velocidad > 1x hacía que "duracion*velocidad"
// (ver app.py) superara el metraje real del video y el freeze_extra
// congelara el último cuadro una parte del tiempo, en vez de mostrar el
// clip entero acelerado. Recalcula la duración = duración cruda / velocidad
// para que el tramo elegido entre justo en ese tiempo, sin congelarse.
// "duracionCruda" es el largo del tramo que realmente se va a pedir
// (duracionRealVideo si nunca se recortó nada, o "fin - inicio" si se usó
// el timeline visual de "Edit Video" -- ver confirmarEdicionVideo). Solo
// toca el campo si ya se conoce algún largo de referencia (si
// /duracion-video falló y nunca se recortó, no hay de donde calcular --
// el usuario ajusta a mano como antes).
function recalcularDuracionPorVelocidad(slide) {
  const crudo = slide.duracionCruda ?? slide.duracionRealVideo;
  if (!crudo) return;
  slide.duracion = Math.min(crudo / (slide.velocidad ?? 1.0), DURACION_MAXIMA_SLIDE);
}

function nombreSlide(slide) {
  return slide.file ? slide.file.name : `${slide.galeriaNombre} ${t("sufijo_galeria")}`;
}

function crearMiniatura(file) {
  if (esVideoFile(file)) {
    const video = document.createElement("video");
    video.src = URL.createObjectURL(file);
    video.muted = true;
    video.playsInline = true;
    video.preload = "metadata";
    return video;
  }
  const img = document.createElement("img");
  img.src = URL.createObjectURL(file);
  return img;
}

function crearMiniaturaSlide(slide) {
  if (slide.file) return crearMiniatura(slide.file);
  const video = document.createElement("video");
  video.src = `/videos/${encodeURIComponent(slide.galeriaNombre)}`;
  video.muted = true;
  video.playsInline = true;
  video.preload = "metadata";
  return video;
}

function duracionTransicion(clave, durA, durB) {
  const base = clave === "corte" ? DURACION_TRANSICION_CORTE : DURACION_TRANSICION_ENTRE_SLIDES;
  // Misma regla que _duracion_transicion() en ffmpeg_builder.py.
  return Math.min(base, durA * 0.4, durB * 0.4);
}

function estimarDuracionTotal() {
  if (slides.length === 0) return 0;
  let acumulado = slides[0].duracion;
  for (let i = 1; i < slides.length; i++) {
    const dur = duracionTransicion(slides[i].transicion, acumulado, slides[i].duracion);
    acumulado = acumulado + slides[i].duracion - dur;
  }
  const hayCierre = checkCierreFijo.checked || !!cierreFile;
  if (!hayCierre) return acumulado;
  const durCircleopen = Math.min(DURACION_TRANSICION_CIRCLEOPEN, acumulado * 0.4, DURACION_CIERRE * 0.4);
  return acumulado + DURACION_CIERRE - durCircleopen;
}

function render() {
  listaSlides.innerHTML = "";
  estadoVacio.hidden = slides.length > 0;

  slides.forEach((slide, indice) => {
    const li = document.createElement("li");
    li.className = "slide-card";
    if (seleccionados.has(slide.id)) li.classList.add("seleccionado");

    const check = document.createElement("input");
    check.type = "checkbox";
    check.title = t("seleccionar");
    check.checked = seleccionados.has(slide.id);
    check.addEventListener("change", () => {
      if (check.checked) seleccionados.add(slide.id);
      else seleccionados.delete(slide.id);
      li.classList.toggle("seleccionado", check.checked);
      actualizarBarraSeleccion();
    });
    li.appendChild(check);

    const numero = document.createElement("span");
    numero.className = "indice";
    numero.textContent = indice + 1;
    li.appendChild(numero);

    li.appendChild(crearMiniaturaSlide(slide));

    const nombre = document.createElement("span");
    nombre.className = "nombre";
    nombre.textContent = nombreSlide(slide);
    li.appendChild(nombre);

    const controles = document.createElement("div");
    controles.className = "slide-controles";

    if (esVideoSlide(slide)) {
      const audioToggle = document.createElement("label");
      audioToggle.className = "audio-toggle";
      const audioCheckbox = document.createElement("input");
      audioCheckbox.type = "checkbox";
      audioCheckbox.checked = !!slide.audioOriginal;
      audioCheckbox.addEventListener("change", () => {
        slide.audioOriginal = audioCheckbox.checked;
        render();
      });
      audioToggle.appendChild(audioCheckbox);
      audioToggle.appendChild(document.createTextNode(t("audio_original")));
      audioToggle.title = t("audio_original_tooltip");
      controles.appendChild(audioToggle);

      if (slide.audioOriginal) {
        const mezclaWrap = document.createElement("div");
        mezclaWrap.className = "mezcla-wrap";
        const mezcla = document.createElement("input");
        mezcla.type = "number";
        mezcla.min = "0";
        mezcla.max = "100";
        mezcla.step = "5";
        mezcla.value = slide.musicaVolumenOriginal ?? 0;
        mezcla.title = t("mezcla_tooltip");
        mezcla.addEventListener("input", () => {
          slide.musicaVolumenOriginal = Math.min(100, Math.max(0, parseFloat(mezcla.value) || 0));
        });
        const unidad = document.createElement("span");
        unidad.className = "unidad";
        unidad.textContent = t("porcentaje_audio");
        mezclaWrap.appendChild(mezcla);
        mezclaWrap.appendChild(unidad);
        controles.appendChild(mezclaWrap);
      }

      const selectVelocidad = document.createElement("select");
      selectVelocidad.title = t("velocidad_tooltip");
      VELOCIDADES.forEach((valor) => {
        const opt = document.createElement("option");
        opt.value = String(valor);
        opt.textContent = `${valor}x`;
        if (valor === (slide.velocidad ?? 1.0)) opt.selected = true;
        selectVelocidad.appendChild(opt);
      });
      selectVelocidad.addEventListener("change", () => {
        slide.velocidad = parseFloat(selectVelocidad.value) || 1.0;
        recalcularDuracionPorVelocidad(slide);
        render();
      });
      controles.appendChild(selectVelocidad);

      const editarVideo = document.createElement("button");
      editarVideo.type = "button";
      editarVideo.className = "icono-btn";
      editarVideo.title = t("editar_video_titulo");
      editarVideo.innerHTML = ICONO_EDITAR_VIDEO;
      editarVideo.addEventListener("click", () => abrirModalEditarVideo(slide));
      controles.appendChild(editarVideo);
    }

    if (indice > 0) {
      const selectTransicion = document.createElement("select");
      selectTransicion.title = t("transicion_tooltip");
      TRANSICIONES.forEach((opcion) => {
        const opt = document.createElement("option");
        opt.value = opcion.valor;
        opt.textContent = t(opcion.clave);
        if (opcion.valor === slide.transicion) opt.selected = true;
        selectTransicion.appendChild(opt);
      });
      selectTransicion.addEventListener("change", () => {
        slide.transicion = selectTransicion.value;
        duracionEstimadaEl.textContent = slides.length
          ? `${t("duracion_estimada_prefijo")} ${estimarDuracionTotal().toFixed(1)}s`
          : "";
      });
      controles.appendChild(selectTransicion);
    }

    const duracionWrap = document.createElement("div");
    duracionWrap.className = "duracion-wrap";
    const duracion = document.createElement("input");
    duracion.type = "number";
    duracion.min = "0.2";
    duracion.step = "0.1";
    duracion.value = slide.duracion;
    duracion.title = t("duracion_tooltip");
    duracion.addEventListener("input", () => {
      slide.duracion = parseFloat(duracion.value) || 3;
      duracionEstimadaEl.textContent = slides.length
        ? `${t("duracion_estimada_prefijo")} ${estimarDuracionTotal().toFixed(1)}s`
        : "";
    });
    const unidad = document.createElement("span");
    unidad.className = "unidad";
    unidad.textContent = "s";
    duracionWrap.appendChild(duracion);
    duracionWrap.appendChild(unidad);
    controles.appendChild(duracionWrap);

    const sinZoomToggle = document.createElement("label");
    sinZoomToggle.className = "sin-zoom-toggle";
    const sinZoomCheckbox = document.createElement("input");
    sinZoomCheckbox.type = "checkbox";
    sinZoomCheckbox.checked = !!slide.sinZoom;
    sinZoomCheckbox.addEventListener("change", () => {
      slide.sinZoom = sinZoomCheckbox.checked;
    });
    sinZoomToggle.appendChild(sinZoomCheckbox);
    sinZoomToggle.appendChild(document.createTextNode(t("sin_zoom")));
    sinZoomToggle.title = t("sin_zoom_tooltip");
    controles.appendChild(sinZoomToggle);

    // A diferencia de "velocidad" (solo video), el zoom para achicar
    // franjas negras tiene sentido en imagenes y videos por igual -- por
    // eso va afuera del "if (esVideoSlide(slide))" de mas arriba.
    const selectZoom = document.createElement("select");
    selectZoom.title = t("zoom_nivel_tooltip");
    ZOOM_NIVELES.forEach((opcion) => {
      const opt = document.createElement("option");
      opt.value = opcion.valor;
      opt.textContent = t(opcion.clave);
      if (opcion.valor === (slide.nivelZoom ?? ZOOM_NIVEL_DEFAULT)) opt.selected = true;
      selectZoom.appendChild(opt);
    });
    selectZoom.addEventListener("change", () => {
      slide.nivelZoom = selectZoom.value;
    });
    controles.appendChild(selectZoom);

    const subir = document.createElement("button");
    subir.type = "button";
    subir.className = "icono-btn";
    subir.title = t("mover_slide_arriba");
    subir.innerHTML = ICONO_SUBIR;
    subir.disabled = indice === 0;
    subir.addEventListener("click", () => moverSlide(indice, -1));
    controles.appendChild(subir);

    const bajar = document.createElement("button");
    bajar.type = "button";
    bajar.className = "icono-btn";
    bajar.title = t("mover_slide_abajo");
    bajar.innerHTML = ICONO_BAJAR;
    bajar.disabled = indice === slides.length - 1;
    bajar.addEventListener("click", () => moverSlide(indice, 1));
    controles.appendChild(bajar);

    const borrar = document.createElement("button");
    borrar.type = "button";
    borrar.className = "icono-btn peligro";
    borrar.title = t("quitar_slide");
    borrar.innerHTML = ICONO_BORRAR;
    borrar.addEventListener("click", () => borrarSlide(slide.id));
    controles.appendChild(borrar);

    li.appendChild(controles);

    listaSlides.appendChild(li);
  });

  actualizarBarraSeleccion();

  if (cierreFile) {
    const li = document.createElement("li");
    li.className = "slide-card cierre";

    const img = document.createElement("img");
    img.src = URL.createObjectURL(cierreFile);
    li.appendChild(img);

    const nombre = document.createElement("span");
    nombre.className = "nombre";
    nombre.textContent = cierreFile.name;
    li.appendChild(nombre);

    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = t("cierre_badge");
    li.appendChild(badge);

    const quitar = document.createElement("button");
    quitar.type = "button";
    quitar.className = "icono-btn peligro";
    quitar.title = t("quitar_cierre");
    quitar.innerHTML = ICONO_BORRAR;
    quitar.addEventListener("click", quitarCierre);
    li.appendChild(quitar);

    listaSlides.appendChild(li);
  }

  if (musicaFile) {
    musicaInfo.classList.remove("musica-vacia");
    musicaInfo.querySelector("span").textContent = musicaFile.name;
  } else if (musicaGaleriaNombre) {
    musicaInfo.classList.remove("musica-vacia");
    musicaInfo.querySelector("span").textContent = `${musicaGaleriaNombre} ${t("sufijo_galeria")}`;
  } else {
    musicaInfo.classList.add("musica-vacia");
    musicaInfo.querySelector("span").textContent = t("musica_vacia");
  }
  musicaOpciones.hidden = !musicaFile && !musicaGaleriaNombre;
  btnQuitarMusica.hidden = !musicaFile && !musicaGaleriaNombre;

  duracionEstimadaEl.textContent = slides.length > 0
    ? `${t("duracion_estimada_prefijo")} ${estimarDuracionTotal().toFixed(1)}s`
    : "";

  btnGenerar.disabled = slides.length === 0;
}

function mostrarError(mensaje, detalle) {
  estadoEl.hidden = true;
  btnCancelarGeneracion.hidden = true;
  btnGenerar.disabled = slides.length === 0;
  resultadoEl.className = "resultado error";
  resultadoEl.hidden = false;
  resultadoEl.innerHTML = `<p>${mensaje}</p>`;
  if (detalle) {
    const details = document.createElement("details");
    details.innerHTML = `<summary>${t("detalle_tecnico")}</summary>${detalle}`;
    resultadoEl.appendChild(details);
  }
}

function mostrarListo(archivo, duracion) {
  estadoEl.hidden = true;
  btnCancelarGeneracion.hidden = true;
  btnGenerar.disabled = slides.length === 0;
  resultadoEl.className = "resultado";
  resultadoEl.innerHTML = "";
  resultadoEl.hidden = false;

  const video = document.createElement("video");
  video.controls = true;
  video.src = `/output/${archivo}`;
  resultadoEl.appendChild(video);

  const link = document.createElement("a");
  link.className = "descargar";
  link.href = `/output/${archivo}`;
  link.download = archivo;
  link.textContent = `${t("descargar")} (${duracion}s)`;
  resultadoEl.appendChild(link);
}

function mostrarCancelado() {
  estadoEl.hidden = true;
  btnCancelarGeneracion.hidden = true;
  btnGenerar.disabled = slides.length === 0;
  resultadoEl.className = "resultado";
  resultadoEl.innerHTML = `<p>${t("generacion_cancelada")}</p>`;
  resultadoEl.hidden = false;
}

let jobIdActual = null;
let pollTimer = null;
let tiempoInicioMs = null;

async function sondearEstado() {
  const segundos = Math.round((Date.now() - tiempoInicioMs) / 1000);
  estadoTextoEl.textContent = `${t("generando_video")} ${segundos}s`;

  let datos;
  try {
    const resp = await fetch(`/estado/${jobIdActual}`);
    datos = await resp.json();
  } catch (err) {
    return; // red momentáneamente caída -- se reintenta en el próximo tick
  }

  if (datos.error || datos.estado === "procesando") return;

  clearInterval(pollTimer);
  pollTimer = null;

  if (datos.estado === "listo") {
    mostrarListo(datos.archivo, datos.duracion);
  } else if (datos.estado === "cancelado") {
    mostrarCancelado();
  } else {
    mostrarError(datos.mensaje, datos.detalle);
  }
}

btnGenerar.addEventListener("click", async () => {
  const fd = new FormData();
  slides.forEach((slide) => {
    if (slide.file) {
      fd.append("slides_tipo", "archivo");
      fd.append("slides", slide.file);
    } else {
      fd.append("slides_tipo", "galeria");
      fd.append("slides_galeria_nombres", slide.galeriaNombre);
    }
    fd.append("duraciones", String(slide.duracion));
    fd.append("transiciones", slide.transicion);
    fd.append("audio_original", slide.audioOriginal ? "1" : "0");
    fd.append("musica_volumen_original", String(slide.musicaVolumenOriginal ?? 0));
    fd.append("sin_zoom", slide.sinZoom ? "1" : "0");
    fd.append("velocidades", String(slide.velocidad ?? 1.0));
    fd.append("zoom_nivel", slide.nivelZoom ?? ZOOM_NIVEL_DEFAULT);
    fd.append("inicios", String(slide.inicio ?? 0));
  });
  if (checkCierreFijo.checked) {
    fd.append("cierre_fijo", "1");
  } else if (cierreFile) {
    fd.append("cierre", cierreFile);
  }
  if (musicaFile) {
    fd.append("musica", musicaFile);
    fd.append("musica_offset", String(musicaOffsetSeg || 0));
  } else if (musicaGaleriaNombre) {
    fd.append("musica_galeria", musicaGaleriaNombre);
    fd.append("musica_offset", String(musicaOffsetSeg || 0));
  }
  fd.append("calidad", selectCalidad.value);

  btnGenerar.disabled = true;
  btnCancelarGeneracion.hidden = false;
  btnCancelarGeneracion.disabled = false;
  estadoEl.hidden = false;
  tiempoInicioMs = Date.now();
  estadoTextoEl.textContent = `${t("generando_video")} 0s`;
  resultadoEl.hidden = true;
  resultadoEl.className = "resultado";
  resultadoEl.innerHTML = "";

  try {
    const resp = await fetch("/generar", { method: "POST", body: fd });

    let datos;
    const tipoContenido = resp.headers.get("content-type") || "";
    if (tipoContenido.includes("application/json")) {
      datos = await resp.json();
    } else {
      const texto = await resp.text();
      datos = { error: true, mensaje: t("respuesta_inesperada", { status: resp.status }), detalle: texto.slice(0, 2000) };
    }

    if (datos.error) {
      mostrarError(datos.mensaje, datos.detalle);
      return;
    }

    jobIdActual = datos.job;
    pollTimer = setInterval(sondearEstado, 1000);
  } catch (err) {
    mostrarError(t("error_red", { msg: err.message }));
  }
});

btnCancelarGeneracion.addEventListener("click", async () => {
  if (!jobIdActual) return;
  btnCancelarGeneracion.disabled = true;
  try {
    await fetch(`/cancelar/${jobIdActual}`, { method: "POST" });
  } catch (err) {
    // si falla el pedido de cancelar, el polling normal va a seguir
    // mostrando el estado real igual
  }
});

btnMoverArribaSel.addEventListener("click", () => moverSeleccionados(-1));
btnMoverAbajoSel.addEventListener("click", () => moverSeleccionados(1));
btnCancelarSeleccion.addEventListener("click", () => {
  seleccionados.clear();
  render();
});

// --- "Agregar slide personalizado" ---

const CUSTOM_SLIDE_COLOR_DEFAULT = "#ffffff";
const CUSTOM_SLIDE_COLOR_ACENTO = "#ff2d78";
const CUSTOM_SLIDE_MARGEN = 90; // px de margen seguro a cada lado (canvas de 1080 de ancho)

let customSlideLineas = [];
let customSlideFondoImg = null;

function nuevaLineaCustomSlide(texto = "", color = CUSTOM_SLIDE_COLOR_DEFAULT) {
  return { id: crypto.randomUUID(), texto, color };
}

// Reparte un texto largo en varias filas sin cortar palabras, igual que
// un word-wrap de toda la vida -- cada "línea" que carga el usuario puede
// terminar ocupando más de una fila visual en el canvas, pero todas las
// filas resultantes conservan el color de esa línea.
function envolverTextoCustomSlide(ctx, texto, anchoMaximo) {
  const palabras = texto.split(/\s+/).filter(Boolean);
  if (palabras.length === 0) return [];
  const filas = [];
  let actual = palabras[0];
  for (let i = 1; i < palabras.length; i++) {
    const candidato = `${actual} ${palabras[i]}`;
    if (ctx.measureText(candidato).width <= anchoMaximo) {
      actual = candidato;
    } else {
      filas.push(actual);
      actual = palabras[i];
    }
  }
  filas.push(actual);
  return filas;
}

function dibujarFondoCoverCustomSlide(ctx, img, w, h) {
  const escala = Math.max(w / img.width, h / img.height);
  const anchoDestino = img.width * escala;
  const altoDestino = img.height * escala;
  ctx.drawImage(img, (w - anchoDestino) / 2, (h - altoDestino) / 2, anchoDestino, altoDestino);
}

async function dibujarCanvasCustomSlide() {
  const w = canvasSlideCustom.width;
  const h = canvasSlideCustom.height;
  ctxSlideCustom.clearRect(0, 0, w, h);

  if (customSlideFondoImg) {
    dibujarFondoCoverCustomSlide(ctxSlideCustom, customSlideFondoImg, w, h);
  } else {
    ctxSlideCustom.fillStyle = "#000";
    ctxSlideCustom.fillRect(0, 0, w, h);
  }

  const tamano = parseInt(inputCustomSlideTamano.value, 10) || 90;
  const posicionPct = Math.min(100, Math.max(0, parseFloat(inputCustomSlidePosicion.value) || 0));
  const anchoMaximo = w - CUSTOM_SLIDE_MARGEN * 2;
  const interlineado = tamano * 1.15;

  // Esperar la fuente evita que la primera pasada dibuje con la fuente de
  // respaldo del navegador (se nota como un parpadeo de ancho distinto) --
  // ya está precargada por el <link> de Google Fonts en index.html, esto
  // solo garantiza que esté lista antes de medir/dibujar.
  if (document.fonts && document.fonts.load) {
    try {
      await document.fonts.load(`800 ${tamano}px Inter`);
    } catch (err) {
      // Sin bloquear el dibujo si por algún motivo no se pudo precargar.
    }
  }

  ctxSlideCustom.font = `800 ${tamano}px Inter, sans-serif`;
  ctxSlideCustom.textAlign = "center";
  ctxSlideCustom.textBaseline = "middle";

  const filas = [];
  for (const linea of customSlideLineas) {
    if (!linea.texto.trim()) continue;
    for (const fila of envolverTextoCustomSlide(ctxSlideCustom, linea.texto.trim(), anchoMaximo)) {
      filas.push({ texto: fila, color: linea.color });
    }
  }
  if (filas.length === 0) return;

  const altoBloque = filas.length * interlineado;
  const centroY = (posicionPct / 100) * h;
  let y = centroY - altoBloque / 2 + interlineado / 2;
  for (const fila of filas) {
    ctxSlideCustom.fillStyle = fila.color;
    ctxSlideCustom.fillText(fila.texto, w / 2, y);
    y += interlineado;
  }
}

function renderLineasCustomSlide() {
  lineasSlideCustomEl.innerHTML = "";
  customSlideLineas.forEach((linea) => {
    const li = document.createElement("li");
    li.className = "custom-slide-linea";

    const texto = document.createElement("input");
    texto.type = "text";
    texto.placeholder = t("custom_slide_texto_placeholder");
    texto.value = linea.texto;
    texto.addEventListener("input", () => {
      linea.texto = texto.value;
      dibujarCanvasCustomSlide();
    });
    li.appendChild(texto);

    const color = document.createElement("input");
    color.type = "color";
    color.value = linea.color;
    color.addEventListener("input", () => {
      linea.color = color.value;
      dibujarCanvasCustomSlide();
    });
    li.appendChild(color);

    if (customSlideLineas.length > 1) {
      const quitar = document.createElement("button");
      quitar.type = "button";
      quitar.className = "icono-btn peligro";
      quitar.title = t("custom_slide_quitar_linea");
      quitar.innerHTML = ICONO_BORRAR;
      quitar.addEventListener("click", () => {
        customSlideLineas = customSlideLineas.filter((l) => l.id !== linea.id);
        renderLineasCustomSlide();
        dibujarCanvasCustomSlide();
      });
      li.appendChild(quitar);
    }

    lineasSlideCustomEl.appendChild(li);
  });
}

async function cargarFondoCustomSlide() {
  customSlideFondoImg = null;
  customSlideErrorEl.hidden = true;
  btnConfirmarSlideCustom.disabled = true;
  const img = new Image();
  try {
    await new Promise((resolve, reject) => {
      img.onload = resolve;
      img.onerror = () => reject(new Error("sin_fondo"));
      // Cache-bust: si el dueño reemplaza el archivo de custom_slide/ sin
      // reiniciar el navegador, que la próxima apertura del modal traiga
      // el archivo nuevo y no una copia vieja cacheada.
      img.src = `/custom-slide/fondo?_=${Date.now()}`;
    });
    customSlideFondoImg = img;
    btnConfirmarSlideCustom.disabled = false;
  } catch (err) {
    customSlideErrorEl.textContent = t("custom_slide_error_sin_fondo");
    customSlideErrorEl.hidden = false;
  }
  dibujarCanvasCustomSlide();
}

function abrirModalSlideCustom() {
  customSlideLineas = [nuevaLineaCustomSlide(), nuevaLineaCustomSlide("", CUSTOM_SLIDE_COLOR_ACENTO)];
  inputCustomSlideTamano.value = 90;
  inputCustomSlidePosicion.value = 60;
  renderLineasCustomSlide();
  modalSlideCustom.hidden = false;
  cargarFondoCustomSlide();
}

function cerrarModalSlideCustom() {
  modalSlideCustom.hidden = true;
}

btnAgregarSlideCustom.addEventListener("click", abrirModalSlideCustom);
btnCerrarSlideCustom.addEventListener("click", cerrarModalSlideCustom);
modalSlideCustom.addEventListener("click", (ev) => {
  if (ev.target === modalSlideCustom) cerrarModalSlideCustom();
});

btnAgregarLineaCustom.addEventListener("click", () => {
  customSlideLineas.push(nuevaLineaCustomSlide());
  renderLineasCustomSlide();
  dibujarCanvasCustomSlide();
});

inputCustomSlideTamano.addEventListener("input", () => dibujarCanvasCustomSlide());
inputCustomSlidePosicion.addEventListener("input", () => dibujarCanvasCustomSlide());

btnConfirmarSlideCustom.addEventListener("click", () => {
  if (!customSlideFondoImg) return;
  canvasSlideCustom.toBlob((blob) => {
    if (!blob) return;
    const file = new File([blob], `custom_${Date.now()}.png`, { type: "image/png" });
    slides.push({
      id: crypto.randomUUID(),
      file,
      duracion: 3,
      transicion: TRANSICION_DEFAULT,
      audioOriginal: false,
      musicaVolumenOriginal: 0,
      sinZoom: false,
    });
    cerrarModalSlideCustom();
    render();
  }, "image/png");
});

// --- "Clear All": vacía output/ y las carpetas temporales sueltas de
// uploads/ (ver /limpiar en app.py) -- nunca toca audio/, videos/,
// default_ending/ ni custom_slide/, esas son galerías reutilizables. ---
btnLimpiarTodo.addEventListener("click", async () => {
  if (!confirm(t("confirmar_limpiar_todo"))) return;
  limpiarMensajeEl.hidden = true;
  try {
    const resp = await fetch("/limpiar", { method: "POST" });
    const datos = await resp.json();
    limpiarMensajeEl.textContent = datos.error
      ? t("limpiar_todo_error", { msg: datos.mensaje || "" })
      : t("limpiar_todo_resultado", { videos: datos.videos_borrados, temporales: datos.temporales_borrados });
  } catch (err) {
    limpiarMensajeEl.textContent = t("limpiar_todo_error", { msg: err.message });
  }
  limpiarMensajeEl.hidden = false;
});

// --- "Edit Video": timeline visual para recortar un video ya agregado.
// El track representa los segundos crudos del clip original (0 a
// duracionRealVideo); al confirmar se guarda slide.inicio (offset de -ss
// en app.py) y slide.duracionCruda (= fin - inicio), y se recalcula
// slide.duracion con recalcularDuracionPorVelocidad() para que la
// velocidad elegida siga aplicando sobre el tramo nuevo. ---
let edicionVideoSlideActual = null;
let edicionVideoDuracionTotal = 0;
let edicionVideoInicio = 0;
let edicionVideoFin = 0;
let edicionVideoArrastrando = null;
const EDICION_VIDEO_TRAMO_MINIMO = 0.2;

function urlVideoSlide(slide) {
  return slide.file ? URL.createObjectURL(slide.file) : `/videos/${encodeURIComponent(slide.galeriaNombre)}`;
}

function formatoTiempoEditarVideo(segundos) {
  const seg = Math.max(0, segundos);
  const minutos = Math.floor(seg / 60);
  const resto = (seg % 60).toFixed(1).padStart(4, "0");
  return `${minutos}:${resto}`;
}

function dibujarTimelineEditarVideo() {
  const total = edicionVideoDuracionTotal || 1;
  const pctInicio = (edicionVideoInicio / total) * 100;
  const pctFin = (edicionVideoFin / total) * 100;
  rangoEditarVideo.style.left = `${pctInicio}%`;
  rangoEditarVideo.style.width = `${Math.max(0, pctFin - pctInicio)}%`;
  manijaInicioEditarVideo.style.left = `${pctInicio}%`;
  manijaFinEditarVideo.style.left = `${pctFin}%`;
  lecturaInicioEditarVideo.textContent = formatoTiempoEditarVideo(edicionVideoInicio);
  lecturaFinEditarVideo.textContent = formatoTiempoEditarVideo(edicionVideoFin);
  lecturaDuracionEditarVideo.textContent = formatoTiempoEditarVideo(edicionVideoFin - edicionVideoInicio);
}

async function abrirModalEditarVideo(slide) {
  edicionVideoSlideActual = slide;
  videoEditarVideo.src = urlVideoSlide(slide);
  modalEditarVideo.hidden = false;

  let total = slide.duracionRealVideo;
  if (!total) {
    total = await new Promise((resolve) => {
      const onMeta = () => {
        videoEditarVideo.removeEventListener("loadedmetadata", onMeta);
        resolve(videoEditarVideo.duration || 0);
      };
      videoEditarVideo.addEventListener("loadedmetadata", onMeta);
    });
  }
  edicionVideoDuracionTotal = total || 0;
  edicionVideoInicio = slide.inicio ?? 0;
  edicionVideoFin = slide.duracionCruda != null
    ? edicionVideoInicio + slide.duracionCruda
    : edicionVideoDuracionTotal;
  dibujarTimelineEditarVideo();
}

function cerrarModalEditarVideo() {
  modalEditarVideo.hidden = true;
  videoEditarVideo.pause();
  videoEditarVideo.removeAttribute("src");
  videoEditarVideo.load();
  edicionVideoSlideActual = null;
}

btnCerrarEditarVideo.addEventListener("click", cerrarModalEditarVideo);
modalEditarVideo.addEventListener("click", (e) => {
  if (e.target === modalEditarVideo) cerrarModalEditarVideo();
});

function fraccionDesdeClickEditarVideo(clientX) {
  const rect = pistaEditarVideo.getBoundingClientRect();
  return Math.min(1, Math.max(0, (clientX - rect.left) / rect.width));
}

[manijaInicioEditarVideo, manijaFinEditarVideo].forEach((manija) => {
  manija.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    edicionVideoArrastrando = manija.dataset.tipo;
  });
});

window.addEventListener("pointermove", (e) => {
  if (!edicionVideoArrastrando || !edicionVideoSlideActual) return;
  const total = edicionVideoDuracionTotal || 1;
  const seg = fraccionDesdeClickEditarVideo(e.clientX) * total;
  if (edicionVideoArrastrando === "inicio") {
    edicionVideoInicio = Math.max(0, Math.min(seg, edicionVideoFin - EDICION_VIDEO_TRAMO_MINIMO));
    videoEditarVideo.currentTime = edicionVideoInicio;
  } else {
    edicionVideoFin = Math.min(total, Math.max(seg, edicionVideoInicio + EDICION_VIDEO_TRAMO_MINIMO));
    videoEditarVideo.currentTime = edicionVideoFin;
  }
  dibujarTimelineEditarVideo();
});

window.addEventListener("pointerup", () => {
  edicionVideoArrastrando = null;
});

btnConfirmarEditarVideo.addEventListener("click", () => {
  if (!edicionVideoSlideActual) return;
  const slide = edicionVideoSlideActual;
  slide.inicio = edicionVideoInicio;
  slide.duracionCruda = edicionVideoFin - edicionVideoInicio;
  recalcularDuracionPorVelocidad(slide);
  cerrarModalEditarVideo();
  render();
});

// Evita perder el armado de slides/audio/cierre por un cierre de pestaña
// accidental -- no distingue si ya se generó o no, alcanza con que haya
// algo cargado para avisar (mantenerlo simple en vez de rastrear "cambios
// sin guardar" con precision).
window.addEventListener("beforeunload", (e) => {
  if (slides.length === 0) return;
  e.preventDefault();
  e.returnValue = "";
});

render();
iniciarConfig();
