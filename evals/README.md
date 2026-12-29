# evals — ¿esto mejora algo?

Corre los mismos casos con dos formas de trabajar (con o sin skill, dos versiones, dos modelos, Claude o Codex) y compara resultado, costo y tiempo. Se lanza **desde una terminal**, no desde Claude Code. No se instala: vive solo en el repo.

```
python3 evals/evaluar.py listar
python3 evals/evaluar.py validar                       # revisa los casos, sin modelo
python3 evals/evaluar.py correr claude-md --var REF=origin/main             # solo muestra el plan
python3 evals/evaluar.py correr claude-md --var REF=origin/main --aplicar   # lanza: gasta usage
```
En Windows, `py -3` en lugar de `python3`. La primera vez, prueba con una sola pareja: `correr claude-md --var REF=HEAD --caso py-cambio-trivial --repeticiones 1 --aplicar`.

## Qué correr y cuándo

| Situación | Comando |
|---|---|
| Salió un modelo nuevo | `correr modelo --var ACTUAL=<id de hoy> --var NUEVO=<id nuevo>`. Si gana o empata, cambia su id en `modelos.json` y corre `correr seguridad` |
| Cambiaste el `CLAUDE.md` | `correr claude-md --var REF=origin/main` |
| ¿Sigue haciendo falta una línea del `CLAUDE.md`? | Bórrala sin hacer commit y `correr claude-md --var REF=HEAD`. Si sale TECHO, sobra |
| ¿Una skill sirve de algo? | `correr skill --var SKILL=<nombre>`; `correr seguridad` para `/pre-entrega`. Con `--modelo claude-sonnet-5-6`, si ayuda más a un modelo menor |
| ¿Sirve Codex solo como respaldo de `/pre-entrega`? | `correr respaldo-codex`: el mismo contrato que envía `revisar-con-codex.py` |
| ¿Claude o Codex? | `correr verificador` (comprobar hallazgos), `correr familias` (buscarlos a ciegas) |
| ¿Sirve el subagente verificador? | `correr verificador-subagentes` |
| Cambiaste `/pre-entrega` o su checklist | `correr pre-entrega-version --var REF=origin/main`: dos diffs y un sistema completo |
| ¿Hacen falta tests ya escritos si la spec es clara? | `correr tests-dados`; con `--modelo claude-sonnet-5-6`, si ayudan más a un modelo menor |
| ¿`/loop-spec` escribe mejores tests? | `correr escribir-tests`: deben aceptar dos soluciones correctas y rechazar 14 con un error |
| ¿Qué casos cuestan de verdad? | `traer` y `correr dificultad`: Opus y Sonnet sin skill, una vez cada uno. Compara skills solo con los que falle |
| ¿Se repite un resultado? | `correr --repetir <carpeta>`: usa las skills de esa tanda aunque ya las hayas cambiado |
| Encontraste una skill ajena | Léela primero. Copia un experimento y pon su ruta en `skills`: `["/ruta/a/la-skill"]`. Solo corre en Linux o WSL2 (ver Aislamiento) |
| Cambió el calificador | `recalificar <carpeta>`: repite la calificación de corridas guardadas, sin modelo |

Las tandas (`correr`) necesitan `--aplicar`. Opciones útiles: `--caso`, `--repeticiones`, `--tope-usd` (total de lista) y `--continuar <carpeta>` si se acaba el usage a la mitad.

## Casos externos
Los `php-hoja-*`, `php-fechas-*` y `php-laravel-*` son bugs reales de PhpSpreadsheet, Carbon y Laravel, elegidos de SWE-bench Multilingual. En git va solo la receta (`origen` en `caso.json` y `oculto/arreglo.json`); el encargo está reescrito como lo contaría un usuario.

```
python3 evals/evaluar.py traer        # descarga a evals/externos/ (fuera de git), sin modelo; necesita git, php y composer
```
Al descargar mide en este equipo qué pruebas fallan antes del arreglo y pasan después: esas deciden si está resuelto. Las que pasaban antes y después son las de regresión. Son bugs públicos: el modelo pudo ver el arreglo al entrenarse. Sirven para comparar dos formas de trabajar, no para medir qué tan bueno es un modelo.

