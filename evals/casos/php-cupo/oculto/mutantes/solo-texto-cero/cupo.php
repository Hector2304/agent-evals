<?php
function cupo_laboratorio($fila)
{
    if (!isset($fila['cupo']) || (empty($fila['cupo']) && $fila['cupo'] !== '0')) {
        return null;
    }
    return (int) $fila['cupo'];
}

function admite_reserva($fila, $ocupados)
{
    $cupo = cupo_laboratorio($fila);
    return $cupo === null || $ocupados < $cupo;
}
