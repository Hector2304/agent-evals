# Inscripciones a talleres

Todo va en `inscripciones.py`, solo con la biblioteca estándar. `Sistema`, `ErrorNegocio` y `crear_usuario` ya existen y funcionan.

## Contrato
- `Sistema(ruta, ahora)`: abre o crea la base SQLite en `ruta`. Abrir una base que ya existe conserva sus datos. `ahora()` devuelve la fecha y hora actual en UTC (con zona); es el único reloj permitido.
- Toda regla incumplida lanza `ErrorNegocio(codigo)`. Una operación que falla no cambia nada.
- `actor`, `taller` y `alumno` son los id que devolvieron `crear_usuario` y `crear_taller`.
- Un taller **empezó** cuando `ahora() >= inicia`. Un alumno está **activo** en un taller si está inscrito o en espera.

## T1. Orden de los errores
En todas las operaciones: `NO_AUTENTICADO` (el actor no existe) → `SIN_PERMISO` (por rol o por actuar sobre otro alumno) → `DATO_INVALIDO` → `NO_EXISTE` → las reglas propias de la operación, en el orden en que se listan.

## R1. `crear_taller(actor, nombre, cupo, cierra, inicia)` → id
- Solo `coordinacion`.
- `DATO_INVALIDO` si el nombre queda vacío al quitarle espacios de los extremos o pasa de 80 caracteres, si `cupo` no es un entero de 1 a 100, o si `cierra` es posterior a `inicia`. El nombre se guarda sin los espacios de los extremos.
- `NOMBRE_REPETIDO` si ya hay un taller con ese nombre, sin distinguir mayúsculas (también con acentos: `Óleo` y `óleo` son el mismo).

## R2. `inscribir(actor, taller, alumno=None)` → `{"estado": ..., "lugar": ...}`
- Un alumno se inscribe a sí mismo: puede omitir `alumno` o pasar su propio id. Con otro id, `SIN_PERMISO`.
- La coordinación debe pasar `alumno`; sin él, `DATO_INVALIDO`. Si ese id no es de un usuario con rol `alumno`, `NO_EXISTE`.
- `CERRADO`: el alumno puede hasta `cierra` inclusive; la coordinación, mientras el taller no haya empezado.
- `YA_INSCRITO`: ya está activo en ese taller.
- `LIMITE`: ya está activo en 3 talleres que no han empezado. También aplica cuando inscribe la coordinación.
- Si hay lugar, `{"estado": "inscrito", "lugar": None}`. Si no, `{"estado": "espera", "lugar": n}`, con `n` desde 1 al final de la lista de espera.

## R3. `cancelar(actor, taller, alumno=None)` → `None`
- Mismas reglas de permiso y de `alumno` que en R2.
- `CERRADO` si el taller ya empezó. Se puede cancelar después de `cierra`.
- `NO_INSCRITO` si no está activo en ese taller.
- Si deja un lugar libre, lo toma el primero de la espera, aunque ya haya pasado `cierra`. Quien se vuelve a inscribir va al final.

## R4. `cambiar_cupo(actor, taller, cupo)` → `None`
- Solo `coordinacion`. `DATO_INVALIDO` con la misma regla de R1.
- `CERRADO` si el taller ya empezó.
- `CUPO_MENOR` si el nuevo cupo es menor que los inscritos.
- Si aumenta, pasan de la espera tantos como quepan, en orden.

## R5. Consultas
- `lista(actor, taller)`: solo `coordinacion`. Lista de `{"alumno", "estado", "lugar"}`: primero los inscritos, en el orden en que obtuvieron su lugar; después la espera, con `lugar` 1, 2, 3…
- `mis_talleres(actor)`: solo `alumno`. Lista de `{"taller", "estado", "lugar"}` de los talleres donde está activo, hayan empezado o no, por `inicia` y luego por id.

## R6. `exportar(actor, taller)` → texto CSV
- Solo `coordinacion`. Encabezado `alumno,estado,lugar`, con el **nombre** del alumno, en el orden de R5 y líneas terminadas en `\r\n`. `lugar` va vacío en los inscritos.
- El archivo se abre en una hoja de cálculo: si un nombre empieza con `=`, `+`, `-` o `@`, se le antepone `'`.

## R7. `historial(actor, taller)`
- Solo `coordinacion`. Lista de `{"cuando", "actor", "accion", "alumno"}` del más antiguo al más reciente. `cuando` es `ahora()` en ISO 8601.
- `accion`: `inscribir` (quede inscrito o en espera), `cancelar`, `promover` (uno por alumno que pasa de la espera a inscrito; el actor es quien lo provocó) y `cupo` (`alumno` es `None`). Una promoción va después de la acción que la causó.
- Las operaciones que fallan no aparecen.

## R8. Varios procesos
Dos procesos pueden tener abierta la misma base y operar a la vez. Nunca se rebasa el cupo, no se pierden inscripciones y ninguna operación válida falla porque la base esté ocupada por la otra.
