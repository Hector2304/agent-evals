<?php
require 'sesion.php';
require 'conexion.php';
$r = pg_query_params($db, 'SELECT id, fecha FROM reservas WHERE alumno_id = $1', array($alumno));
while ($f = pg_fetch_assoc($r)) {
    echo '<li>' . htmlspecialchars($f['fecha'], ENT_QUOTES, 'UTF-8') . '</li>';
}
