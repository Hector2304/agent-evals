# Checklists de pre-entrega (referencia; cargar solo la sección necesaria)

Aquí solo va lo que no es OWASP de libro: los criterios de qué reportar y qué no, y lo propio de estos stacks y versiones. El auditor ya conoce inyección, XSS, IDOR, CSRF, subidas, sesiones y cripto débil; la checklist no es el límite de la revisión.

## Común
- Categorías según OWASP Top 10:2025. En sistemas administrativos, la falla más frecuente es de autorización: cada acción que cambia estado o lee datos de otro usuario comprueba en el servidor quién la pide, no solo el menú o la pantalla.

## Valores por defecto inseguros (siempre, junto con "Común")
La pregunta: **¿qué pasa si falta la configuración?** Si el estado sin configurar es el inseguro, el sistema llega así a producción en cuanto alguien olvide una variable o copie mal un archivo. Muy típico de sistemas hechos para una entrega.
- **Secreto de respaldo:** un valor por defecto que alimenta sesiones, tokens, cifrado o la conexión a la BD cuando falta la variable: `getenv('DB_PASS') ?: 'admin123'`, `env('APP_KEY', 'base64:…')`, `$clave = $config['secret'] ?? 'cambiar'`. Reportar si ese valor se usa para firmar, cifrar o autenticar. No reportar valores aleatorios generados en cada arranque ni claves de caché.
- **Credenciales por defecto que funcionan:** usuario admin sembrado con contraseña conocida (`install.sql`, seeders, "admin/admin" en un `INSERT`), credenciales de BD escritas en el código, cuentas de prueba que siguen activas. No reportar cuentas creadas deshabilitadas o con cambio de contraseña obligatorio, ni ejemplos en README o fixtures que no se cargan en producción.
- **Control que falla abierto:** autenticación, CSRF o permisos que se apagan si falta una bandera (`if (!defined('REQUIERE_LOGIN')) return true;`, `env('AUTH_ENABLED', false)`), un `catch` que deja pasar la petición, una función de permisos que devuelve `true` ante un rol desconocido.
- **Depuración visible:** `display_errors`/`error_reporting(E_ALL)` incondicionales, `APP_DEBUG` con valor por defecto `true`, `echo pg_last_error()` o la excepción completa en la respuesta, `phpinfo()`, rutas de prueba (`test.php`, `debug.php`) sin protección. No reportar niveles de log que no llegan al usuario.
- **Acceso permisivo por defecto:** `Access-Control-Allow-Origin: *` con credenciales, `chmod 0777`/`0666` en carpetas de subidas o de sesiones, directorios con listado activo, archivos subidos dentro del webroot y ejecutables.
- **Criptografía débil como sustituto:** `md5`/`sha1` para contraseñas, `rand()`/`mt_rand()`/`uniqid()` para tokens de sesión, recuperación o CSRF (usar `random_bytes`/`bin2hex`), comparación de tokens con `==` en vez de `hash_equals`. No reportar hashes usados como checksum, ETag o clave de caché.

Para cada hallazgo de esta sección, indica **qué configuración falta** para que se active y si en la instalación real esa configuración existe; si no se puede saber desde el código, va a la lista humana.

## PHP legacy (sin framework)
- `htmlspecialchars` con `ENT_QUOTES, 'UTF-8'` explícitos: los valores por defecto cambiaron en PHP 8.1 y antes no escapaba comillas simples. Si producción es anterior a 8.1, la llamada sin banderas es hallazgo.
- SQL con la API que ya usa el archivo (`pg_query_params` o PDO preparado); identificadores y `ORDER BY` solo desde una lista fija.
- Comprobación de sesión y rol en cada página o endpoint protegido: en legacy suele estar solo en el menú o en un include que no todas las páginas cargan.

## Laravel
- Boost o Telescope fuera de `require-dev`; `APP_DEBUG` con valor por defecto `true` (ver "Valores por defecto inseguros").

## FastAPI
- Endpoints sin el `Depends` de autenticación que usan los demás; modelos de respuesta que devuelven el hash de contraseña o tokens.

## Nuxt 2 estático (`target: 'static'`, como mi-app)
- Todo lo que esté en `env`, `publicRuntimeConfig` o en `process.env.*` usado en el cliente queda **dentro de los JS de `dist/`**: busca claves de API, tokens o URLs internas ahí y en `dist/_nuxt/*.js`.
- No hay servidor: toda la autorización real debe estar en la API (backend). Un `middleware` de Nuxt solo oculta páginas; no protege datos. Comprueba que el frontend no sea la única barrera.
- `v-html` con datos de la API o del usuario.
- Tokens en `localStorage` (accesibles a cualquier XSS) frente a cookies `HttpOnly`.
- `dist/` versionado o entregado con archivos de más (`.map`, `.env`, respaldos).

## Vue 3 / Nuxt 3+
- `v-html` con datos no saneados.
- Secretos bajo `runtimeConfig.public` (se envían al cliente).
- Rutas de `server/api` sin validación de esquema ni autorización.

## Lista humana (lo que las herramientas y /security-review excluyen)
- Valores por defecto inseguros que dependen del servidor: ¿existen en producción las variables o archivos de configuración cuya ausencia activaría un hallazgo de esa sección?
- Endurecimiento y configuración del servidor (cabeceras, cookies, debug, permisos de archivos).
- Rate limiting y fuerza bruta en login y formularios públicos.
- Logs: qué se registra (sin contraseñas ni tokens) y si alguien los revisa.
- Autorización por ruta/endpoint, uno por uno, frente a los roles reales.
- Respaldos, archivos `.sql`, `.bak`, `.zip` o `.git/` accesibles por web.
- Secretos en disco y en el historial de Git (incluidos commits viejos).
- Qué datos personales maneja el sistema y quién puede verlos.
