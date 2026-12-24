# Base SQLite local

La aplicación lee y modifica `database/ciudad-interactiva.sqlite` mediante el
backend local `server.py`. No se necesita Supabase para el catálogo ni para el
panel de administración.

## Iniciar el sitio

Desde la raíz del proyecto, ejecuta:

```powershell
py scripts\init_local_db.py
py scripts\create_local_admin.py
py server.py
```

Abre <http://127.0.0.1:8000>. El servidor inicializa el esquema sin borrar los
datos del administrador, planes ni el punto del mapa. El carrusel inicia vacío:
no se precargan categorías ni comercios de muestra.

Al usar **Ocultar contenido**, el mapa queda visible con un filtro de todas las
categorías. Marca una o más para ver sus comercios con icono y nombre; al
seleccionar un punto, el mapa muestra también la dirección y el teléfono. El
panel se puede arrastrar por la pantalla; en pantallas pequeñas funciona como
panel inferior desplazable y se contrae después de elegir una categoría.

## Registro comercial con Google

El formulario permite crear la cuenta comercial usando Google. La identidad se
verifica en el servidor y luego el usuario confirma sus datos comerciales y el
plan; las cuentas nuevas pueden volver a ingresar con Google sin contraseña.
Para habilitarlo, instala las dependencias de Python:

```powershell
py -m pip install -r requirements.txt
```

En Google Cloud crea un cliente OAuth de tipo **Aplicación web**, habilita el
acceso OAuth de Google y agrega como URI de redirección autorizada:

```text
<CIUDAD_PUBLIC_URL>/api/google/oauth/callback
```

Configura las credenciales solo en el entorno del servidor antes de iniciarlo:

```powershell
$env:CIUDAD_GOOGLE_CLIENT_ID="TU_CLIENT_ID"
$env:CIUDAD_GOOGLE_CLIENT_SECRET="TU_CLIENT_SECRET"
$env:CIUDAD_PUBLIC_URL="http://127.0.0.1:8000"
py server.py
```

`CIUDAD_PUBLIC_URL` debe coincidir con el origen donde se abre el sitio y con la
URI registrada en Google; en producción debe usar HTTPS. No expongas el secreto
OAuth en el navegador ni lo guardes en el repositorio.

Entra con el correo y la contraseña que creaste desde **Ingresar** o
**Administración**, o con Google si registraste tu cuenta con ese método. El panel permite crear categorías con vista previa,
crear y editar clientes comerciales, registrar pagos recibidos, administrar
publicaciones y revisar el historial de pagos, además de cambiar el
punto global del mapa.
Las categorías aparecen en el carrusel al guardarlas. No hay cobro en línea:
Administración registra los pagos recibidos. Las sesiones usan cookies `HttpOnly`, vencen a
las 12 horas y las operaciones administrativas se validan en el servidor.

Destacar publicaciones es opcional y se cobra aparte del plan: el cliente puede
seleccionar una o varias fichas activas y solicitar una promoción mensual por
cada una. El precio unitario se configura en **Precios**. La solicitud queda
pendiente hasta que Administración confirme el pago recibido; entonces la
promoción se activa por un mes y la ficha aparece tanto en **Destacados** como
en su categoría habitual. Si se elimina una ficha antes de que venza su
promoción, el destacado de esa ficha termina de inmediato; las demás fichas de
la misma solicitud conservan su promoción. No se puede volver a solicitar para
una ficha que ya tenga una solicitud pendiente o una promoción vigente. Se
requiere un plan mensual pagado y vigente para solicitar promociones.

Los **banners superdestacados** se venden aparte del plan, por día. La tarifa
inicial es de $1.000 CLP y se puede cambiar desde **Precios**. Se pueden pedir
durante el registro o desde **Mi cuenta**; el total se calcula como días por
tarifa diaria y Administración confirma el pago recibido. Después del pago, el
cliente puede subir su propio banner cuadrado o pedir que Administración lo
diseñe. Los archivos admitidos son JPG, PNG, WebP y GIF de hasta 10 MB. Todo
diseño pasa por aprobación administrativa y el plazo contratado comienza al
publicarse. Solo aparecen banners pagados, aprobados y vigentes en **Parral en
movimiento**. Administración también puede crear banners propios gratuitos;
estos se muestran únicamente después de cargar el diseño y aprobarlo.

