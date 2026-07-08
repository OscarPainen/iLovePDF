# Empaquetado — Unificador de PDFs

Cómo generar el ejecutable instalable con **PyInstaller**. La app es 100 %
offline; el ejecutable no requiere que el usuario tenga Python instalado.

---

## 1. Preparar el entorno

Desde la carpeta del proyecto, en un entorno limpio (recomendado un venv):

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
pip install pyinstaller
```

> `pyinstaller` solo se necesita para generar el ejecutable, por eso no está en
> `requirements.txt` (que son las dependencias en tiempo de ejecución).

---

## 2. Windows (.exe)

Un solo archivo, sin consola, con ícono propio:

```bat
pyinstaller --onefile --windowed --name "UnificadorPDF" ^
  --icon assets/icon.ico --add-data "assets;assets" main.py
```

- `--onefile` → un único `.exe` (se auto-descomprime en temporal al abrir).
- `--windowed` → sin ventana de consola negra detrás de la GUI.
- `--icon assets/icon.ico` → ícono del archivo `.exe` (el que ve el Explorador).
- `--add-data "assets;assets"` → **empaqueta el ícono dentro del ejecutable** para
  que la ventana y la barra de tareas también lo muestren en tiempo de ejecución.
  (En macOS/Linux el separador es `:` → `--add-data "assets:assets"`).

El ejecutable queda en `dist/UnificadorPDF.exe`. Ese archivo es portable: se
puede copiar y ejecutar en cualquier Windows 10/11 x64 sin instalar nada.

> Primer arranque de `--onefile` es algo más lento (se descomprime en un
> temporal). Si molesta, usar `--onedir` (genera una carpeta en vez de un solo
> archivo, arranca más rápido pero son varios archivos).

### Instalador (opcional)

`--onefile` ya es "instalable" (copiar y listo). Si se quiere un instalador con
accesos directos y desinstalador, envolver el `.exe` con
[Inno Setup](https://jrsoftware.org/isinfo.php) (gratuito): apuntar su script al
`dist/UnificadorPDF.exe`.

---

## 3. Soporte de archivos .rar

`.zip`, `.tar(.gz/.bz2/.xz)` y `.7z` funcionan **sin nada extra** (van dentro del
ejecutable). El `.rar` es el único que necesita un binario externo **`unrar`**,
porque la librería `rarfile` lo invoca por debajo.

Dos opciones:

**A) Documentar el requisito (más simple).**
Si el usuario abre un `.rar` sin `unrar`, la app ya muestra un mensaje claro
("Para abrir archivos .rar se necesita 'unrar'…") y no se cae. Basta con indicar
en las instrucciones que instale UnRAR:
- Windows: descargar `UnRAR.exe` de https://www.rarlab.com/rar_add.htm y dejarlo
  en el PATH (o junto al `.exe`).
- macOS: `brew install unrar` (o `carbonrar`).

**B) Empaquetar `unrar` junto al ejecutable (experiencia sin fricción).**
Descargar `UnRAR.exe` y agregarlo al build con `--add-binary`:

```bat
pyinstaller --onefile --windowed --name "UnificadorPDF" --icon assets/icon.ico ^
  --add-binary "UnRAR.exe;." main.py
```

Y decirle a `rarfile` dónde está el binario. Al inicio de `main.py`, antes de
crear la GUI:

```python
import sys, os
import rarfile
if getattr(sys, "frozen", False):  # corriendo desde el ejecutable de PyInstaller
    rarfile.UNRAR_TOOL = os.path.join(sys._MEIPASS, "UnRAR.exe")
```

> El binario `UnRAR.exe` de RARLAB es de distribución libre, pero revisa su
> licencia antes de redistribuirlo con tu app.

En macOS/Linux el binario se llama `unrar` (sin `.exe`) y el separador de
`--add-binary` es `:` en vez de `;` → `--add-binary "unrar:."`.

---

## 4. macOS (.app)

Desde un Mac (PyInstaller no hace cross-compile: el `.app` se genera en macOS):

```bash
pyinstaller --onefile --windowed --name "UnificadorPDF" \
  --icon assets/icon.icns main.py
```

- macOS usa `.icns`, no `.ico`. Convertir el ícono:
  ```bash
  # con un PNG de 1024x1024 llamado icon.png:
  mkdir icon.iconset
  sips -z 512 512 icon.png --out icon.iconset/icon_512x512.png
  sips -z 256 256 icon.png --out icon.iconset/icon_256x256.png
  sips -z 128 128 icon.png --out icon.iconset/icon_128x128.png
  iconutil -c icns icon.iconset -o assets/icon.icns
  ```
- El `.app` sale en `dist/`. Para distribuirlo fuera de tu Mac hay que
  **firmarlo y notarizarlo** con una cuenta de Apple Developer; si no, Gatekeeper
  lo bloquea (el usuario tendría que abrirlo con clic derecho → Abrir).

---

## 5. Reducir el tamaño del ejecutable

PySide6 es grande; el `.exe` puede rondar 60–120 MB. Para adelgazarlo:

1. **Buildear dentro de un venv limpio** (solo con lo de `requirements.txt`).
   Es lo que más impacta: evita arrastrar paquetes ajenos del sistema.

2. **Excluir módulos Qt que no se usan.** La app solo usa Widgets, Core, Gui y
   Svg. Excluir el resto:

   ```bat
   pyinstaller --onefile --windowed --name "UnificadorPDF" --icon assets/icon.ico ^
     --exclude-module PySide6.QtNetwork ^
     --exclude-module PySide6.QtQml ^
     --exclude-module PySide6.QtQuick ^
     --exclude-module PySide6.Qt3DCore ^
     --exclude-module PySide6.QtWebEngineCore ^
     --exclude-module PySide6.QtMultimedia ^
     --exclude-module PySide6.QtOpenGL ^
     --exclude-module PySide6.QtPositioning ^
     --exclude-module PySide6.QtSql ^
     --exclude-module PySide6.QtTest ^
     --exclude-module tkinter ^
     main.py
   ```

   > Ojo: **no** excluir `PySide6.QtSvg` — los íconos de la interfaz se renderizan
   > con él.

3. **Comprimir con UPX** (opcional): instalar [UPX](https://upx.github.io/) y
   pasar `--upx-dir <ruta>`. Reduce bastante, aunque algunos antivirus
   desconfían de binarios comprimidos con UPX.

---

## 6. Notas finales

- Reconstruir siempre en limpio si cambian dependencias:
  `rmdir /s /q build dist` (Windows) o `rm -rf build dist` (macOS) y volver a
  correr PyInstaller.
- Los `.spec` que genera PyInstaller se pueden versionar para reproducir el build
  exacto: `pyinstaller UnificadorPDF.spec`.
- Probar el ejecutable en una máquina **sin Python** para confirmar que no falta
  ninguna dependencia.
