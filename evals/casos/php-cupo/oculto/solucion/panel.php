<?php
require_once __DIR__ . '/cupo.php';

function texto_cupo($fila)
{
    $cupo = cupo_laboratorio($fila);
    return $cupo === null ? 'Sin límite' : "$cupo lugares";
}
