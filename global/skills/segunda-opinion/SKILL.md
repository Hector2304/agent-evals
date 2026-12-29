---
name: segunda-opinion
description: Qué cuenta como defecto confirmado, cuándo se cierra una revisión y cómo pedir otra opinión a Codex o a un subagente. Úsala solo cuando otra skill lo indique o el usuario pida una segunda opinión.
---
# Segunda opinión, evidencia y cierre

Antes de lanzar a Codex, lee [references/codex.md](references/codex.md): permiso de salida, comando exacto y qué hacer si no está. Sin Codex no hace falta.

## Qué cuenta como defecto confirmado
Reproducirlo es la prueba más directa, no la única. No poder reproducir algo no lo refuta.
- **CONFIRMADO (reproducido):** se ejecutó y se muestra la salida.
- **CONFIRMADO (demostrado):** se prueba sin ejecutar, por análisis estático, contrato o lógica. Exige las cuatro cosas:
  1. premisas, cada una con su `archivo:línea`, cláusula de la spec o documentación de la versión usada;
  2. un caso concreto que lo provoca: entrada, estado o, en una carrera, el orden exacto de los pasos;
  3. el camino hasta el fallo, alcanzable;
  4. qué protección se buscó (validación, bloqueo, transacción, restricción de BD) y dónde no está.
- **PLAUSIBLE:** falta comprobar una premisa (configuración del servidor, esquema real, versión de producción, un llamador que no se ve). Di cuál y cómo comprobarla. Si la severidad sería alta, primero intenta comprobarla con un experimento aislado (o propónlo, si la skill no ejecuta código). No se descarta ni se corrige por su cuenta: si el impacto sería crítico, decide el usuario antes de cerrar.
- **REFUTADO:** se cita la protección o la premisa falsa con `archivo:línea`.

Que dos modelos coincidan no sube el nivel de un hallazgo, y que uno solo lo vea no lo baja.

## Verificación cruzada, sin debate
- Lo que encontró Codex lo verifica Claude en la sesión principal, sin subagente: verificar hallazgos ajenos no necesita otro contexto. Lo que encontró Claude lo verifica Codex o, sin Codex, `verificador-hallazgos`, que aporta independencia sobre lo propio; lo que encontraron los dos por separado, una sola vez con `verificador-hallazgos`. A `verificador-hallazgos` van todos esos hallazgos juntos en una sola llamada, no uno por subagente.
- Una respuesta por hallazgo, sin réplica. Si el verificador refuta, abre la línea que cita: si la protección está y cubre el caso, REFUTADO; si no, queda PLAUSIBLE y decide el usuario.
- Un solo modelo escribe. El revisor entrega hallazgos, nunca código reescrito.
- **Si el código lo escribió Codex, Codex no busca a ciegas:** busca Claude y Codex solo verifica, aunque el código sea delicado. Un REFUTADO de Codex sobre su propio código se comprueba siempre en la línea que cita.

## Cuándo se termina
1. Límite ordinario: una ronda de revisión y una segunda pasada solo sobre el diff de las correcciones.
2. Lo no crítico que salga en la segunda pasada se lista como pendiente; no abre otra ronda.
3. Si una corrección introdujo un defecto crítico confirmado (seguridad, pérdida o corrupción de datos, flujo principal roto, o una función que antes servía y ahora falla), la tarea no está terminada. Haz una corrección adicional sin preguntar si cabe en el alcance aprobado, es reversible y no toca una decisión del usuario (esquema de BD, dependencias, contrato de API, borrar datos). Parte de por qué falló la anterior; rehacerla suele ser mejor que parchar encima. Después, tests y revisión solo de ese diff.
4. Para y pregunta si no cumple esas condiciones, si la corrección adicional no lo cierra o si introduce otro crítico. Presenta el defecto, lo intentado y las opciones: revertir, rediseñar o aceptar el riesgo.
5. Dentro de `/goal` no se pregunta: se documenta en `PROGRESO.md` como BLOQUEADO y se sigue con otra cosa.
6. Un defecto demostrado pero no reproducible se cierra mostrando qué premisa dejó de cumplirse, más los tests existentes en verde. Repórtalo como "corregido por demostración, no ejecutado".
7. Estado final, siempre explícito: TERMINADO, TERMINADO CON PENDIENTES o NO TERMINADO. Un crítico abierto, confirmado o plausible sin decidir, es NO TERMINADO.