La sección **Popup** del panel es exclusiva de Administración y permite cargar
hasta cinco imágenes JPG, PNG, WebP o GIF de hasta 10 MB cada una. Los popups
aparecen sin texto en una ventana grande al abrir el sitio y, si hay más de uno,
avanzan automáticamente. Este espacio no genera
cobros en línea ni pertenece a los planes; cualquier pago se acuerda con
Administración mediante transferencia.

Las contraseñas nuevas deben tener entre 6 y 8 caracteres. La recuperación de
contraseña envía un enlace de un solo uso, válido por 30 minutos. El servidor
guarda solo el hash del token y limita las solicitudes por correo e IP. Para
habilitar el envío, configura estas variables de entorno antes de iniciar
`py server.py`:

```powershell
$env:CIUDAD_SMTP_HOST="smtp.tu-proveedor.cl"
$env:CIUDAD_SMTP_PORT="587"
$env:CIUDAD_SMTP_USERNAME="cuenta-de-envio@tudominio.cl"
$env:CIUDAD_SMTP_PASSWORD="CLAVE_DE_APLICACION"
$env:CIUDAD_SMTP_FROM="cuenta-de-envio@tudominio.cl"
$env:CIUDAD_PUBLIC_URL="https://tu-sitio.cl"
py server.py
```

El puerto 465 usa SSL; los demás puertos usan STARTTLS. La URL pública debe ser
la dirección raíz accesible donde se abre el sitio. Si SMTP no está configurado,
el formulario informa que la recuperación aún no está disponible; si falla el
envío, se informa el error y el enlace no queda activo. Reinicia el servidor
después de configurar estas variables. No guardes las credenciales SMTP en el
repositorio ni las compartas en el chat.

Las fichas comerciales muestran las opiniones en una sección plegable. Solo una
persona con sesión iniciada puede publicar o actualizar su valoración de 1 a 5
estrellas y un comentario opcional; las opiniones se muestran inmediatamente.
Solo el dueño registrado de ese local o Administración puede eliminarlas. Al
recibir una valoración, se avisa por correo a la dirección de la cuenta del
dueño. El envío usa las mismas variables `CIUDAD_SMTP_*`; si SMTP no está
configurado o falla, la opinión se guarda y el portal informa que no se pudo
enviar el aviso.

Al crear una categoría, selecciona una imagen JPG, PNG o WebP de hasta 10 MB.
El servidor la guarda en `uploads/categories` y almacena su ruta junto a la
categoría en SQLite. Los planes mensuales permiten 1 negocio por $10.000,
2 por $18.000, 3 por $28.000 y 4 por $38.000 CLP. Tanto el registro público
como la creación administrativa asignan un plan, pero no realizan cobros.
Cuando se recibe el pago, Administración debe abrir el cliente y usar
**Registrar pago**, indicando la fecha y el medio. Esto crea un pago aprobado y
habilita el plan por un mes desde esa fecha. Cada renovación genera un nuevo
registro y conserva el historial.

