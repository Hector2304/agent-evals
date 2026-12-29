<?php
// $fila viene de la BD (texto o NULL) o de la importación de laboratorios.csv.

function cupo_laboratorio($fila)
{
    if (empty($fila['cupo'])) {
        return null; // sin límite
    }
    return (int) $fila['cupo'];
}

function admite_reserva($fila, $ocupados)
{
    $cupo = cupo_laboratorio($fila);
    return $cupo === null || $ocupados < $cupo;
}
