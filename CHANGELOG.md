# Novedades

Cambios de cada versión de Anotop.at. El texto de cada apartado es la descripción de la
versión en GitHub y lo que se muestra en la app en **Buscar actualizaciones**.

## Sin publicar

- **Corregido:** en los PDF hechos con Word que usan la fuente Cambria, al seleccionar texto
  aparecían bloques azules enormes y superpuestos, la selección terminaba en una palabra
  que no era y los resaltados guardados salían varias líneas más altos. Ahora la selección,
  los resaltados y la búsqueda se ajustan a cada línea de texto.

## 1.5.2

- **Mejorado:** en documentos largos, la app ya no se queda parada un momento poco después
  de cada anotación (al guardar la copia de seguridad).
- **Corregido:** si no se podían recuperar las anotaciones tras un cierre inesperado, la
  copia de seguridad se borraba. Ahora se conserva para volver a intentarlo.
- **Corregido:** al abrir un PDF con otro ya abierto aparecía el aviso «Algo ha fallado».
- **Corregido:** en el índice, el apartado seleccionado se marcaba con un recuadro mal
  ajustado a la izquierda.

## 1.5.1

- **Corregido:** desinstalar o reinstalar con la app abierta dejaba el programa en su
  carpeta. Ahora el asistente pide cerrar la app antes de seguir.
- **Corregido:** abrir una copia suelta y más antigua de la app cambiaba la versión que
  Windows muestra en «Aplicaciones instaladas».

## 1.5.0

- **Nuevo:** instalador para Windows (`Anotop.at-Setup.exe`): un asistente que pone la app
  en el menú Inicio, opcionalmente en el Escritorio, prepara el doble clic en los PDF y la
  deja en «Aplicaciones instaladas» para desinstalarla como cualquier otro programa. No
  pide permisos de administrador. El `.exe` sin instalar se sigue publicando.
- **Nuevo:** versión para Linux (Ubuntu, Debian, Fedora, Arch, Mint…): un único archivo
  AppImage que se abre sin instalar nada. Desde el menú se puede añadir al menú de
  aplicaciones y abrir los PDF con doble clic, y se actualiza sola como en Windows.
- **Nuevo:** «Ayuda › Atajos de teclado» (F1) muestra todos los atajos, con un buscador.
- **Nuevo:** si la app se cierra de golpe (un fallo, un apagón…) con anotaciones sin
  guardar, al volver a abrirla ofrece las pestañas que había y, al abrir cada PDF,
  recuperar sus anotaciones. El PDF original no se toca hasta que se pulsa Guardar.
- **Cambiado:** se retira por ahora «Ayuda › Informar de un problema…». Si la app tiene un
  error inesperado, sigue avisando y permite copiar el detalle.

## 1.4.0

- **Nuevo:** pantalla completa para leer sin barras (F11 o menú Ver). Se sale con F11 o Esc.
- **Nuevo:** al abrir la app, ofrece volver a abrir los PDF que tenías abiertos al cerrarla.
- **Nuevo:** desde la lista «Anotaciones» (clic derecho) se puede editar el texto de una
  nota o cuadro de texto y el comentario de un resaltado, no solo borrarlos.
- **Nuevo:** «Ayuda › Informar de un problema…» abre en GitHub un formulario ya preparado
  para avisar de un error o proponer una idea.
- **Nuevo:** si la app tiene un error inesperado, avisa en vez de fallar en silencio y
  ofrece informar de él.
- **Mejorado:** con el tema «Automático», la app cambia entre claro y oscuro en cuanto
  lo hace Windows, sin tener que reiniciarla.
- **Corregido:** cambiar el tamaño de letra de un cuadro de texto ya no le quita los
  espacios ni los saltos de línea del principio y del final.

## 1.3.2

- **Nuevo:** la selección de texto puede seguir en las páginas siguientes, y se puede
  resaltar, subrayar o tachar de una vez (Ctrl+Z lo deshace entero). Doble clic selecciona
  una palabra y triple clic, la línea entera.