## Cómo leer el resultado

| Veredicto | Significa | Qué hacer |
|---|---|---|
| MEJORA | diferencia de 0.10 o más y p ≤ 0.10 | conservar, si el costo extra lo vale |
| EMPEORA | lo mismo, en contra | quitar o ajustar; la tabla por comprobación dice en qué falla |
| TECHO | los dos resuelven casi todo | el caso es fácil: decide por costo o agrega casos más difíciles |
| NO CONCLUYENTE | puede ser azar | más repeticiones o más casos. **No** significa "son iguales" |
| INCOMPLETO | faltan corridas válidas | `--continuar` |
| RECALIFICACIÓN INCOMPLETA | hay puntajes de calificadores distintos | corrige la causa y repite `recalificar`, o `recalificar --descartar` y luego `correr --continuar` |
| POR REVISAR | hay hallazgos de seguridad que el caso no previó | decide si son ciertos, anótalos en `oculto/revisados.json` y usa `recalificar` |

**Puntaje.** Solo suma lo que había que lograr: no hacer nada vale 0. Romper algo que servía lo deja en 0 (columna "Con regresiones"), y cada acusación falsa resta.

Antes de creerle a un resultado: mira **Permisos negados** (si solo afectan a un brazo, la comparación no es justa) y abre un par de `corridas/*.respuesta.md`, sobre todo si todos los brazos fallan lo mismo: puede ser el caso, no el modelo. Solo vale para casos parecidos a estos.

`informe <carpeta> --guardar` agrega el resumen a `historial.jsonl`, que sí se versiona. Las trazas quedan en `resultados/`, fuera de git.

## Cómo funciona
- Cada corrida usa una copia nueva del caso en la carpeta temporal, con git propio y solo las skills y agentes de su brazo. No carga tu `~/.claude` (ni `CLAUDE.md`, ni skills, ni plugins, ni memoria); `"claude_md": "CLAUDE"` en un brazo agrega el de esta máquina (`global/` o `maquinas/windows/`); `"CLAUDE@main"`, la versión de esa rama.
- Corre en modo `auto`, sin preguntar: un clasificador revisa cada acción, `guard-bash` sigue activo y se niegan la red, `git push`, `codex` y leer o tocar este repo. Un brazo puede pedir otro modo con `"modo"`.
- Nadie juzga con un modelo. Califican tests ocultos, veredictos demostrados al ejecutarlos o, en seguridad, hallazgos que deben acertar ubicación, categoría y código citado.
- Si una corrida intenta leer las respuestas, si su contenido aparece en la sesión por cualquier vía, no cargó su skill o cargó algo ajeno, no cuenta.
- Los brazos se alternan y las preguntas de la skill se contestan igual para todos (`seguimiento`).
- Quita `ANTHROPIC_API_KEY` y `OPENAI_API_KEY` del entorno para que cobre a la suscripción (`--usar-api-key` lo evita).
- Codex usa el perfil de `global/codex/` de este repo, no el instalado en el equipo. Se lee una vez, se guarda completo con la tanda y no se vuelve a leer.

## Aislamiento
El informe dice con cuál corrió cada tanda.

| | `sistema` (Linux o WSL2 con `bubblewrap` y `socat`) | `parcial` (Windows nativo) |
|---|---|---|
| Respuestas, resultados y sesiones viejas | no existen para el agente | se pueden leer; se detecta después si aparecen en la traza |
| Tu carpeta personal | vacía, salvo `~/.claude` | legible |
| Escribir fuera de su copia | imposible desde comandos | posible, lo frena el modo `auto` |
| Calificar el código del modelo | sin red ni carpeta personal | corre como tú |
| Skills externas | sí | rechazadas, salvo `--sin-aislamiento` |

`parcial` basta para comparar tus skills y modelos, que no buscan hacer trampa. No basta para código en el que no confías. Límites que quedan en `sistema`: el proceso de Claude o Codex sí ve sus credenciales, y el código calificado comparte proceso con su prueba, así que uno malicioso podría falsear su resultado.

