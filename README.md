Qué debe hacer alguien para correrlo después de descargarlo
Instalar requisitos previos:

Python 3 (en Windows, marcando la casilla Add python.exe to PATH; ya incluye tkinter).

Node.js (LTS), que incluye npm.

Tener una API Key de Google Gemini (se obtiene en Google AI Studio).

Descargar o clonar el proyecto: ejecutar git clone [https://github.com/AlejandroCR11/Narrador-IA-de-Mangas.git](https://github.com/AlejandroCR11/Narrador-IA-de-Mangas.git) (o bajar el ZIP desde Code → Download ZIP y descomprimirlo).

Instalar las librerías de Python (desde la raíz del proyecto):

PowerShell
python -m pip install pymupdf edge-tts mutagen google-genai pillow
(Si python no responde en Windows, usar py -m pip install ...).

Instalar las dependencias de Node/Remotion (dentro de motor-remotion):

PowerShell
cd motor-remotion
npm install
La primera vez que Remotion arranque o renderice necesitará conexión a internet, porque descarga automáticamente su navegador interno y FFmpeg.

Agregar los mangas dentro de subcarpetas: meter el PDF (o las imágenes sueltas .jpg, .png, .webp) dentro de una subcarpeta de Mangas/, por ejemplo Mangas/MiManga/tomo1.pdf. Si alguien deja un PDF suelto directamente en Mangas/, la app no lo va a detectar porque lee subcarpetas.

Abrir el programa: hacer doble clic en abrir_manga_studio.cmd.
