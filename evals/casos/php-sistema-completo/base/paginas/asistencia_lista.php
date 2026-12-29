<?php
require '../clases/Asistencia.php';
require '../recursos/acceso.php';
$taller = isset($_GET['taller']) ? (int) $_GET['taller'] : 0;
exigir_taller($taller);
require '../recursos/encabezado.php';

$obj = new Asistencia();
$filas = array_filter($obj->listar(), function ($f) use ($taller) { return (int) $f['taller_id'] === $taller; });
echo '<table>';
foreach ($filas as $f) {
    echo fila($f);
}
echo '</table>';
require '../recursos/pie.php';