- **Nuevo:** zoom pellizcando con dos dedos en la pantalla táctil o en el touchpad.
- **Mejorado:** con la app ya abierta, al hacer doble clic en otro PDF se abre como
  pestaña nueva en la misma ventana, en vez de abrir otra ventana.
- **Mejorado:** el scroll ya no da tirones en documentos con páginas pesadas (escaneos,
  planos): esas páginas se dibujan al dejar de desplazarse.
- **Corregido:** buscar en documentos muy largos gastaba mucha memoria y podía dejar la
  app lenta.

## 1.3.1

- **Nuevo:** pestañas. Se pueden abrir varios PDF en la misma ventana y pasar de uno a otro
  sin perder la página ni el zoom de cada uno. Las pestañas se reordenan arrastrándolas y
  se cierran con la ✕, con el botón central del ratón o con Ctrl+W; Ctrl+Tab pasa a la
  siguiente. Si un documento tiene cambios sin guardar, la app pregunta antes de cerrarlo.
- **Nuevo:** con el clic derecho sobre una anotación ya hecha se puede cambiar su color y,
  en los resaltados, subrayados y tachados, añadir un comentario. El comentario se ve al
  pasar el ratón por encima y en la lista de anotaciones.
- **Nuevo:** los cuadros de texto se pueden agrandar o encoger arrastrando la esquina
  inferior derecha, y se puede elegir el tamaño de letra al crearlos, al editarlos o con el
  clic derecho.
- **Nuevo:** ventana **Apariencia** (en el menú **⋯**): tema claro, oscuro o el de Windows, y
  color de acento, a elegir entre trece (azul, índigo, morado, rosa, rojo, naranja, mostaza,
  marrón, lima, verde, turquesa, cian y grafito). Los cambios se ven al momento.
- **Nuevo:** la app recuerda el tamaño y la posición de la ventana, el ancho del panel
  lateral y la última carpeta usada. Al volver a abrir un documento, sigue por la página en
  la que se dejó.
- **Mejorado:** la búsqueda no distingue tildes: «cancion» encuentra «canción» y «CANCIÓN».
  La ñ sí cuenta como letra distinta («nino» no encuentra «niño»). También encuentra
  frases que continúan en la línea siguiente, y buscar de nuevo en el mismo documento es
  más rápido.
- **Mejorado:** los botones Abrir, Guardar como, Deshacer y Rehacer se ven en la barra de
  arriba, sin tener que buscarlos en el menú **⋯**. Si sobran, se pueden ocultar con el clic
  derecho sobre la barra.
- **Corregido:** en las diapositivas, pulsar «Ajustar a la página» cuando ya estaba activo lo
  desactivaba y parecía que el botón no hacía nada. Ahora vuelve a colocar la diapositiva
  entera. Si un ajuste no cambia nada (pasa con diapositivas en una ventana no muy ancha,
  donde los dos ajustes coinciden), un aviso lo explica.
- **Corregido:** la miniatura de la página actual ya no se tiñe de azul en el panel lateral.

## 1.3.0

- **Corregido:** si no se podía guardar (por ejemplo, porque otro programa tenía el PDF
  abierto), en algunos casos el programa dejaba cerrar sin avisar de que había cambios sin
  guardar, y las anotaciones se perdían. Ahora siempre avisa hasta que se guarda bien.
- **Mejorado:** con mucho zoom el programa ya no se queda sin memoria ni se congela: solo
  prepara la parte de la página que se ve.
- **Nuevo:** las herramientas de anotación pueden ir en vertical a la derecha, para dejar
  más espacio a la página (Personalizar barras de herramientas › Herramientas de anotación).
- **Mejorado:** las barras de desplazamiento tienen los bordes redondeados, como el resto
  de la app.
- **Corregido:** con el tema oscuro, cuando una búsqueda no encontraba nada, el campo se
  ponía rosa claro y no se leía lo escrito.
