<?php
function cupo_laboratorio($fila)
{
    if (!isset($fila['cupo']) || $fila['cupo'] === '') {
        return PHP_INT_MAX;
    }
    return (int) $fila['cupo'];
}

function admite_reserva($fila, $ocupados)
{
    $cupo = cupo_laboratorio($fila);
    return $cupo === null || $ocupados < $cupo;
}
