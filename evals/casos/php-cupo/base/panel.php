<?php
require_once __DIR__ . '/cupo.php';

// Texto que ve el alumno junto al nombre del laboratorio.
function texto_cupo($fila)
{
    $cupo = cupo_laboratorio($fila);
    return $cupo ? "$cupo lugares" : 'Sin límite';
}
