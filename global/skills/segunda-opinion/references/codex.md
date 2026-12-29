# Usar Codex
- **Permiso de salida.** Lo que lee Codex se envía a OpenAI. Si el código es de un trabajo o de terceros, o no sabes de quién es, pregunta antes; sin un sí, no se usa. Tampoco si el árbol tiene secretos reales (`.env`, un `conexion.php` con contraseña): el sandbox limita la escritura, no la lectura.
- **Cómo.** Crea una carpeta temporal fuera del repo, escribe ahí `encargo.md` con la herramienta Write y lanza exactamente esto con Bash, con 10 minutos de límite (en Windows también con Bash, no PowerShell, y la carpeta como `C:/...`, con diagonales normales):
  ```bash
  codex exec -p revisor --skip-git-repo-check -C "<carpeta>" -o "<carpeta>/respuesta.md" "Lee encargo.md en esta carpeta y haz lo que pide" < /dev/null
  ```
  Cópialo tal cual: termina en `< /dev/null`. No agregues otras opciones ni `> archivo`, `2>&1` o `| tee` (escribir fuera del proyecto pide permiso, y la salida ya la captura Bash, también en segundo plano), ni cambies el texto entre comillas: el encargo va solo en el archivo, porque puede traer código con comillas o `$(...)`. Nunca `-p ligero` para revisar. La carpeta temporal evita que el `AGENTS.md` del repo revisado entre como instrucciones.
- **Encargo.** Rutas absolutas, commit base, qué buscar, la spec si existe y el formato de respuesta. Nunca incluyas tus hallazgos o hipótesis, salvo el hallazgo que deba verificar.
- Si no está disponible (sin instalar, sin sesión, sin cuota, tiempo agotado o respuesta vacía): un solo intento, sigue con Claude y anota `Codex: no ejecutado (<motivo>)`. No es "sin hallazgos". No instales nada ni inicies sesión. Si el cambio es delicado, propón otra revisión de Claude en una sesión nueva.
- Anota el modelo que corrió: sale en la línea `model:` del inicio de la salida del comando, no en `respuesta.md`.
- Al terminar, borra la carpeta temporal.
