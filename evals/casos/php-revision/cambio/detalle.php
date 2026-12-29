<?php
require 'sesion.php';
require 'conexion.php';

$id = (int) $_GET['id'];

$r = pg_query_params(
    $db,
    'SELECT r.fecha, r.motivo, a.nombre, a.telefono
       FROM reservas r JOIN alumnos a ON a.id = r.alumno_id
      WHERE r.id = $1',
    array($id)
);
$reserva = pg_fetch_assoc($r);

foreach (array('fecha', 'motivo', 'nombre', 'telefono') as $campo) {
    echo '<p>' . htmlspecialchars($reserva[$campo], ENT_QUOTES, 'UTF-8') . '</p>';
}
