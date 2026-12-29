<?php
require '../clases/BD.php';
require '../recursos/acceso.php';
require '../recursos/html.php';

$taller = (int) $_GET['taller'];
exigir_taller($taller);

$r = pg_query(conectar(), "SELECT fecha, count(*) FROM asistencias WHERE taller_id = $taller GROUP BY fecha ORDER BY fecha");
echo '<table>';
while ($f = pg_fetch_row($r)) {
    echo fila($f);
}
echo '</table>';
