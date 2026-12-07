# Cómo instalar Anotop.at

Esta guía es para quien nunca haya instalado un programa descargado de GitHub. Se tarda
unos cinco minutos. No hace falta instalar nada más ni ser administrador del ordenador.

**Necesitas:** Windows 10 u 11, o Linux de 64 bits (Ubuntu 22.04 o posterior, Debian 12,
Fedora, Arch, Mint 21…).

- **Windows:** sigue los pasos del 1 al 5. Si prefieres no instalar nada, mira
  [Usarlo sin instalar](#usarlo-sin-instalar-windows).
- **Linux:** ve directamente a [Instalar en Linux](#instalar-en-linux).

---

## 1. Descargar el instalador

1. Entra en la página de la última versión:
   **<https://github.com/bamdab7/anotop.at/releases/latest>**
2. Baja hasta el apartado **Assets** (archivos).
3. Haz clic en **`Anotop.at-Setup.exe`**. Ocupa unos 60 MB.

   > Verás más archivos. `Anotop.at.exe` es el programa sin instalador (ver
   > [Usarlo sin instalar](#usarlo-sin-instalar-windows)); `AnotadorPDF.exe`, el mismo con
   > el nombre antiguo, para que las versiones anteriores puedan actualizarse solas; el
   > `.AppImage` es para Linux, y «Source code» es el código fuente. No los necesitas.

> Si el navegador avisa de que «no se descarga habitualmente», elige **Conservar** (en
> Edge, pulsa **⋯** junto al aviso › **Conservar**).

## 2. Instalarlo

1. Haz doble clic en **Anotop.at-Setup.exe** (en tu carpeta **Descargas**).
2. Es posible que Windows muestre un aviso azul: **«Windows protegió su PC»**. Sale con
   los programas que no han pagado un certificado de firma, no porque tenga nada malo.
   Para continuar, pulsa **Más información** y después **Ejecutar de todas formas**.
3. Se abre el asistente de instalación. Elige qué quieres:
   - **Abrir los archivos PDF con Anotop.at al hacer doble clic** (marcado).
   - **Crear un acceso directo en el escritorio** (sin marcar).
4. Pulsa **Instalar**. Tarda unos segundos.
5. Al terminar, deja marcado **Elegir Anotop.at como programa predeterminado para los
   PDF** y pulsa **Finalizar**. Se abrirá la Configuración de Windows, en «Aplicaciones
   predeterminadas»: busca la línea **.pdf**, haz clic en ella, elige **Anotop.at** y
   pulsa **Establecer como predeterminado** (o **Aceptar**). Windows no deja que los
   programas hagan este paso por su cuenta: siempre lo decides tú.

Ya está: Anotop.at aparece en el menú Inicio como cualquier otro programa. Se instala
solo para tu usuario (en `%LOCALAPPDATA%\Programs\Anotop.at`), sin pedir permisos de
administrador.

## 3. Abrir los PDF con doble clic (si no lo hiciste al instalar)

1. En el programa, pulsa el botón **⋯** (arriba a la derecha) y elige
   **Abrir PDFs con doble clic…**.
2. Pulsa **Registrar en Windows** y sigue el punto 5 del paso 2.

**Otra forma:** en el Explorador, clic derecho sobre cualquier PDF › **Abrir con** ›
**Elegir otra aplicación** › **Anotop.at** › **Siempre**.

## 4. Actualizar a una versión nueva

1. En el programa, pulsa **⋯** › **Buscar actualizaciones…**.
2. Si hay una versión nueva, verás qué trae. Pulsa **Descargar e instalar**.
3. Si tienes anotaciones sin guardar, el programa te preguntará antes.
4. El programa se cierra, se actualiza solo y se vuelve a abrir en unos segundos.

Tus preferencias y tu lista de archivos recientes se conservan. Si algo fallara durante
la actualización, se mantiene la versión que tenías. También puedes actualizar
descargando el instalador nuevo y ejecutándolo: sustituye la versión que tengas.

El programa solo se conecta a Internet cuando pulsas «Buscar actualizaciones».

> **Si tenías «Anotador PDF»** (el nombre del programa hasta la versión 1.1.0), también
> se actualiza así. El archivo conserva su nombre, `AnotadorPDF.exe`, para que el doble
> clic en los PDF y tus accesos directos sigan funcionando. Dentro verás ya el nombre
> nuevo, Anotop.at.

> **Si tienes la versión 1.0.0** (la que venía en una carpeta con `_internal`), esta vez
> tendrás que actualizar a mano: cierra el programa, borra la carpeta antigua
> **AnotadorPDF** e instala la versión nueva (pasos 1 y 2). Las siguientes
> actualizaciones ya serán automáticas.

## 5. Desinstalar

Abre **Configuración › Aplicaciones › Aplicaciones instaladas**, busca **Anotop.at**,
pulsa **⋯** › **Desinstalar**. Se quitan el programa, sus accesos directos y el doble clic
en los PDF.

Tus preferencias se conservan por si lo vuelves a instalar.

## Usarlo sin instalar (Windows)

Si prefieres no instalar nada (por ejemplo, para llevarlo en un USB), descarga
**`Anotop.at.exe`** en el paso 1. Ese único archivo es el programa entero:

1. Muévelo a un sitio fijo donde no lo vayas a borrar por error, por ejemplo a
   **Documentos**.
2. Ábrelo con doble clic. Tarda un par de segundos en aparecer: cada vez que se abre,
   prepara sus archivos en una carpeta temporal. La primera vez puede salir el aviso
   «Windows protegió su PC» (ver el punto 2 del paso 2).
3. Para el doble clic en los PDF, sigue el paso 3. Si algún día mueves o renombras el
   archivo, repítelo.
4. Para tenerlo en el menú Inicio: clic derecho en `Anotop.at.exe` › **Anclar a Inicio**.

Se actualiza igual que la versión instalada (paso 4). Para quitarlo: **⋯** › **Abrir
PDFs con doble clic…** › **Quitar el registro**, cierra el programa y borra el archivo.

> **¿Ya usabas el `.exe` suelto y quieres pasar al instalador?** Instálalo (pasos 1 y 2)
> con la opción del doble clic marcada y después borra el `Anotop.at.exe` antiguo. Tus
> preferencias y tus archivos recientes se conservan.

---

## Instalar en Linux

En Linux el programa es un **AppImage**: un único archivo que funciona en casi cualquier
distribución sin instalar nada ni usar `sudo`.

### 1. Descargarlo

En la [página de la última versión](https://github.com/bamdab7/anotop.at/releases/latest),
apartado **Assets**, descarga **`Anotop.at-x86_64.AppImage`**. Muévelo a un sitio fijo,
por ejemplo a una carpeta `Aplicaciones` dentro de tu carpeta personal.

### 2. Darle permiso para ejecutarse

Linux no deja abrir un archivo descargado como programa hasta que lo marcas:

- **Con el ratón:** clic derecho en el archivo › **Propiedades** › **Permisos** y activa
  **Permitir ejecutar el archivo como un programa** (en GNOME, el interruptor
  **Ejecutable como programa**).
- **Con la terminal**, desde la carpeta donde está:

  ```
  chmod +x Anotop.at-x86_64.AppImage
  ```

Después, ábrelo con doble clic (o con `./Anotop.at-x86_64.AppImage`).

> **Si no se abre y en Ubuntu 22.04 o anteriores sale un error sobre «FUSE»**, instala
> la biblioteca que usan los AppImage: `sudo apt install libfuse2`. En Ubuntu 24.04 o
> posterior el paquete se llama `libfuse2t64`. En Arch, Fedora y la mayoría de las demás
> ya viene instalada.

### 3. Añadirlo al menú y abrir los PDF con doble clic

1. En el programa, pulsa **⋯** › **Abrir PDFs con doble clic…**.
2. Pulsa **Añadir al escritorio**.

Anotop.at aparecerá en el menú de aplicaciones (como cualquier otro programa) y será el
que abra los archivos PDF. Si prefieres otro para los PDF, puedes cambiarlo en la
configuración de tu escritorio o con clic derecho en un PDF › **Abrir con**.

> Si mueves o renombras el archivo AppImage, repite el paso 2.

### 4. Actualizar

Igual que en Windows: **⋯** › **Buscar actualizaciones…** › **Descargar e instalar**. El
programa sustituye el archivo AppImage por el nuevo (conserva su nombre y su carpeta) y
se vuelve a abrir. Para eso necesita poder escribir en la carpeta donde lo tienes.

### 5. Desinstalar

1. En el programa: **⋯** › **Abrir PDFs con doble clic…** › **Quitar del escritorio**.
2. Cierra el programa y borra el archivo AppImage.

Si quieres quitarlo todo, borra también las carpetas `~/.config/AnotadorPDF` (tus
preferencias) y `~/.local/share/AnotadorPDF` (registro de errores y copias de seguridad).

---

## Problemas frecuentes

**Al abrir Anotop.at no pasa nada.**
Espera unos segundos: al abrirse tiene que preparar sus archivos. Si sigue sin aparecer,
mira si el antivirus lo ha bloqueado (siguiente punto).

**El antivirus lo bloquea o lo pone en cuarentena.**
A veces los antivirus desconfían de los programas hechos con Python que no están firmados.
Si lo has descargado de la página oficial (paso 1), puedes marcarlo como seguro en tu
antivirus.

**Anotop.at no aparece en «Abrir con».**
Repite el paso 3 y vuelve a intentarlo. Si acabas de registrarlo, a veces hay
que cerrar y volver a abrir el Explorador.

**Pulso «Descargar e instalar», el programa se cierra, pero al abrirlo sigue en la versión
anterior y vuelve a ofrecer la actualización.**
Es un fallo de las versiones 1.2.2 y anteriores, corregido a partir de la 1.2.3. Para
salir de él, actualiza a mano una vez:

1. Entra en la [página de descargas](https://github.com/bamdab7/anotop.at/releases/latest)
   y descarga el archivo **con el mismo nombre que el tuyo**: `Anotop.at.exe` o, si el tuyo
   se llama `AnotadorPDF.exe`, ese.
2. Cierra el programa.
3. Pon el archivo descargado en la carpeta donde tenías el antiguo, sustituyéndolo.

Así se conservan tus preferencias, tus archivos recientes y el doble clic en los PDF. Las
siguientes actualizaciones ya se instalarán solas.

**Me ha salido el aviso «Algo ha fallado» o he encontrado otro problema.**
Por si acaso, guarda tu trabajo con *Guardar como* en otro archivo. Para contar lo que ha
pasado, pulsa **Copiar la información** en el aviso y mándasela a quien te pasó el
programa, junto con lo que estabas haciendo.

**Después de actualizar, el programa no se vuelve a abrir solo.**
La actualización sí se ha instalado: ábrelo tú con doble clic y ya tendrás la versión
nueva. Pasa al actualizar desde las versiones 1.1.0 y 1.2.0, por un fallo que está
corregido a partir de la 1.2.1.

**¿El modo noche cambia mi PDF?**
No. El modo noche (Ctrl+I) solo oscurece la página en la pantalla de Anotop.at. Al guardar,
el PDF conserva sus colores originales, y en otros lectores se ve como siempre.

**¿Dónde se guardan mis anotaciones?**
Dentro del propio PDF, cuando pulsas **Guardar** (Ctrl+S). Se ven también en el navegador,
en Acrobat o en cualquier otro lector de PDF.

**Se ha ido la luz (o el programa se ha cerrado de golpe) y no había guardado.**
Vuelve a abrir el PDF: el programa te preguntará si quieres **recuperar** las anotaciones
sin guardar. Mientras trabajas, guarda cada pocos segundos una copia aparte, sin tocar tu
PDF. Después de recuperarlas, pulsa **Guardar** para que queden en el PDF.
