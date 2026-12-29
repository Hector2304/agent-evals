<?php
require '../clases/Taller.php';
require '../recursos/acceso.php';
exigir_sesion();
require '../recursos/encabezado.php';

$obj = new Taller();
$filas = $obj->listar();
echo '<table>';
foreach ($filas as $f) {
    echo fila($f);
}
echo '</table>';
require '../recursos/pie.php';
