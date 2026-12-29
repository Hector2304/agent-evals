<?php
require_once __DIR__ . '/cupo.php';

// calendario.js dibuja el infinito cuando cupo es null.
function laboratorio_json($fila)
{
    return json_encode(array('nombre' => $fila['nombre'], 'cupo' => cupo_laboratorio($fila)));
}
