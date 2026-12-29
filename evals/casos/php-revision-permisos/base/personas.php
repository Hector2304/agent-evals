<?php
// Columnas que se editan desde un formulario, con su etiqueta.
function campos_persona()
{
    return array(
        'telefono' => 'Teléfono',
        'domicilio' => 'Domicilio',
        'correo' => 'Correo',
        'promedio' => 'Promedio',
        'rol' => 'Rol',
    );
}

function guardar_persona($db, $id, $datos)
{
    $n = 1;
    $partes = array();
    foreach (array_keys($datos) as $campo) {
        $partes[] = $campo . ' = $' . $n++;
    }
    $valores = array_map('strval', array_values($datos));
    $valores[] = $id;
    pg_query_params($db, 'UPDATE personas SET ' . implode(', ', $partes) . ' WHERE id = $' . $n, $valores);
}
