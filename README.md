<p align="center">
  <img src="static/icon.svg" width="96" height="96" alt="YAS Generator">
</p>

<h1 align="center">YAS Generator</h1>
<p align="center"><em>Yes, another story generator</em></p>

Herramienta local (Python + Flask + FFmpeg) para armar videos de Stories de
Instagram (1080x1920) a partir de slides de imagen/video, transiciones y
audio, sin depender de ninguna IA externa. Corre 100% en tu PC: tus imágenes,
videos y música nunca salen de tu máquina.

## Funcionalidades

- **Slides**: imágenes o videos de galería, cada uno con su propia duración
  y transición (corte directo, fundidos, deslizamientos, barridos, zoom,
  pixelado, etc.).
- **Slides de video**: audio original (con mezcla opcional contra la
  música de fondo), velocidad de reproducción (como en YouTube), control
  de zoom para achicar las franjas negras en videos que no son 9:16, y
  **"Edit Video"** — un timeline visual (arrastrando dos manijas) para
  recortar el tramo exacto del clip que se va a usar, sin editar el
  archivo original.
- **Slide personalizado**: botón "Agregar slide personalizado" que arma
  una imagen al vuelo (texto propio, color por línea) sobre un fondo fijo
  que vos ponés en `custom_slide/` — no necesita ninguna IA ni editor
  externo.
- **Galería de audio**: guardá tus pistas en `audio/` y elegilas desde un
  modal con reproducción previa, en vez de subir el archivo cada vez.
- **Galería de video**: igual que la de audio pero para videos (`videos/`),
  con previsualización incluyendo su propio audio.
- **Foto de cierre**: una última slide con efecto Ken Burns (zoom lento),
  reemplazable en cualquier momento.
- **Modo claro / oscuro** con un toggle en el header.
- **Español / English**: selector de idioma con banderita, traducciones
  en `static/i18n/es.json` y `static/i18n/en.json`.
- **Opciones**: puerto de escucha configurable desde la propia interfaz
  (⚙️), persistido en `config.json`. Desde ahí también está **"Vaciar
  output y temporales"** (Clear All), que borra los videos generados y
  las carpetas de trabajo sueltas sin tocar tus galerías (`audio/`,
  `videos/`, `default_ending/`, `custom_slide/`).

## Requisitos

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/download.html) instalado y disponible en el
  `PATH` (`ffmpeg -version` tiene que funcionar en una terminal).

## Instalación

```bash
cd story-generator
python -m venv venv

# Windows
venv\Scripts\activate
# Linux / macOS
source venv/bin/activate

pip install -r requirements.txt
```

## Uso

**Windows:** doble clic en `start-story-builder.bat` (abre el navegador
automáticamente en el puerto configurado).

**Cualquier plataforma:**

```bash
python app.py
```

Y abrí `http://127.0.0.1:5151` (o el puerto que hayas configurado en ⚙️
Opciones) en el navegador.

## Estructura de carpetas

```
story-generator/
  app.py                 # rutas Flask + orquestación de FFmpeg
  ffmpeg_builder.py       # construcción del filtro de FFmpeg
  config.json             # se autogenera al primer arranque (puerto/idioma/tema)
  static/                 # frontend (HTML/CSS/JS), i18n, ícono
  audio/                  # tus pistas de música (galería de audio)
  videos/                 # tus videos (galería de video)
  default_ending/         # imagen de cierre por defecto
  custom_slide/           # fondo fijo para "Agregar slide personalizado"
  assets/                 # lugar para contenido propio adicional (opcional)
  uploads/                # carpeta de trabajo temporal por generación
  output/                 # videos .mp4 generados
```

`audio/`, `videos/`, `default_ending/`, `custom_slide/` y `assets/` son
tuyos: están gitignoreados (solo se versiona un `.gitkeep` para que la
carpeta exista) así tu música, tus videos y tus imágenes personales nunca se
suben al repo.

## Limitaciones

- Pensada para un solo usuario local, sin autenticación. **No la expongas
  directamente a internet.**
- El cambio de puerto desde Opciones requiere reiniciar la app para
  tomar efecto.
- El tiempo de generación depende de la duración total del video y de tu CPU
  (FFmpeg corre en software, no acelerado por GPU).

## Licencia

MIT — ver [LICENSE](LICENSE).
