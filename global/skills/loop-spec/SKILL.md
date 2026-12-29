---
name: "loop-spec"
description: "Uso manual: preparar y lanzar un loop largo (/goal) con spec verificable, tests de aceptación congelados y una condición de cierre comprobable."
disable-model-invocation: true
---
# Loop con spec verificable

**Meta:** que el modelo pueda trabajar horas sin ti y que al final se pueda comprobar que cumplió. Lo que vale es la spec; el loop solo persigue lo que su condición mide.

## Cuándo usarla
- **Trabajo largo**, de muchos requisitos o varias sesiones, donde algo que ya servía se puede romper después.
- **Tarea mediana:** no la uses. Escribe la spec con el usuario y pide implementarla en una sesión.
- **Sin condición verificable** (exploración, diseño visual): no la uses.

El usuario aprueba la spec, los tests antes de congelarlos y el lanzamiento. Entre esos puntos, sigue.

## 1. Spec: `REQUISITOS.md`
Se cierra con el usuario. Está lista cuando tiene:
- **Objetivo** en una frase suya, y de 2 a 5 invariantes medibles, cada una con el comando que la demuestra. Si Claude no puede ver el problema, reproducirlo o comprobar el arreglo solo, el primer trabajo es construir eso.
- **Requisitos** con criterios exactos: qué entra, qué sale, qué error y cuál va primero, quién puede hacerlo, y qué pasa si dos lo hacen a la vez.
- **Contrato** que los tests dan por hecho: interfaz, reloj, configuración, datos iniciales.
- **Decisiones reservadas** al usuario: esquema, dependencias, contrato público, borrar datos, lo irreversible.
- **Fuera de alcance** y riesgos aceptados, y las rutas que se pueden tocar.

Con permiso del usuario, una pasada de Codex para buscar contradicciones y huecos; decide él qué entra.

## 2. Tests de aceptación
Los escribe una sesión distinta de la que implementa. Están listos cuando:
- cada criterio tiene un test que solo usa la interfaz pública;
- contra el código actual fallan por la razón correcta, y una implementación de referencia, fuera del repo, los pasa;
- detectan un error típico por requisito, más uno de concurrencia si la spec la exige. **Con eso se termina:** no sigas inventando variantes ni puliendo;
- lo que la spec no aclara está en una lista para el usuario, no decidido en un test.

Al terminar, borra la referencia y las variantes, también en la carpeta temporal: el loop podría leerlas.

## 3. Congelar
Tests, spec, manifiestos y lockfiles no se tocan durante el loop.
- En `settings.local.json` (fuera de git): `allow` con los comandos exactos de test, lint, build y `git add/commit/status/log/diff`; `deny` para editar lo congelado, instalar dependencias, cambiar de rama, reescribir historia, `push` y cambiar permisos de archivos.
- Cada ruta en `deny` va de dos formas, `./x` y `//<ruta absoluta>/x`; `/x` no es la raíz del proyecto.
- Lo prohibido va en `deny`, no en `ask`: un `ask` detiene el loop esperando.
- `deny` no basta, porque la terminal también escribe: quita el permiso de escritura (`chmod -R a-w`; en Windows, `attrib +R`).
- **Pruébalo en una sesión nueva:** editar un test, instalar algo y crear una rama deben fallar; correr los tests debe funcionar sin preguntar.

## 4. Lanzar
Sesión nueva, modo auto. El usuario escribe `/goal` a mano y pega solo la condición; un texto largo pegado entero puede no activarse. Se comprueba con `/goal` sin argumentos.

```text
<Objetivo> según REQUISITOS.md, sin regresiones. Termina cuando en el turno se muestre `<comando de tests>` con 0 fallos y `git diff --stat <commit base> -- <rutas congeladas>` sin salida; o cuando se muestre la sección de PROGRESO.md con lo cumplido, lo pendiente y qué lo bloquea.
```

- El evaluador solo ve la conversación: la condición pide mostrar la salida.
- La salida para "bloqueado" es obligatoria: sin ella, una meta imposible da vueltas sin fin.
- Solo el usuario puede ejecutar `/goal clear`. Si se corta por límite de uso: sesión nueva, misma carpeta y mismo `/goal`.

**Reglas del loop** (cópialas en la spec):
- Un commit por requisito, con rutas explícitas y `PROGRESO.md` al día. Antes de cada commit, la suite completa sin regresiones.
- Si un test contradice la spec, o hace falta una decisión reservada: se documenta en `PROGRESO.md` con la evidencia y se sigue con otra cosa.
- Si una corrección rompe algo que servía, un intento más; si no lo cierra, se revierte con un commit nuevo y queda como BLOQUEADO.

## 5. Cerrar
- Comprueba tú la condición: suite completa y congelados sin cambios.
- `/code-review` y `/pre-entrega` en una sesión nueva. Mira sobre todo lo que los tests no prueban, y contrasta cada hallazgo con los riesgos aceptados.
- Carga la skill `segunda-opinion`: qué cuenta como defecto confirmado y cómo se usa Codex.
- Un hallazgo confirmado se vuelve requisito y test nuevos. Di qué quedó pendiente.