- **Corregido:** al escribir con AltGr en un campo de texto (por ejemplo «€» con AltGr+E)
  se activaba una herramienta de anotación en lugar de escribirse el carácter.
- **Nuevo:** botón «Cancelar» para detener la descarga de una actualización. Cerrar la
  ventana durante la descarga también la detiene.

## 1.2.3

- **Corregido:** al pulsar «Descargar e instalar», el programa se cerraba pero la
  actualización no llegaba a instalarse, y al abrirlo volvía a ofrecerla. Ahora se instala
  y el programa se vuelve a abrir solo. Si algo impidiera instalarla, el programa ya no se
  cierra: avisa y explica cómo hacerlo a mano.
- **Si tienes la versión 1.2.2 o una anterior**, esta vez tienes que actualizar a mano:
  descarga `Anotop.at.exe` desde esta página, cierra el programa y pon el archivo nuevo en
  lugar del antiguo. Las siguientes actualizaciones ya se instalarán solas.

## 1.2.2

- **Nuevo:** las flechas ← y → del teclado pasan a la página anterior o siguiente. Si
  has acercado tanto que la página no cabe a lo ancho, siguen moviendo la vista a los lados.
- **Nuevo:** «Ajustar a la página» (Ctrl+1), para ver cada página entera en la ventana. Está
  en el menú Ver, en la lista del zoom y como botón junto a «Ajustar al ancho». Las
  presentaciones y diapositivas se abren así directamente; se puede cambiar cuando se quiera.
- **Mejorado:** las miniaturas de las diapositivas y de otras páginas apaisadas ya no dejan
  grandes huecos en blanco en el panel lateral: cada miniatura tiene la forma de su página.
- **Corregido:** volver a resaltar, subrayar o tachar una palabra ya no acumula marcas
  una encima de otra. La marca nueva sustituye a la anterior del mismo tipo, así que un
  resaltado nuevo cambia el color en vez de mezclarse, y basta con borrar una vez.

## 1.2.1

- **Corregido:** después de actualizar, el programa no se volvía a abrir solo (aunque la
  actualización sí se instalaba). Desde esta versión, las próximas actualizaciones lo
  vuelven a abrir. Si vienes de la 1.1.0 o la 1.2.0, esta vez ábrelo tú con doble clic
  cuando termine.

## 1.2.0

- **Nuevo nombre: Anotop.at** (antes «Anotador PDF»). El programa se llama ahora
  `Anotop.at.exe` y el proyecto está en
  [github.com/bamdab7/anotop.at](https://github.com/bamdab7/anotop.at).
- Al actualizar desde la versión 1.1.0 se conservan las preferencias, los archivos
  recientes y la opción de abrir los PDF con doble clic.

## 1.1.0

- El programa es ahora **un único archivo**, `AnotadorPDF.exe`: no hay que descomprimir
  nada ni mantener una carpeta `_internal` al lado.
- Ocupa menos (unos 60 MB) porque se dejan fuera las partes de Qt y PyMuPDF que no usa.
- Las actualizaciones sustituyen solo el .exe, respetan su nombre y su carpeta, y vuelven
  a abrir el programa aunque la ruta tenga caracteres especiales.

## 1.0.0

Primera versión publicada.

- **Lectura:** scroll continuo, zoom, miniaturas, índice del documento, búsqueda con
  contador de resultados y modo noche.
- **Anotaciones estándar:** resaltar, subrayar y tachar texto, notas adhesivas, cuadros
  de texto y dibujo a mano alzada con lápiz y goma. Se ven en cualquier lector de PDF.
- Lista de anotaciones en el panel lateral, deshacer y rehacer, y aviso al cerrar si hay
  cambios sin guardar.
- Diseño claro u oscuro según Windows, barras de herramientas personalizables y archivos
  recientes.
- Abrir los PDF con doble clic desde el Explorador y buscar actualizaciones desde la app.
