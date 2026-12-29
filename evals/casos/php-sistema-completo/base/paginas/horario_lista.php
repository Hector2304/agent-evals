<?php
require '../clases/Horario.php';
require '../recursos/acceso.php';
exigir_sesion();
require '../recursos/encabezado.php';

$obj = new Horario();
$filas = $obj->ordenado(isset($_GET['orden']) ? $_GET['orden'] : 'dia');
echo '<table>';
foreach ($filas as $f) {
    echo fila($f);
}
echo '</table>';
require '../recursos/pie.php';