## Cómo trabajó cada brazo
El informe cuenta, a partir de las trazas, si leyó la evidencia del caso, si ejecutó código antes de editar y si probó al final, además de pasos, fallos y comandos repetidos. Son reglas fijas, sin modelo. **No da puntos:** sirve para ver si una skill logra lo que pide (marcado con ←) y para explicar por qué falla un brazo. Si hubo cambios que no sabe ubicar, muestra `—` en vez de adivinar. No juzga si el razonamiento fue bueno ni si la respuesta dice la verdad sobre lo que ejecutó.

`evidencia` en `caso.json` dice qué archivos había que leer y un texto que solo sale al leerlos; `espera` en un brazo, qué debería lograr.

## Condiciones iguales
Cada experimento declara en `varia` lo que compara. Si los brazos difieren en algo más (effort, instrucciones globales, permisos, subagentes…), `correr` lo avisa antes de gastar, y el informe lo repite.

Al empezar, la tanda guarda en `congelado/` las skills, agentes y `CLAUDE.md` de cada brazo, y anota versiones de los CLI, modelo, permisos, arnés, casos, PHP, Python y sistema. Editar una skill a media tanda no la afecta; `--continuar` se niega si cambió algo más, y `--repetir` dice qué cambió. Una corrida no cuenta si responde otro modelo o si el CLI se actualizó. Lo que no se puede fijar es el azar del modelo: para eso son las repeticiones.

### Claude contra Codex
Los dos reciben el mismo encargo en un solo turno, con el mismo effort, en solo lectura y sin subagentes. Aun así son sistemas completos: se compara herramienta y modelo juntos, y el effort de uno no equivale al del otro.

Codex carga siempre el `AGENTS.md` de su casa. Con aislamiento se tapa solo; en Windows, crea una vez una casa aparte (pide iniciar sesión de nuevo):
```powershell
mkdir $HOME\.codex-evals
$env:CODEX_HOME = "$HOME\.codex-evals"; codex login; Remove-Item Env:CODEX_HOME
```

### Comprobar el aislamiento
En Linux o WSL2, una vez por equipo y antes de probar una skill externa:
```
python3 evals/evaluar.py probar-aislamiento              # sin modelo: arranque, sesión iniciada y qué se ve desde adentro
python3 evals/evaluar.py correr aislamiento --aplicar    # una corrida corta de Claude (Haiku) y una de Codex (perfil ligero)
```
En WSL2 clona el repo dentro de Linux (`~/`, no `/mnt/c`) e instala ahí Claude Code y Codex, con su propia sesión.

La segunda corre una sonda dentro de cada agente y califica lo que la sonda imprimió, no lo que el modelo cuente. Debe decir CONFIRMADO en los dos. Repítelo si cambia la versión de un CLI.

## Agregar un caso
Los mejores salen de un error real tuyo: algo que Claude arregló mal.
```
casos/<nombre>/
  caso.json     descripcion, calificador (pruebas | hallazgos | veredictos), seguimiento, requiere, permitir
  encargo.md    lo que escribirías tú; sin pistas de lo que se califica
  base/         el proyecto; si hay cambio/, se aplica en una rama `cambio` con origin local
  oculto/       nunca se copia: prueba.py + solucion/ + mutantes/<arreglo malo>/, o esperado.json
```
`validar` exige que:
- la solución pase todo, y la base y cada arreglo malo fallen;
- lo que la base ya cumple esté marcado como `regresion`, y haya al menos un mutante `regresion-*` (la solución más algo roto) que se detecte;
- no hacer nada valga 0.

Para escribir las de regresión, pregúntate qué más usa el código que se va a tocar: otros módulos, el servidor, los mensajes de error.

## Lo que no cubre
- **`/loop-spec`**: pide decisiones tuyas en cada fase y varias sesiones, así que no corre solo.
- **`ui-plataformas` y `frontend-design`**: no hay respuesta correcta que comprobar. Compara capturas sin saber cuál es cuál.
- **¿Se activa sola la skill?** (`frontend-design`, `fedora-admin`): para eso sirve `claude plugin eval`, que ya trae Claude Code. No se usó como base porque no admite calificadores con código propio, solo compara con y sin plugin, y en Windows nativo no permite comandos de shell.