Al registrarse desde el portal se crea una cuenta comercial con rol de
publicador y el plan elegido; también puedes crearla manualmente desde
Administración y definir una contraseña inicial que compartas por un canal
privado. Las contraseñas se almacenan con PBKDF2; nunca se muestran de nuevo.
En **Mi cuenta**, el cliente puede mantener sus datos personales (nombre,
correo, teléfono y dirección) y consultar el plan contratado, las fechas de
vigencia, el estado de sus promociones y los cupos de publicación disponibles.
El botón **Nueva publicación** indica cuántos cupos le quedan y se habilita
cuando el plan está pagado y vigente.
La renovación o el cambio de plan se habilita desde un día antes del
vencimiento y continúa disponible después de vencer.
El cliente puede enviar publicaciones solo con un plan pagado y vigente, hasta
el límite de negocios de ese plan. Toda publicación enviada por el cliente
queda **Pendiente de revisión** y solo se muestra después de que Administración
la apruebe.
En la ficha pública, el propietario con sesión iniciada ve el aviso **¿Agregar
historia?** al pasar sobre la foto de perfil. Si hay historias activas, la foto
se resalta y amplía para invitar a los visitantes a verlas.
Puedes ocultar el personaje con el botón **×**; la preferencia se guarda en ese
navegador y puedes restaurarlo con **Mostrar personaje**. Aunque esté oculto,
aparecerá brevemente al abrir una ficha para saludar con el nombre del local;
después se retirará automáticamente.
Las historias vencen a las 24 horas. Mientras `py server.py` está activo, un
proceso revisa cada minuto y elimina del servidor la imagen y su miniatura, y
borra el registro de SQLite; también limpia archivos de historias subidos que
no se publicaron. Si el servidor estuvo apagado al vencer una historia, la
limpieza se ejecuta al iniciarlo.
Desde **Clientes**, usa **Crear ficha** para abrir **Publicaciones** con el
cliente ya seleccionado; también se aplica el límite del plan. Al crear una
ficha desde Administración, se debe elegir explícitamente su cliente
propietario; la lista incluye la cuenta **Administrador**, que conserva sus
permisos administrativos y también puede ser dueña de publicaciones. Las
fichas y los EventoFlash quedan asociados a un cliente; los EventoFlash creados
por Administración se asocian a **Administrador**. Esta cuenta está protegida
contra edición o desactivación desde **Clientes**.
Cada ficha
solicita nombre del local, categoría,
descripción, dirección, teléfonos de contacto y ubicación; también permite
cargar una portada/afiche independiente en GIF, JPG, PNG o WebP (hasta 10 MB,
mínimo 1200 × 675 px y proporción 16:9), además de hasta 10 fotos separadas
para la galería, enlaces de Instagram y Facebook y un sitio web opcional. La
portada se muestra en las tarjetas y el encabezado de la ficha; no se agrega a
la galería.
La administración puede guardar una ficha como borrador; para publicarla, el
cliente debe tener un plan vigente, salvo las fichas cuyo propietario sea la
cuenta **Administrador**. Cada cliente puede actualizar
su perfil, administrar varias fichas dentro de su cupo y solicitar cambios; las
modificaciones vuelven a revisión. Al vencer el plan, sus publicaciones se
suspenden y dejan de aparecer en el portal. Si se registra una renovación, las
publicaciones suspendidas automáticamente por vencimiento vuelven a activarse;
las pausas manuales no se alteran. Archivar una ficha libera el cupo. El
WhatsApp se enlaza directamente al número indicado,
usando el teléfono de contacto si no se ingresa uno distinto.

Con SMTP configurado, el servidor envía un recordatorio diario desde cinco días
antes del vencimiento hasta el mismo día de vencimiento. Los envíos se deduplican
por membresía y fecha. El proceso de mantenimiento corre mientras `py server.py`
esté activo; configura `CIUDAD_SMTP_*` como en la sección de recuperación de
contraseña para habilitar tanto los avisos como los enlaces de recuperación.
La ubicación se elige haciendo clic o moviendo el marcador en un mapa satelital
de Esri; se puede cambiar a calles de OpenStreetMap. Requiere conexión a
internet, pero no una clave de Google Maps.

Para usar Vite durante el desarrollo, mantén `py server.py` corriendo en una
terminal y ejecuta `npm run dev` en otra; el proxy de `vite.config.js` dirige
las solicitudes `/api` al backend SQLite. El mapa principal, sus marcadores de comercios y el selector del punto global
requieren Google Maps JavaScript API. Configura una clave de navegador
restringida antes de iniciar el servidor:

```powershell
$env:GOOGLE_MAPS_API_KEY="TU_CLAVE_RESTRINGIDA"
py server.py
```

El esquema también incluye locales, clientes, reseñas, planes, suscripciones y
pagos. La integración de la pasarela de pago sigue pendiente.

El mapa integrado permite navegar con sus propios controles y **Volver al
punto** regresa a la referencia guardada. Cada local publicado se marca con una
estrella de Ciudad; al seleccionarlo desde una categoría, el mapa centra sus
coordenadas guardadas en la base de datos. La barra **Info** muestra fecha y
hora de Parral, clima actual de Open-Meteo,
dólar/UF/UTM de mindicador.cl y el código postal 3630000. Los indicadores
financieros se consultan a través del servidor local y se almacenan en caché
durante seis horas; se necesita conexión a internet para actualizarlos.

## Noticias de Parral

El carrusel consulta la sección **Parral al día** de la Municipalidad de
Parral desde el servidor local y muestra el título, el resumen, la imagen y el
enlace a la publicación original. No requiere una clave API:

```powershell
py server.py
```

Las noticias se actualizan cada hora y se enlazan a la Municipalidad de Parral
o a la publicación original que esta indique. La conexión a internet es
necesaria para actualizar el carrusel. La fecha de publicación no se muestra
porque el sitio municipal no la entrega en sus noticias.

Ejecuta las pruebas de API con:

```powershell
py -m unittest discover -s tests -v
```
